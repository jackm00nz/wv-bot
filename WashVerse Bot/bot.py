import discord
from discord import app_commands
from discord.ext import commands
import os
import asyncio
import aiohttp
import json
from datetime import datetime, timedelta
import random
import string
import re
import html
from typing import List, Optional
from dotenv import load_dotenv
from database import Database

# Load environment variables
load_dotenv()

# Initialize database
db = Database("bot_data.db")

# Bot setup
intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix='!', intents=intents)
tree = bot.tree

# Configuration
def safe_int_env(key: str, default: int = 0) -> int:
    """Safely get integer from environment variable"""
    value = os.getenv(key, str(default))
    try:
        return int(value)
    except (ValueError, TypeError):
        return default

ROBLOX_GROUP_ID = safe_int_env('ROBLOX_GROUP_ID', 0)
VERIFICATION_CHANNEL_ID = safe_int_env('VERIFICATION_CHANNEL_ID', 0)
VERIFICATION_TIMEOUT = 300  # 5 minutes
VERIFIED_ROLE_ID = os.getenv('VERIFIED_ROLE_ID', '')

# Store verification codes temporarily
verification_codes = {}  # {discord_id: {code: str, roblox_username: str, expiry: datetime}}

# Verified users are now stored in database
# Use db.get_all_verified_users() to get dictionary, or db.get_verified_user(discord_id) for single user

# Role mapping (Roblox rank ID -> Discord role ID)
# You'll need to fill this with your actual rank IDs and role IDs
RANK_ROLE_MAPPING = json.loads(os.getenv('RANK_ROLE_MAPPING', '{}'))

# Moderation logs channel
MOD_LOG_CHANNEL_ID = safe_int_env('MOD_LOG_CHANNEL_ID', 0)

# Suggestions channel
SUGGESTIONS_CHANNEL_ID = safe_int_env('SUGGESTIONS_CHANNEL_ID', 0)

# Roblox OpenCloud API Configuration
ROBLOX_OPENCLOUD_API_KEY = os.getenv('ROBLOX_OPENCLOUD_API_KEY', '')
CUSTOMER_RANK_ID = safe_int_env('CUSTOMER_RANK_ID', 1)  # Usually rank 1

# Series API Configuration
SERIES_API_KEY = os.getenv('SERIES_API_KEY', '')

# Leave of Absence Role
LOA_ROLE_ID = safe_int_env('LOA_ROLE_ID', 0)

# Affiliates & Communications Configuration
AFFILIATES_SERVER_ID = safe_int_env('AFFILIATES_SERVER_ID', 0)
COMMUNICATIONS_LEADS_CHANNEL_ID = safe_int_env('COMMUNICATIONS_LEADS_CHANNEL_ID', 0)
OTD_CHANNEL_ID = safe_int_env('OTD_CHANNEL_ID', 0)
OTD_PING_ROLE_ID = safe_int_env('OTD_PING_ROLE_ID', 0)
TRELLO_API_KEY = os.getenv('TRELLO_API_KEY', '')
TRELLO_TOKEN = os.getenv('TRELLO_TOKEN', '')
TRELLO_BOARD_ID = os.getenv('TRELLO_BOARD_ID', '')

# Training & Session Management Configuration
PUBLIC_SESSIONS_CHANNEL_ID = safe_int_env('PUBLIC_SESSIONS_CHANNEL_ID', 0)
MANAGEMENT_CHAT_CHANNEL_ID = safe_int_env('MANAGEMENT_CHAT_CHANNEL_ID', 0)
SESSIONS_PING_ROLE_ID = safe_int_env('SESSIONS_PING_ROLE_ID', 0)
TRAINING_CENTER_LOCATION = os.getenv('TRAINING_CENTER_LOCATION', 'Training Center')
CAR_WASH_LOCATION = os.getenv('CAR_WASH_LOCATION', 'Car Wash')

# Support & Ticket System Configuration
SUPPORT_PANEL_CHANNEL_ID = safe_int_env('SUPPORT_PANEL_CHANNEL_ID', 0)
TICKETS_CATEGORY_ID = safe_int_env('TICKETS_CATEGORY_ID', 0)
SUPPORT_LOG_CHANNEL_ID = safe_int_env('SUPPORT_LOG_CHANNEL_ID', 0)
CORPORATE_STAFF_ROLE_ID = safe_int_env('CORPORATE_STAFF_ROLE_ID', 0)
COMMUNICATIONS_ROLE_ID = safe_int_env('COMMUNICATIONS_ROLE_ID', 0)
HUMAN_RESOURCES_ROLE_ID = safe_int_env('HUMAN_RESOURCES_ROLE_ID', 0)
OPERATIONS_ROLE_ID = safe_int_env('OPERATIONS_ROLE_ID', 0)
DEVELOPMENT_ROLE_ID = safe_int_env('DEVELOPMENT_ROLE_ID', 0)

# Department mapping
DEPARTMENT_ROLES = {
    'general': CORPORATE_STAFF_ROLE_ID,
    'communications': COMMUNICATIONS_ROLE_ID,
    'human_resources': HUMAN_RESOURCES_ROLE_ID,
    'operations': OPERATIONS_ROLE_ID,
    'bug_reports': DEVELOPMENT_ROLE_ID
}

DEPARTMENT_NAMES = {
    'general': 'General Support',
    'communications': 'Communications',
    'human_resources': 'Human Resources',
    'operations': 'Operations',
    'bug_reports': 'Bug Reports'
}

DEPARTMENT_PREFIXES = {
    'general': 'general',
    'communications': 'comms',
    'human_resources': 'hr',
    'operations': 'ops',
    'bug_reports': 'bug'
}

# Store locked channels and their role permissions
# {channel_id: {role_id: original_send_messages_permission}}
locked_channels = {}  # Dict mapping channel_id to dict of role permissions
# Note: All other data (verified_users, mod_logs, suggestions, scheduled_suspensions, scheduled_loa, rank_requirements) is now stored in database


class RobloxAPI:
    """Handles Roblox API interactions"""
    
    @staticmethod
    async def get_user_id(username: str) -> int:
        """Get Roblox user ID from username using API v1"""
        async with aiohttp.ClientSession() as session:
            try:
                # Use API v1 endpoint (POST request with JSON body)
                async with session.post(
                    'https://users.roblox.com/v1/usernames/users',
                    json={'usernames': [username], 'excludeBannedUsers': False},
                    timeout=aiohttp.ClientTimeout(total=10)
                ) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        if data.get('data') and len(data['data']) > 0:
                            return data['data'][0].get('id')
                    else:
                        print(f"Roblox API returned status {resp.status}")
            except aiohttp.ClientConnectorError as e:
                print(f"Connection error to Roblox API: {e}")
                raise
            except Exception as e:
                print(f"Error fetching user ID from Roblox API: {e}")
                raise
        return None
    
    @staticmethod
    async def get_user_profile(user_id: int) -> dict:
        """Get user profile information"""
        async with aiohttp.ClientSession() as session:
            async with session.get(f'https://users.roblox.com/v1/users/{user_id}') as resp:
                if resp.status == 200:
                    return await resp.json()
                return None
    
    @staticmethod
    async def get_user_description(user_id: int) -> str:
        """Get user's profile description"""
        profile = await RobloxAPI.get_user_profile(user_id)
        if profile:
            return profile.get('description', '')
        return ''
    
    @staticmethod
    async def get_user_group_rank(user_id: int, group_id: int) -> dict:
        """Get user's rank in a specific group"""
        async with aiohttp.ClientSession() as session:
            async with session.get(f'https://groups.roblox.com/v1/users/{user_id}/groups/roles') as resp:
                if resp.status == 200:
                    data = await resp.json()
                    for group in data.get('data', []):
                        if group.get('group', {}).get('id') == group_id:
                            return {
                                'rank': group.get('role', {}).get('rank', 0),
                                'name': group.get('role', {}).get('name', 'Guest')
                            }
                return None
    
    @staticmethod
    async def user_in_group(user_id: int, group_id: int) -> bool:
        """Check if user is in the group"""
        rank_info = await RobloxAPI.get_user_group_rank(user_id, group_id)
        return rank_info is not None


class OpenCloudAPI:
    """Handles Roblox OpenCloud API interactions for group management"""
    
    BASE_URL = "https://apis.roblox.com"
    
    @staticmethod
    async def rank_user(user_id: int, group_id: int, rank_id: int) -> bool:
        """Rank a user in a group using OpenCloud API"""
        if not ROBLOX_OPENCLOUD_API_KEY:
            raise ValueError("OpenCloud API key not configured")
        
        async with aiohttp.ClientSession() as session:
            try:
                headers = {
                    "x-api-key": ROBLOX_OPENCLOUD_API_KEY,
                    "Content-Type": "application/json"
                }
                
                # Step 1: Get the role ID for the rank number
                roles_url = f"{OpenCloudAPI.BASE_URL}/cloud/v2/groups/{group_id}/roles"
                
                # Fetch all roles (handle pagination)
                all_roles = []
                page_token = None
                while True:
                    roles_url_with_page = roles_url
                    if page_token:
                        roles_url_with_page = f"{roles_url}?pageToken={page_token}"
                    
                    async with session.get(roles_url_with_page, headers=headers, timeout=aiohttp.ClientTimeout(total=10)) as roles_resp:
                        if roles_resp.status != 200:
                            text = await roles_resp.text()
                            print(f"OpenCloud API error fetching roles (status {roles_resp.status}): {text}")
                            return False
                        
                        roles_data = await roles_resp.json()
                        roles_list = roles_data.get('groupRoles', [])
                        all_roles.extend(roles_list)
                        
                        # Check for next page
                        page_token = roles_data.get('nextPageToken')
                        if not page_token:
                            break
                
                # Find the role with the matching rank
                role_id = None
                for role in all_roles:
                    if role.get('rank') == rank_id:
                        role_id = role.get('id')
                        break
                
                if not role_id:
                    available_ranks = sorted([r.get('rank') for r in all_roles])
                    print(f"Role ID not found for rank {rank_id}. Available ranks: {available_ranks}")
                    return False
                
                # Step 2: Get the membership_id for the user
                memberships_url = f"{OpenCloudAPI.BASE_URL}/cloud/v2/groups/{group_id}/memberships"
                
                # Fetch all memberships (handle pagination) and find the user
                membership_id = None
                page_token = None
                while True:
                    memberships_url_with_page = memberships_url
                    if page_token:
                        memberships_url_with_page = f"{memberships_url}?pageToken={page_token}"
                    
                    async with session.get(memberships_url_with_page, headers=headers, timeout=aiohttp.ClientTimeout(total=10)) as memberships_resp:
                        if memberships_resp.status != 200:
                            text = await memberships_resp.text()
                            print(f"OpenCloud API error fetching memberships (status {memberships_resp.status}): {text}")
                            return False
                        
                        memberships_data = await memberships_resp.json()
                        memberships_list = memberships_data.get('groupMemberships', [])
                        
                        # Find the membership for this user
                        for membership in memberships_list:
                            # The 'user' field is a string path like 'users/3309612007'
                            user_path = membership.get('user', '')
                            if user_path.startswith('users/'):
                                # Extract user ID from path like 'users/3309612007'
                                membership_user_id = int(user_path.split('/')[-1])
                                
                                if membership_user_id == user_id:
                                    # Extract membership_id from path like 'groups/34217524/memberships/MzMwOTYxMjAwNw'
                                    path = membership.get('path', '')
                                    if '/memberships/' in path:
                                        membership_id = path.split('/memberships/')[-1]
                                        print(f"DEBUG: Found membership_id {membership_id} for user {user_id}")
                                        break
                        
                        if membership_id:
                            break
                        
                        # Check for next page
                        page_token = memberships_data.get('nextPageToken')
                        if not page_token:
                            break
                
                if not membership_id:
                    print(f"Membership ID not found for user {user_id} in group {group_id}")
                    return False
                
                # Step 3: Update the user's rank
                # Endpoint: PATCH /cloud/v2/groups/{group_id}/memberships/{membership_id}
                # Payload: {"role": "groups/{group_id}/roles/{role_id}"}
                rank_url = f"{OpenCloudAPI.BASE_URL}/cloud/v2/groups/{group_id}/memberships/{membership_id}"
                payload = {
                    "role": f"groups/{group_id}/roles/{role_id}"
                }
                
                print(f"DEBUG: Attempting to rank user {user_id} (membership {membership_id}) to role {role_id} in group {group_id}")
                print(f"DEBUG: PATCH {rank_url}")
                print(f"DEBUG: Payload: {payload}")
                
                async with session.patch(rank_url, headers=headers, json=payload, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                    if resp.status in (200, 204):
                        print(f"DEBUG: Successfully ranked user {user_id} to role {role_id}")
                        return True
                    else:
                        text = await resp.text()
                        print(f"OpenCloud API error ranking user (status {resp.status}): {text}")
                        return False
            except Exception as e:
                print(f"Error ranking user via OpenCloud API: {e}")
                raise


class SeriesAPI:
    """Handles Series API interactions for HR logging and activity tracking"""
    
    BASE_URL = "https://api.series.hr"
    
    @staticmethod
    def _get_headers():
        """Get headers for Series API requests"""
        if not SERIES_API_KEY:
            raise ValueError("Series API key not configured")
        return {
            "ApiKey": SERIES_API_KEY,
            "Content-Type": "application/json"
        }
    
    @staticmethod
    async def create_log(user_id: int, action: str, reason: str, proof: str = None, moderator_id: int = None) -> bool:
        """Create a log entry in Series API"""
        async with aiohttp.ClientSession() as session:
            try:
                url = f"{SeriesAPI.BASE_URL}/logs/create"
                headers = SeriesAPI._get_headers()
                payload = {
                    "userId": user_id,
                    "action": action,
                    "reason": reason,
                    "timestamp": discord.utils.utcnow().isoformat()
                }
                if proof:
                    payload["proof"] = proof
                if moderator_id:
                    payload["moderatorId"] = moderator_id
                
                async with session.post(url, headers=headers, json=payload, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                    if resp.status in (200, 201):
                        return True
                    else:
                        text = await resp.text()
                        print(f"Series API error (status {resp.status}): {text}")
                        return False
            except Exception as e:
                print(f"Error creating Series log: {e}")
                # Don't raise - log creation failure shouldn't block the command
                return False
    
    @staticmethod
    async def get_time_played(user_id: int, date: str = None) -> dict:
        """Get time played (minutes) for a user
        date format: YYYY-MM-DD or YYYY-MM-DD:YYYY-MM-DD for date range
        If date is None, uses current date"""
        if date is None:
            from datetime import datetime
            date = datetime.utcnow().strftime("%Y-%m-%d")
        
        async with aiohttp.ClientSession() as session:
            try:
                url = f"{SeriesAPI.BASE_URL}/activity/time-played/{user_id}?date={date}"
                headers = SeriesAPI._get_headers()
                
                async with session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        return data
                    else:
                        text = await resp.text()
                        print(f"Series API error getting time played (status {resp.status}): {text}")
                        return None
            except Exception as e:
                print(f"Error getting time played: {e}")
                import traceback
                traceback.print_exc()
                return None
    
    @staticmethod
    async def get_messages_sent(user_id: int, date: str = None) -> dict:
        """Get messages sent count for a user
        date format: YYYY-MM-DD or YYYY-MM-DD:YYYY-MM-DD for date range
        If date is None, uses current date"""
        if date is None:
            from datetime import datetime
            date = datetime.utcnow().strftime("%Y-%m-%d")
        
        async with aiohttp.ClientSession() as session:
            try:
                url = f"{SeriesAPI.BASE_URL}/activity/messages-sent/{user_id}?date={date}"
                headers = SeriesAPI._get_headers()
                
                async with session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        return data
                    else:
                        text = await resp.text()
                        print(f"Series API error getting messages sent (status {resp.status}): {text}")
                        return None
            except Exception as e:
                print(f"Error getting messages sent: {e}")
                import traceback
                traceback.print_exc()
                return None
    
    @staticmethod
    async def get_sessions(user_id: int, date: str = None) -> dict:
        """Get sessions data for a user
        date format: YYYY-MM-DD or YYYY-MM-DD:YYYY-MM-DD for date range
        If date is None, uses current date"""
        if date is None:
            from datetime import datetime
            date = datetime.utcnow().strftime("%Y-%m-%d")
        
        async with aiohttp.ClientSession() as session:
            try:
                url = f"{SeriesAPI.BASE_URL}/activity/sessions/{user_id}?date={date}"
                headers = SeriesAPI._get_headers()
                
                async with session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        return data
                    else:
                        text = await resp.text()
                        print(f"Series API error getting sessions (status {resp.status}): {text}")
                        return None
            except Exception as e:
                print(f"Error getting sessions data: {e}")
                import traceback
                traceback.print_exc()
                return None


# ============================================================================
# SERIES ACTIVITY MODULE
# ============================================================================

def calculate_completion_percentage(current: dict, requirements: dict, rank: int) -> dict:
    """Calculate completion percentage for each requirement"""
    if rank not in requirements:
        return {
            'sessions_attended_pct': 0,
            'sessions_hosted_pct': 0,
            'minutes_pct': 0,
            'messages_pct': 0,
            'overall_pct': 0
        }
    
    req = requirements[rank]
    current_sessions_attended = current.get('sessions_attended', 0) or 0
    current_sessions_hosted = current.get('sessions_hosted', 0) or 0
    current_minutes = current.get('minutes', 0) or 0
    current_messages = current.get('messages', 0) or 0
    
    # Calculate percentages - if requirement is 0 or missing, show 100% (requirement met)
    req_sessions_attended = req.get('sessions_attended', 0) or 0
    if req_sessions_attended > 0:
        sessions_attended_pct = min(100, (current_sessions_attended / req_sessions_attended) * 100)
    else:
        sessions_attended_pct = 100  # No requirement = 100% (requirement met)
    
    req_sessions_hosted = req.get('sessions_hosted', 0) or 0
    if req_sessions_hosted > 0:
        sessions_hosted_pct = min(100, (current_sessions_hosted / req_sessions_hosted) * 100)
    else:
        sessions_hosted_pct = 100  # No requirement = 100% (requirement met)
    
    req_minutes = req.get('minutes', 0) or 0
    if req_minutes > 0:
        minutes_pct = min(100, (current_minutes / req_minutes) * 100)
    else:
        minutes_pct = 100  # No requirement = 100% (requirement met)
    
    req_messages = req.get('messages', 0) or 0
    if req_messages > 0:
        messages_pct = min(100, (current_messages / req_messages) * 100)
    else:
        messages_pct = 100  # No requirement = 100% (requirement met)
    
    # Calculate overall percentage (average of all percentages, including those with 0 requirements)
    percentages = [sessions_attended_pct, sessions_hosted_pct, minutes_pct, messages_pct]
    overall_pct = sum(percentages) / len(percentages) if percentages else 0
    
    return {
        'sessions_attended_pct': round(sessions_attended_pct, 1),
        'sessions_hosted_pct': round(sessions_hosted_pct, 1),
        'minutes_pct': round(minutes_pct, 1),
        'messages_pct': round(messages_pct, 1),
        'overall_pct': round(overall_pct, 1)
    }


async def get_user_activity_data(roblox_user_id: int, rank: int) -> dict:
    """Get and process activity data for a user
    
    Note: Series API uses date ranges. For requirement tracking, we typically want
    all-time data. We'll use a wide date range (e.g., last year or all-time if supported).
    """
    from datetime import datetime, timedelta
    
    # Series API accepts single dates in YYYY-MM-DD format
    # For cumulative activity tracking, we'll use a date range by making multiple calls
    # or use today's date as a starting point
    # TODO: Check Series API documentation for all-time/cumulative endpoint options
    # For now, use current date - this will only return today's data
    # Note: For requirement tracking, you may need to aggregate multiple date ranges
    current_date = datetime.utcnow().strftime("%Y-%m-%d")
    
    print(f"DEBUG: Fetching activity data for Roblox user ID: {roblox_user_id}, date: {current_date}")
    
    # Fetch activity data from Series API (single date for now)
    time_played_data = await SeriesAPI.get_time_played(roblox_user_id, current_date)
    print(f"DEBUG: Time played response: {time_played_data}")
    
    messages_data = await SeriesAPI.get_messages_sent(roblox_user_id, current_date)
    print(f"DEBUG: Messages sent response: {messages_data}")
    
    sessions_data = await SeriesAPI.get_sessions(roblox_user_id, current_date)
    print(f"DEBUG: Sessions response: {sessions_data}")
    
    # Initialize current data
    current = {
        'sessions_attended': 0,
        'sessions_hosted': 0,
        'minutes': 0,
        'messages': 0
    }
    
    # Extract time played (minutes)
    if time_played_data and time_played_data.get('success') and time_played_data.get('data'):
        current['minutes'] = time_played_data['data'].get('Minutes', 0) or 0
    
    # Extract messages sent
    if messages_data and messages_data.get('success') and messages_data.get('data'):
        current['messages'] = messages_data['data'].get('Messages', 0) or 0
    
    # Extract sessions data
    # Sessions array contains individual sessions - we need to count them
    # and determine which were hosted (if that info is available)
    if sessions_data and sessions_data.get('success') and sessions_data.get('data'):
        sessions_list = sessions_data['data'].get('Sessions', [])
        current['sessions_attended'] = len(sessions_list)
        # TODO: Determine sessions hosted if API provides that information
        # For now, we'll count all sessions as attended
        current['sessions_hosted'] = 0  # Placeholder - need to determine how to identify hosted sessions
    
    print(f"DEBUG: Final current data: {current}")
    
        # Get rank requirements from database
    rank_reqs = db.get_all_rank_requirements()
    
    # Calculate completion percentages
    completion = calculate_completion_percentage(current, rank_reqs, rank)
    
    return {
        'current': current,
        'completion': completion
    }


@tree.command(name='myactivity', description='View your activity information')
@app_commands.guilds(discord.Object(id=921922548088832050))
async def myactivity(interaction: discord.Interaction):
    """Show the user their activity information"""
    try:
        await interaction.response.defer(ephemeral=True)
        
        # Check if user is verified
        roblox_user_id = db.get_verified_user(interaction.user.id)
        if not roblox_user_id:
            await interaction.followup.send("❌ You are not verified! Use `/verify <roblox_username>` to verify your account first.", ephemeral=True)
            return
        
        # Get user's current rank
        try:
            rank_info = await RobloxAPI.get_user_group_rank(roblox_user_id, ROBLOX_GROUP_ID)
            if not rank_info:
                await interaction.followup.send("❌ Unable to fetch your Roblox rank.", ephemeral=True)
                return
            rank = rank_info['rank']
        except Exception as e:
            await interaction.followup.send(f"❌ Error fetching rank: {str(e)}", ephemeral=True)
            return
        
        # Get activity data
        try:
            activity = await get_user_activity_data(roblox_user_id, rank)
        except Exception as e:
            print(f"Error fetching activity data: {e}")
            await interaction.followup.send("❌ Unable to fetch activity data. Please try again later.", ephemeral=True)
            return
        
        current = activity['current']
        completion = activity['completion']
        req = db.get_rank_requirement(rank) or {}
        
        # Create embed
        embed = discord.Embed(
            title="📊 Your Activity Information",
            color=discord.Color.blue(),
            timestamp=discord.utils.utcnow()
        )
        
        # Add fields
        embed.add_field(
            name="Sessions Attended",
            value=f"{current['sessions_attended']} / {req.get('sessions_attended', 'N/A')} ({completion['sessions_attended_pct']}%)",
            inline=True
        )
        embed.add_field(
            name="Sessions Hosted",
            value=f"{current['sessions_hosted']} / {req.get('sessions_hosted', 'N/A')} ({completion['sessions_hosted_pct']}%)",
            inline=True
        )
        embed.add_field(
            name="Minutes",
            value=f"{current['minutes']} / {req.get('minutes', 'N/A')} ({completion['minutes_pct']}%)",
            inline=True
        )
        embed.add_field(
            name="Messages",
            value=f"{current['messages']} / {req.get('messages', 'N/A')} ({completion['messages_pct']}%)",
            inline=True
        )
        embed.add_field(
            name="Overall Completion",
            value=f"{completion['overall_pct']}%",
            inline=False
        )
        
        await interaction.followup.send(embed=embed, ephemeral=True)
    except Exception as e:
        print(f"Error in myactivity command: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)


@tree.command(name='viewactivity', description='View activity information of a user')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.describe(user='The Roblox username to view activity for')
@app_commands.checks.has_permissions(moderate_members=True)
async def viewactivity(interaction: discord.Interaction, user: str):
    """Show the activity information of a user"""
    try:
        await interaction.response.defer(ephemeral=True)
        
        # Get Roblox user ID from username
        try:
            roblox_user_id = await RobloxAPI.get_user_id(user)
            if not roblox_user_id:
                await interaction.followup.send(f"❌ Roblox user '{user}' not found.", ephemeral=True)
                return
        except Exception as e:
            await interaction.followup.send(f"❌ Error looking up Roblox user: {str(e)}", ephemeral=True)
            return
        
        # Get user's current rank
        try:
            rank_info = await RobloxAPI.get_user_group_rank(roblox_user_id, ROBLOX_GROUP_ID)
            if not rank_info:
                await interaction.followup.send(f"❌ Roblox user '{user}' is not in the Roblox group.", ephemeral=True)
                return
            rank = rank_info['rank']
        except Exception as e:
            await interaction.followup.send(f"❌ Error fetching rank: {str(e)}", ephemeral=True)
            return
        
        # Get activity data
        try:
            activity = await get_user_activity_data(roblox_user_id, rank)
        except Exception as e:
            print(f"Error fetching activity data: {e}")
            await interaction.followup.send("❌ Unable to fetch activity data. Please try again later.", ephemeral=True)
            return
        
        current = activity['current']
        completion = activity['completion']
        req = db.get_rank_requirement(rank) or {}
        
        # Create embed
        embed = discord.Embed(
            title=f"📊 Activity Information for {user}",
            color=discord.Color.blue(),
            timestamp=discord.utils.utcnow()
        )
        
        # Add fields
        embed.add_field(
            name="Sessions Attended",
            value=f"{current['sessions_attended']} / {req.get('sessions_attended', 'N/A')} ({completion['sessions_attended_pct']}%)",
            inline=True
        )
        embed.add_field(
            name="Sessions Hosted",
            value=f"{current['sessions_hosted']} / {req.get('sessions_hosted', 'N/A')} ({completion['sessions_hosted_pct']}%)",
            inline=True
        )
        embed.add_field(
            name="Minutes",
            value=f"{current['minutes']} / {req.get('minutes', 'N/A')} ({completion['minutes_pct']}%)",
            inline=True
        )
        embed.add_field(
            name="Messages",
            value=f"{current['messages']} / {req.get('messages', 'N/A')} ({completion['messages_pct']}%)",
            inline=True
        )
        embed.add_field(
            name="Overall Completion",
            value=f"{completion['overall_pct']}%",
            inline=False
        )
        embed.add_field(
            name="Current Rank",
            value=f"{rank_info['name']} (Rank {rank})",
            inline=False
        )
        
        await interaction.followup.send(embed=embed, ephemeral=True)
    except Exception as e:
        print(f"Error in viewactivity command: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)


@tree.command(name='setrequirement', description='Set activity requirements for a rank')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.describe(
    requirement_type='The type of requirement (sessions_attended, sessions_hosted, minutes, messages)',
    rank='The rank number to set the requirement for',
    value='The requirement value'
)
@app_commands.checks.has_permissions(administrator=True)
async def setrequirement(interaction: discord.Interaction, requirement_type: str, rank: int, value: int):
    """Set activity requirements for a rank"""
    try:
        await interaction.response.defer(ephemeral=True)
        
        # Validate requirement type
        valid_types = ['sessions_attended', 'sessions_hosted', 'minutes', 'messages']
        requirement_type_lower = requirement_type.lower().replace(' ', '_')
        
        # Handle variations
        if requirement_type_lower in ['sessions_attended', 'session_attended', 'attended']:
            requirement_type_final = 'sessions_attended'
        elif requirement_type_lower in ['sessions_hosted', 'session_hosted', 'hosted']:
            requirement_type_final = 'sessions_hosted'
        elif requirement_type_lower in ['minutes', 'minute', 'min']:
            requirement_type_final = 'minutes'
        elif requirement_type_lower in ['messages', 'message', 'msg']:
            requirement_type_final = 'messages'
        else:
            await interaction.followup.send(f"❌ Invalid requirement type. Valid types: sessions_attended, sessions_hosted, minutes, messages", ephemeral=True)
            return
        
        # Validate value
        if value < 0:
            await interaction.followup.send("❌ Requirement value must be non-negative.", ephemeral=True)
            return
        
        # Set the requirement in database
        db.set_rank_requirement(rank, requirement_type_final, value)
        
        # Get updated requirements for display
        req = db.get_rank_requirement(rank) or {}
        
        # Create confirmation embed
        embed = discord.Embed(
            title="✅ Requirement Updated",
            description=f"Rank {rank} requirement updated successfully.",
            color=discord.Color.green(),
            timestamp=discord.utils.utcnow()
        )
        embed.add_field(
            name="Requirement Type",
            value=requirement_type_final.replace('_', ' ').title(),
            inline=True
        )
        embed.add_field(
            name="Value",
            value=str(value),
            inline=True
        )
        embed.add_field(
            name="Current Requirements",
            value=f"Sessions Attended: {req.get('sessions_attended', 0)}\nSessions Hosted: {req.get('sessions_hosted', 0)}\nMinutes: {req.get('minutes', 0)}\nMessages: {req.get('messages', 0)}",
            inline=False
        )
        
        await interaction.followup.send(embed=embed, ephemeral=True)
    except Exception as e:
        print(f"Error in setrequirement command: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)


@tree.command(name='distribute', description='Generate activity distribution report for HR leads')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.checks.has_permissions(administrator=True)
async def distribute(interaction: discord.Interaction):
    """Generate distribution report for HR leads"""
    try:
        await interaction.response.defer(ephemeral=True)
        
        verified_users_dict = db.get_all_verified_users()
        if not verified_users_dict:
            await interaction.followup.send("❌ No verified users found.", ephemeral=True)
            return
        
        # Fetch activity for all verified users
        failed_by_rank = {}  # {rank: [list of usernames]}
        all_users_data = []  # List of (username, roblox_id, rank, completion_pct)
        
        await interaction.followup.send("⏳ Processing activity data for all verified users... This may take a moment.", ephemeral=True)
        
        verified_users_dict = db.get_all_verified_users()
        processed = 0
        total = len(verified_users_dict)
        
        for discord_id, roblox_user_id in verified_users_dict.items():
            try:
                # Get username
                username = None
                try:
                    profile = await RobloxAPI.get_user_profile(roblox_user_id)
                    if profile:
                        username = profile.get('name', f"User {roblox_user_id}")
                except:
                    username = f"User {roblox_user_id}"
                
                # Get rank
                try:
                    rank_info = await RobloxAPI.get_user_group_rank(roblox_user_id, ROBLOX_GROUP_ID)
                    if not rank_info:
                        continue
                    rank = rank_info['rank']
                except:
                    continue
                
                # Get activity data
                try:
                    activity = await get_user_activity_data(roblox_user_id, rank)
                    completion = activity['completion']
                    overall_pct = completion['overall_pct']
                    
                    # Check if failed (completion < 100%)
                    if overall_pct < 100:
                        if rank not in failed_by_rank:
                            failed_by_rank[rank] = []
                        failed_by_rank[rank].append(username)
                    
                    all_users_data.append((username, roblox_user_id, rank, overall_pct))
                except Exception as e:
                    print(f"Error processing user {roblox_user_id}: {e}")
                    continue
                
                processed += 1
                # Note: We can't send multiple followup messages, so we'll just process all and send once
            except Exception as e:
                print(f"Error processing verified user: {e}")
                continue
        
        # Sort all users by completion percentage (descending) to get top 3
        all_users_data.sort(key=lambda x: x[3], reverse=True)
        top_3 = all_users_data[:3]
        
        # Create distribution embed
        embed = discord.Embed(
            title="📊 Activity Distribution Report",
            description="Distribution report for Human Resources leads",
            color=discord.Color.orange(),
            timestamp=discord.utils.utcnow()
        )
        
        # Failed staff by rank
        failed_text = ""
        if failed_by_rank:
            for rank in sorted(failed_by_rank.keys()):
                failed_list = failed_by_rank[rank]
                failed_count = len(failed_list)
                failed_text += f"**Rank {rank}**: {failed_count} failed staff\n"
        else:
            failed_text = "No failed staff found."
        
        embed.add_field(
            name="Failed Staff by Rank",
            value=failed_text,
            inline=False
        )
        
        # Failed staff list
        failed_list_text = ""
        if failed_by_rank:
            for rank in sorted(failed_by_rank.keys()):
                failed_list_text += f"**Rank {rank}:**\n"
                for username in failed_by_rank[rank][:20]:  # Limit to 20 per rank
                    failed_list_text += f"• {username}\n"
                if len(failed_by_rank[rank]) > 20:
                    failed_list_text += f"... and {len(failed_by_rank[rank]) - 20} more\n"
                failed_list_text += "\n"
        else:
            failed_list_text = "No failed staff found."
        
        if len(failed_list_text) > 1024:
            failed_list_text = failed_list_text[:1020] + "..."
        
        embed.add_field(
            name="Failed Staff List",
            value=failed_list_text,
            inline=False
        )
        
        # Top 3 staff
        top_3_text = ""
        if top_3:
            for i, (username, roblox_id, rank, pct) in enumerate(top_3, 1):
                top_3_text += f"**{i}.** {username} (Rank {rank}) - {pct}% completion\n"
        else:
            top_3_text = "No data available."
        
        embed.add_field(
            name="Top 3 Staff",
            value=top_3_text,
            inline=False
        )
        
        embed.add_field(
            name="Summary",
            value=f"Total verified users processed: {processed}\nTotal failed staff: {sum(len(v) for v in failed_by_rank.values())}",
            inline=False
        )
        
        await interaction.edit_original_response(embed=embed)
    except Exception as e:
        print(f"Error in distribute command: {e}")
        import traceback
        traceback.print_exc()
        await interaction.edit_original_response(content="❌ An error occurred. Please try again later.")


@bot.event
async def on_ready():
    import sys
    sys.stdout.flush()
    print(f'{bot.user} has connected to Discord!')
    print(f'Bot is in {len(bot.guilds)} guild(s)')
    sys.stdout.flush()
    await bot.change_presence(activity=discord.Game(name="WashVerse Car Wash"))
    
    # Start cleanup tasks
    bot.loop.create_task(cleanup_expired_codes())
    bot.loop.create_task(check_inactivity_timers())
    
    # Restore support panel views
    bot.loop.create_task(restore_support_panels())
    
    # Sync slash commands (guild-specific for instant sync)
    await asyncio.sleep(1)  # Small delay to ensure bot is fully ready
    try:
        # Try to find the guild in the bot's guilds first
        guild_id = 921922548088832050
        guild_obj = None
        for guild in bot.guilds:
            if guild.id == guild_id:
                guild_obj = guild
                break
        
        if guild_obj:
            print(f'Found guild: {guild_obj.name} (ID: {guild_id})')
        else:
            print(f'Guild {guild_id} not found in bot.guilds, using discord.Object')
            guild_obj = discord.Object(id=guild_id)
        
        print(f'Attempting to sync commands to guild {guild_id}...')
        commands_in_tree = list(tree.walk_commands())
        print(f'Commands in tree: {len(commands_in_tree)}')
        for cmd in commands_in_tree:
            print(f'  - {cmd.name}: {cmd.description}')
        sys.stdout.flush()
        
        # Force sync commands to guild
        try:
            # First, copy commands to force re-registration
            synced = await tree.sync(guild=guild_obj)
            print(f'Sync returned: {len(synced) if synced else 0} commands')
            if synced and len(synced) > 0:
                print(f'✓ Synced {len(synced)} command(s) to guild {guild_id}')
                for cmd in synced:
                    print(f'  - {cmd.name}')
            else:
                # Force sync by syncing globally as well
                print(f'Guild sync returned empty, trying global sync...')
                synced_global = await tree.sync()
                print(f'Global sync returned: {len(synced_global) if synced_global else 0} commands')
                if synced_global and len(synced_global) > 0:
                    print(f'✓ Synced {len(synced_global)} command(s) globally')
                    for cmd in synced_global:
                        print(f'  - {cmd.name}')
                print(f'All {len(commands_in_tree)} commands should be available')
        except Exception as sync_err:
            print(f'✗ Sync error: {sync_err}')
            import traceback
            traceback.print_exc()
        sys.stdout.flush()
    except Exception as e:
        print(f'✗ Failed to sync commands to guild: {e}')
        import traceback
        traceback.print_exc()
        sys.stdout.flush()
        # Fallback: try global sync
        print('Attempting global sync as fallback...')
        try:
            synced = await tree.sync()
            print(f'✓ Synced {len(synced)} command(s) globally')
            sys.stdout.flush()
        except Exception as e2:
            print(f'✗ Global sync also failed: {e2}')
            sys.stdout.flush()


@tree.command(name='verify', description='Start the Roblox account verification process')
@app_commands.describe(roblox_username='Your Roblox username')
async def verify(interaction: discord.Interaction, roblox_username: str):
    """Verify your Roblox account with Discord"""
    # Always defer immediately to prevent timeout
    try:
        await interaction.response.defer(ephemeral=False)
    except Exception as defer_error:
        # If defer fails, try to send immediate response
        try:
            await interaction.response.send_message("❌ Error starting verification. Please try again.", ephemeral=True)
        except:
            pass  # If this also fails, we can't do anything
        print(f"Failed to defer interaction: {defer_error}")
        return
    
    try:
        
        # Check if user is already verified
        # TODO: Check database/storage for existing verification
        
        # Generate verification code
        code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
        
        # Store verification code with expiry
        verification_codes[interaction.user.id] = {
            'code': code,
            'roblox_username': roblox_username,
            'expiry': datetime.now() + timedelta(seconds=VERIFICATION_TIMEOUT)
        }
        
        # Get user ID
        try:
            user_id = await RobloxAPI.get_user_id(roblox_username)
        except Exception as e:
            print(f"Error fetching Roblox user: {e}")
            await interaction.followup.send(f"❌ Unable to connect to Roblox API. Please try again in a moment.")
            if interaction.user.id in verification_codes:
                del verification_codes[interaction.user.id]
            return
        
        if user_id is None:
            await interaction.followup.send(f"❌ Could not find Roblox user: `{roblox_username}`")
            if interaction.user.id in verification_codes:
                del verification_codes[interaction.user.id]
            return
        
        embed = discord.Embed(
            title="🔐 Roblox Verification",
            description=f"Hello {interaction.user.mention}! Follow these steps to verify your Roblox account:",
            color=discord.Color.blue()
        )
        embed.add_field(
            name="Step 1",
            value=f"Add this code to your Roblox profile description:\n`{code}`",
            inline=False
        )
        embed.add_field(
            name="Step 2",
            value=f"Once you've added the code, use the `/confirm` command to complete verification.",
            inline=False
        )
        embed.add_field(
            name="⏱️ Time Limit",
            value=f"You have {VERIFICATION_TIMEOUT // 60} minutes to complete verification.",
            inline=False
        )
        embed.set_footer(text=f"Roblox Username: {roblox_username}")
        
        await interaction.followup.send(embed=embed)
    except Exception as e:
        print(f"Error in verify command: {e}")
        import traceback
        traceback.print_exc()
        try:
            await interaction.followup.send(f"❌ An error occurred during verification. Please try again later.")
        except:
            pass  # If followup also fails, there's nothing we can do
        if interaction.user.id in verification_codes:
            del verification_codes[interaction.user.id]


@tree.command(name='confirm', description='Confirm your verification after adding the code to your Roblox profile')
async def confirm(interaction: discord.Interaction):
    """Confirm verification by checking Roblox profile"""
    # Always defer immediately to prevent timeout
    try:
        await interaction.response.defer(ephemeral=False)
    except Exception as defer_error:
        # If defer fails, try to send immediate response
        try:
            await interaction.response.send_message("❌ Error starting confirmation. Please try again.", ephemeral=True)
        except:
            pass  # If this also fails, we can't do anything
        print(f"Failed to defer interaction: {defer_error}")
        return
    
    try:
        
        if interaction.user.id not in verification_codes:
            await interaction.followup.send("❌ You don't have a pending verification! Use `/verify <roblox_username>` first.")
            return
        
        verification = verification_codes[interaction.user.id]
        
        # Check if expired
        if datetime.now() > verification['expiry']:
            await interaction.followup.send("❌ Your verification code has expired! Please use `/verify <roblox_username>` again.")
            del verification_codes[interaction.user.id]
            return
        
        roblox_username = verification['roblox_username']
        code = verification['code']
        
        # Get user ID
        try:
            user_id = await RobloxAPI.get_user_id(roblox_username)
        except Exception as e:
            print(f"Error fetching Roblox user in confirm: {e}")
            await interaction.followup.send("❌ Unable to connect to Roblox API. Please try again in a moment.")
            return
        
        if user_id is None:
            await interaction.followup.send("❌ Could not find your Roblox account. Please try again.")
            del verification_codes[interaction.user.id]
            return
        
        # Check if user is in the group
        try:
            if not await RobloxAPI.user_in_group(user_id, ROBLOX_GROUP_ID):
                await interaction.followup.send(f"❌ You must be a member of the WashVerse group to verify! Join here: https://www.roblox.com/groups/{ROBLOX_GROUP_ID}")
                del verification_codes[interaction.user.id]
                return
        except Exception as e:
            print(f"Error checking group membership: {e}")
            await interaction.followup.send("❌ Unable to verify group membership. Please try again in a moment.")
            return
        
        # Check profile description for code
        try:
            description = await RobloxAPI.get_user_description(user_id)
        except Exception as e:
            print(f"Error fetching user description: {e}")
            await interaction.followup.send("❌ Unable to fetch your Roblox profile. Please try again in a moment.")
            return
        
        if code not in description:
            await interaction.followup.send(f"❌ Verification code not found in your Roblox profile description!\n\nPlease add this code: `{code}`\nThen use `/confirm` again.")
            return
        
        # Verification successful!
        # Get user's rank
        try:
            rank_info = await RobloxAPI.get_user_group_rank(user_id, ROBLOX_GROUP_ID)
        except Exception as e:
            print(f"Error fetching rank: {e}")
            rank_info = None
        
        # Remove verification code
        del verification_codes[interaction.user.id]
        
        # Collect roles to assign
        roles_to_assign = []
        role_messages = []
        
        # Assign verified role
        if VERIFIED_ROLE_ID:
            verified_role = interaction.guild.get_role(int(VERIFIED_ROLE_ID))
            if verified_role:
                roles_to_assign.append(verified_role)
            else:
                role_messages.append("(Verified role not found)")
        
        # Assign rank-based role(s)
        if rank_info:
            rank_id = rank_info['rank']
            rank_name = rank_info['name']
            
            # Get role(s) to assign from mapping (supports single role or comma-separated roles)
            role_data = RANK_ROLE_MAPPING.get(str(rank_id))
            if role_data:
                # Handle comma-separated role IDs
                role_ids = [r.strip() for r in str(role_data).split(',')]
                assigned_count = 0
                
                for role_id in role_ids:
                    role = interaction.guild.get_role(int(role_id))
                    if role:
                        roles_to_assign.append(role)
                        assigned_count += 1
                
                if assigned_count > 0:
                    if assigned_count == 1:
                        role_messages.append(f"**{rank_name}** role")
                    else:
                        role_messages.append(f"**{rank_name}** ({assigned_count} roles)")
                else:
                    role_messages.append(f"**{rank_name}** (role(s) not found)")
            else:
                role_messages.append(f"**{rank_name}** (no role mapping found)")
        else:
            role_messages.append("(rank information unavailable)")
        
        # Set nickname to Roblox username
        try:
            await interaction.user.edit(nick=roblox_username)
        except discord.Forbidden:
            print(f"Could not set nickname for {interaction.user.id}: Missing permissions")
        except Exception as e:
            print(f"Error setting nickname: {e}")
        
        # Assign all roles at once
        if roles_to_assign:
            try:
                await interaction.user.add_roles(*roles_to_assign)
                
                # Store verified user
                db.add_verified_user(interaction.user.id, user_id)
                
                # Create embed with assigned roles
                embed = discord.Embed(
                    title="✅ Verification Successful!",
                    description=f"Your Roblox account **{roblox_username}** has been successfully verified!",
                    color=discord.Color.green()
                )
                
                # List assigned roles
                role_names = [role.mention for role in roles_to_assign]
                if role_names:
                    embed.add_field(
                        name="🎭 Assigned Roles",
                        value="\n".join(role_names) if role_names else "None",
                        inline=False
                    )
                
                # Add rank info if available
                if rank_info:
                    embed.add_field(
                        name="📊 Your Rank",
                        value=f"**{rank_info['name']}** (Rank {rank_info['rank']})",
                        inline=True
                    )
                
                embed.add_field(
                    name="👤 Nickname",
                    value=f"Your nickname has been set to: **{roblox_username}**",
                    inline=False
                )
                
                embed.set_footer(text="Use /getroles to update your roles if your rank changes!")
                
                await interaction.followup.send(embed=embed)
            except discord.Forbidden:
                # Store verified user even if role assignment fails
                db.add_verified_user(interaction.user.id, user_id)
                embed = discord.Embed(
                    title="✅ Verification Successful!",
                    description="However, I don't have permission to assign roles.",
                    color=discord.Color.orange()
                )
                await interaction.followup.send(embed=embed)
            except Exception as e:
                # Store verified user even if role assignment fails
                db.add_verified_user(interaction.user.id, user_id)
                embed = discord.Embed(
                    title="✅ Verification Successful!",
                    description=f"Error assigning roles: {str(e)}",
                    color=discord.Color.orange()
                )
                await interaction.followup.send(embed=embed)
        else:
            # Store verified user even if no roles to assign
            db.add_verified_user(interaction.user.id, user_id)
            embed = discord.Embed(
                title="✅ Verification Successful!",
                description="However, no roles were configured to assign.",
                color=discord.Color.orange()
            )
            if role_messages:
                embed.add_field(
                    name="⚠️ Note",
                    value="\n".join(role_messages),
                    inline=False
                )
            await interaction.followup.send(embed=embed)
        
        # TODO: Store verification in database/storage
        # TODO: Remove code from user's description (optional)
    except Exception as e:
        print(f"Error in confirm command: {e}")
        import traceback
        traceback.print_exc()
        try:
            await interaction.followup.send(f"❌ An error occurred during verification confirmation. Please try again later.")
        except:
            pass  # If followup also fails, there's nothing we can do


@tree.command(name='getroles', description='Update your roles based on your current Roblox rank')
@app_commands.guilds(discord.Object(id=921922548088832050))
async def getroles(interaction: discord.Interaction):
    """Update roles based on current Roblox rank"""
    # Defer immediately
    try:
        await interaction.response.defer(ephemeral=False)
    except Exception as defer_error:
        print(f"Failed to defer getroles interaction: {defer_error}")
        return
    
    try:
        # Check if user is verified
        roblox_user_id = db.get_verified_user(interaction.user.id)
        if not roblox_user_id:
            await interaction.followup.send("❌ You are not verified! Use `/verify <roblox_username>` to verify your account first.")
            return
        
        # Get current rank
        try:
            rank_info = await RobloxAPI.get_user_group_rank(roblox_user_id, ROBLOX_GROUP_ID)
        except Exception as e:
            print(f"Error fetching rank in getroles: {e}")
            await interaction.followup.send("❌ Unable to fetch your Roblox rank. Please try again later.")
            return
        
        if not rank_info:
            await interaction.followup.send("❌ Could not determine your rank. Make sure you're still in the group.")
            return
        
        # Get user's current roles (excluding @everyone)
        current_roles = [role for role in interaction.user.roles if role.id != interaction.guild.id]
        
        # Determine which roles should be assigned based on rank
        roles_to_assign = []
        roles_to_remove = []
        
        # Add verified role if configured
        if VERIFIED_ROLE_ID:
            verified_role = interaction.guild.get_role(int(VERIFIED_ROLE_ID))
            if verified_role and verified_role not in current_roles:
                roles_to_assign.append(verified_role)
        
        # Get rank-based roles
        rank_id = str(rank_info['rank'])
        rank_role_ids = RANK_ROLE_MAPPING.get(rank_id)
        
        if rank_role_ids:
            # Handle comma-separated role IDs
            target_role_ids = [r.strip() for r in str(rank_role_ids).split(',')]
            target_roles = []
            
            for role_id in target_role_ids:
                role = interaction.guild.get_role(int(role_id))
                if role:
                    target_roles.append(role)
            
            # Add roles that should be assigned but aren't
            for role in target_roles:
                if role not in current_roles:
                    roles_to_assign.append(role)
            
            # Find roles to remove (rank roles from other ranks)
            for rank_key, role_ids_str in RANK_ROLE_MAPPING.items():
                if rank_key != rank_id:  # Skip current rank
                    other_role_ids = [r.strip() for r in str(role_ids_str).split(',')]
                    for role_id in other_role_ids:
                        role = interaction.guild.get_role(int(role_id))
                        if role and role in current_roles:
                            # Only remove if it's a rank role (not verified role)
                            if role.id != int(VERIFIED_ROLE_ID) if VERIFIED_ROLE_ID else True:
                                if role not in roles_to_remove:
                                    roles_to_remove.append(role)
        else:
            # No rank mapping, remove all rank roles
            for rank_key, role_ids_str in RANK_ROLE_MAPPING.items():
                other_role_ids = [r.strip() for r in str(role_ids_str).split(',')]
                for role_id in other_role_ids:
                    role = interaction.guild.get_role(int(role_id))
                    if role and role in current_roles:
                        if role.id != int(VERIFIED_ROLE_ID) if VERIFIED_ROLE_ID else True:
                            if role not in roles_to_remove:
                                roles_to_remove.append(role)
        
        # Apply role changes
        changes_made = False
        change_messages = []
        
        if roles_to_assign:
            try:
                await interaction.user.add_roles(*roles_to_assign)
                changes_made = True
                role_names = [role.mention for role in roles_to_assign]
                change_messages.append(f"✅ Added: {', '.join(role_names)}")
            except discord.Forbidden:
                change_messages.append("❌ Could not add roles: Missing permissions")
            except Exception as e:
                change_messages.append(f"❌ Error adding roles: {str(e)}")
        
        if roles_to_remove:
            try:
                await interaction.user.remove_roles(*roles_to_remove)
                changes_made = True
                role_names = [role.mention for role in roles_to_remove]
                change_messages.append(f"🗑️ Removed: {', '.join(role_names)}")
            except discord.Forbidden:
                change_messages.append("❌ Could not remove roles: Missing permissions")
            except Exception as e:
                change_messages.append(f"❌ Error removing roles: {str(e)}")
        
        # Send response
        embed = discord.Embed(
            title="🔄 Role Update",
            color=discord.Color.blue() if changes_made else discord.Color.green()
        )
        
        embed.add_field(
            name="📊 Your Current Rank",
            value=f"**{rank_info['name']}** (Rank {rank_info['rank']})",
            inline=False
        )
        
        if changes_made:
            embed.description = "Your roles have been updated!"
            embed.add_field(
                name="Changes",
                value="\n".join(change_messages),
                inline=False
            )
        else:
            embed.description = "Your roles are already up to date! No changes needed."
        
        await interaction.followup.send(embed=embed)
        
    except Exception as e:
        print(f"Error in getroles command: {e}")
        import traceback
        traceback.print_exc()
        try:
            await interaction.followup.send("❌ An error occurred while updating your roles. Please try again later.")
        except:
            pass


@tree.command(name='checkrank', description='Check your current Roblox rank')
async def checkrank(interaction: discord.Interaction):
    """Check your verified Roblox rank"""
    roblox_user_id = db.get_verified_user(interaction.user.id)
    if not roblox_user_id:
        await interaction.response.send_message("❌ You are not verified! Use `/verify <roblox_username>` to verify your account first.", ephemeral=True)
        return
    
    try:
        await interaction.response.defer(ephemeral=True)
        rank_info = await RobloxAPI.get_user_group_rank(roblox_user_id, ROBLOX_GROUP_ID)
        
        if rank_info:
            embed = discord.Embed(
                title="📊 Your Rank",
                description=f"**{rank_info['name']}** (Rank {rank_info['rank']})",
                color=discord.Color.blue()
            )
            await interaction.followup.send(embed=embed, ephemeral=True)
        else:
            await interaction.followup.send("❌ Could not determine your rank. Make sure you're still in the group.", ephemeral=True)
    except Exception as e:
        print(f"Error in checkrank: {e}")
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)


@tree.command(name='unverify', description='Unlink your Roblox account')
async def unverify(interaction: discord.Interaction):
    """Unverify your Roblox account"""
    roblox_user_id = db.get_verified_user(interaction.user.id)
    if not roblox_user_id:
        await interaction.response.send_message("❌ You are not verified!", ephemeral=True)
        return
    
    try:
        db.remove_verified_user(interaction.user.id)
        await interaction.response.send_message("✅ Your Roblox account has been unlinked.", ephemeral=True)
    except Exception as e:
        print(f"Error in unverify: {e}")
        await interaction.response.send_message("❌ An error occurred. Please try again later.", ephemeral=True)


# ============================================================================
# MODERATION COMMANDS
# ============================================================================

def parse_time(time_str: str) -> timedelta:
    """Parse time string like '5m', '1h', '2d', '30s' into timedelta"""
    import re
    time_str = time_str.lower().strip()
    match = re.match(r'^(\d+)([smhd])$', time_str)
    if not match:
        raise ValueError(f"Invalid time format: {time_str}. Use format like '5m', '1h', '2d', '30s'")
    amount = int(match.group(1))
    unit = match.group(2)
    if unit == 's':
        return timedelta(seconds=amount)
    elif unit == 'm':
        return timedelta(minutes=amount)
    elif unit == 'h':
        return timedelta(hours=amount)
    elif unit == 'd':
        return timedelta(days=amount)
    else:
        raise ValueError(f"Unknown time unit: {unit}")

def format_timedelta(td: timedelta) -> str:
    """Format timedelta as human-readable string"""
    total_seconds = int(td.total_seconds())
    days = total_seconds // 86400
    hours = (total_seconds % 86400) // 3600
    minutes = (total_seconds % 3600) // 60
    seconds = total_seconds % 60
    parts = []
    if days > 0:
        parts.append(f"{days} day{'s' if days != 1 else ''}")
    if hours > 0:
        parts.append(f"{hours} hour{'s' if hours != 1 else ''}")
    if minutes > 0:
        parts.append(f"{minutes} minute{'s' if minutes != 1 else ''}")
    if seconds > 0 or not parts:
        parts.append(f"{seconds} second{'s' if seconds != 1 else ''}")
    return ", ".join(parts)

async def send_mod_log(interaction: discord.Interaction, embed: discord.Embed):
    """Send mod log to mod log channel"""
    if MOD_LOG_CHANNEL_ID:
        try:
            mod_channel = interaction.guild.get_channel(MOD_LOG_CHANNEL_ID)
            if mod_channel:
                await mod_channel.send(embed=embed)
        except Exception as e:
            print(f"Error sending mod log: {e}")

async def send_support_log(guild: discord.Guild, embed: discord.Embed):
    """Send support log to support log channel"""
    if SUPPORT_LOG_CHANNEL_ID:
        try:
            log_channel = guild.get_channel(SUPPORT_LOG_CHANNEL_ID)
            if log_channel:
                await log_channel.send(embed=embed)
        except Exception as e:
            print(f"Error sending support log: {e}")

def get_next_case_id() -> int:
    """Get next case ID from database"""
    return db.get_next_case_id()

async def send_dm_to_user(user: discord.Member, action: str, case_id: int, reason: str, duration: str = None):
    """Send DM to user when they are moderated"""
    try:
        embed = discord.Embed(
            title=f"🔨 You have been {action}",
            color=discord.Color.red(),
            timestamp=discord.utils.utcnow()
        )
        embed.add_field(name="📋 Case ID", value=f"#{case_id}", inline=False)
        if duration:
            embed.add_field(name="⏱️ Duration", value=duration, inline=False)
        embed.add_field(name="📝 Reason", value=reason, inline=False)
        embed.set_footer(text="This is an automated message from the moderation system")
        await user.send(embed=embed)
    except discord.Forbidden:
        # User has DMs disabled, that's okay
        pass
    except Exception as e:
        print(f"Error sending DM to user {user.id}: {e}")

@tree.command(name='timeout', description='Timeout a user')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.describe(
    user='The user to timeout',
    time='Timeout duration (e.g., 5m, 1h, 2d, 30s)',
    reason='Reason for the timeout',
    proof='Proof (optional)'
)
@app_commands.checks.has_permissions(moderate_members=True)
async def timeout(interaction: discord.Interaction, user: discord.Member, time: str, reason: str = "No reason provided", proof: str = None):
    """Timeout a user and log the action"""
    try:
        await interaction.response.defer()
        
        # Parse time
        try:
            duration = parse_time(time)
            duration_str = format_timedelta(duration)
        except ValueError as e:
            await interaction.followup.send(f"❌ {str(e)}", ephemeral=True)
            return
        
        # Check if moderator can timeout this user
        if user.top_role >= interaction.user.top_role and interaction.user != interaction.guild.owner:
            await interaction.followup.send("❌ You cannot timeout someone with a higher or equal role!", ephemeral=True)
            return
        
        # Get case ID
        case_id = get_next_case_id()
        
        # Timeout the user (use discord.utils.utcnow() for timezone-aware datetime)
        timeout_until = discord.utils.utcnow() + duration
        await user.timeout(timeout_until, reason=reason)
        
        # Send DM to user (without proof)
        await send_dm_to_user(user, "timed out", case_id, reason, duration_str)
        
        # Create mod log embed (with proof)
        embed = discord.Embed(
            title="🔨 Timeout",
            color=discord.Color.orange(),
            timestamp=discord.utils.utcnow()
        )
        embed.add_field(name="📋 Case ID", value=f"#{case_id}", inline=False)
        embed.add_field(name="👤 User", value=f"{user.mention} ({user.id})", inline=False)
        embed.add_field(name="👮 Moderator", value=f"{interaction.user.mention} ({interaction.user.id})", inline=False)
        embed.add_field(name="⏱️ Duration", value=duration_str, inline=False)
        embed.add_field(name="📝 Reason", value=reason, inline=False)
        if proof:
            embed.add_field(name="📎 Proof", value=proof, inline=False)
        embed.set_footer(text=f"User ID: {user.id}")
        
        # Send mod log
        await send_mod_log(interaction, embed)
        
        # Add to mod logs storage
        db.add_mod_log(user.id, interaction.user.id, 'timeout', reason, proof, duration_str, case_id)
        
        await interaction.followup.send(f"✅ {user.mention} has been timed out for {duration_str}. Case ID: #{case_id}")
    except discord.Forbidden:
        await interaction.followup.send("❌ I don't have permission to timeout this user!", ephemeral=True)
    except Exception as e:
        print(f"Error in timeout command: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)

@tree.command(name='warn', description='Warn a user')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.describe(
    user='The user to warn',
    reason='Reason for the warning',
    proof='Proof (optional)'
)
@app_commands.checks.has_permissions(moderate_members=True)
async def warn(interaction: discord.Interaction, user: discord.Member, reason: str = "No reason provided", proof: str = None):
    """Warn a user and log the action"""
    try:
        await interaction.response.defer()
        
        # Get case ID
        case_id = get_next_case_id()
        
        # Send DM to user (without proof)
        await send_dm_to_user(user, "warned", case_id, reason)
        
        # Create mod log embed (with proof)
        embed = discord.Embed(
            title="🔨 Warn",
            color=discord.Color.yellow(),
            timestamp=discord.utils.utcnow()
        )
        embed.add_field(name="📋 Case ID", value=f"#{case_id}", inline=False)
        embed.add_field(name="👤 User", value=f"{user.mention} ({user.id})", inline=False)
        embed.add_field(name="👮 Moderator", value=f"{interaction.user.mention} ({interaction.user.id})", inline=False)
        embed.add_field(name="📝 Reason", value=reason, inline=False)
        if proof:
            embed.add_field(name="📎 Proof", value=proof, inline=False)
        embed.set_footer(text=f"User ID: {user.id}")
        
        # Send mod log
        await send_mod_log(interaction, embed)
        
        # Add to mod logs storage
        db.add_mod_log(user.id, interaction.user.id, 'warn', reason, proof, None, case_id)
        
        await interaction.followup.send(f"✅ {user.mention} has been warned. Case ID: #{case_id}")
    except Exception as e:
        print(f"Error in warn command: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)

@tree.command(name='kick', description='Kick a user from the server')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.describe(
    user='The user to kick',
    reason='Reason for the kick',
    proof='Proof (optional)'
)
@app_commands.checks.has_permissions(kick_members=True)
async def kick(interaction: discord.Interaction, user: discord.Member, reason: str = "No reason provided", proof: str = None):
    """Kick a user and log the action"""
    try:
        await interaction.response.defer()
        
        # Check if moderator can kick this user
        if user.top_role >= interaction.user.top_role and interaction.user != interaction.guild.owner:
            await interaction.followup.send("❌ You cannot kick someone with a higher or equal role!", ephemeral=True)
            return
        
        # Get case ID
        case_id = get_next_case_id()
        
        # Send DM to user (without proof) before kicking
        await send_dm_to_user(user, "kicked", case_id, reason)
        
        # Create mod log embed (with proof)
        embed = discord.Embed(
            title="🔨 Kick",
            color=discord.Color.red(),
            timestamp=discord.utils.utcnow()
        )
        embed.add_field(name="📋 Case ID", value=f"#{case_id}", inline=False)
        embed.add_field(name="👤 User", value=f"{user.mention} ({user.id})", inline=False)
        embed.add_field(name="👮 Moderator", value=f"{interaction.user.mention} ({interaction.user.id})", inline=False)
        embed.add_field(name="📝 Reason", value=reason, inline=False)
        if proof:
            embed.add_field(name="📎 Proof", value=proof, inline=False)
        embed.set_footer(text=f"User ID: {user.id}")
        
        # Send mod log before kicking (so it's logged even if kick fails)
        await send_mod_log(interaction, embed)
        
        # Add to mod logs storage
        db.add_mod_log(user.id, interaction.user.id, 'kick', reason, proof, None, case_id)
        
        # Kick the user
        await user.kick(reason=reason)
        await interaction.followup.send(f"✅ {user.mention} has been kicked from the server. Case ID: #{case_id}")
    except discord.Forbidden:
        await interaction.followup.send("❌ I don't have permission to kick this user!", ephemeral=True)
    except Exception as e:
        print(f"Error in kick command: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)

@tree.command(name='tempban', description='Temporarily ban a user from the server')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.describe(
    user='The user to temporarily ban',
    time='Ban duration (e.g., 5m, 1h, 2d, 30s)',
    reason='Reason for the ban',
    proof='Proof (optional)'
)
@app_commands.checks.has_permissions(ban_members=True)
async def tempban(interaction: discord.Interaction, user: discord.Member, time: str, reason: str = "No reason provided", proof: str = None):
    """Temporarily ban a user and log the action"""
    try:
        await interaction.response.defer()
        
        # Parse time
        try:
            duration = parse_time(time)
            duration_str = format_timedelta(duration)
        except ValueError as e:
            await interaction.followup.send(f"❌ {str(e)}", ephemeral=True)
            return
        
        # Check if moderator can ban this user
        if user.top_role >= interaction.user.top_role and interaction.user != interaction.guild.owner:
            await interaction.followup.send("❌ You cannot ban someone with a higher or equal role!", ephemeral=True)
            return
        
        # Get case ID
        case_id = get_next_case_id()
        
        # Send DM to user (without proof) before banning
        await send_dm_to_user(user, "temporarily banned", case_id, reason, duration_str)
        
        # Create mod log embed (with proof)
        embed = discord.Embed(
            title="🔨 Temporary Ban",
            color=discord.Color.red(),
            timestamp=discord.utils.utcnow()
        )
        embed.add_field(name="📋 Case ID", value=f"#{case_id}", inline=False)
        embed.add_field(name="👤 User", value=f"{user.mention} ({user.id})", inline=False)
        embed.add_field(name="👮 Moderator", value=f"{interaction.user.mention} ({interaction.user.id})", inline=False)
        embed.add_field(name="⏱️ Duration", value=duration_str, inline=False)
        embed.add_field(name="📝 Reason", value=reason, inline=False)
        if proof:
            embed.add_field(name="📎 Proof", value=proof, inline=False)
        embed.set_footer(text=f"User ID: {user.id}")
        
        # Send mod log
        await send_mod_log(interaction, embed)
        
        # Add to mod logs storage
        db.add_mod_log(user.id, interaction.user.id, 'tempban', reason, proof, duration_str, case_id)
        
        # Ban the user
        await user.ban(reason=reason, delete_message_days=0)
        
        # Schedule unban (store in a simple dict for now - in production use a proper task scheduler)
        unban_time = discord.utils.utcnow() + duration
        # TODO: Implement proper unban scheduling (use asyncio tasks or database)
        
        await interaction.followup.send(f"✅ {user.mention} has been temporarily banned for {duration_str}. Case ID: #{case_id}")
    except discord.Forbidden:
        await interaction.followup.send("❌ I don't have permission to ban this user!", ephemeral=True)
    except Exception as e:
        print(f"Error in tempban command: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)

@tree.command(name='ban', description='Permanently ban a user from the server')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.describe(
    user='The user to ban',
    reason='Reason for the ban',
    proof='Proof (optional)'
)
@app_commands.checks.has_permissions(ban_members=True)
async def ban(interaction: discord.Interaction, user: discord.Member, reason: str = "No reason provided", proof: str = None):
    """Permanently ban a user and log the action"""
    try:
        await interaction.response.defer()
        
        # Check if moderator can ban this user
        if user.top_role >= interaction.user.top_role and interaction.user != interaction.guild.owner:
            await interaction.followup.send("❌ You cannot ban someone with a higher or equal role!", ephemeral=True)
            return
        
        # Get case ID
        case_id = get_next_case_id()
        
        # Send DM to user (without proof) before banning
        await send_dm_to_user(user, "permanently banned", case_id, reason)
        
        # Create mod log embed (with proof)
        embed = discord.Embed(
            title="🔨 Ban",
            color=discord.Color.dark_red(),
            timestamp=discord.utils.utcnow()
        )
        embed.add_field(name="📋 Case ID", value=f"#{case_id}", inline=False)
        embed.add_field(name="👤 User", value=f"{user.mention} ({user.id})", inline=False)
        embed.add_field(name="👮 Moderator", value=f"{interaction.user.mention} ({interaction.user.id})", inline=False)
        embed.add_field(name="📝 Reason", value=reason, inline=False)
        if proof:
            embed.add_field(name="📎 Proof", value=proof, inline=False)
        embed.set_footer(text=f"User ID: {user.id}")
        
        # Send mod log
        await send_mod_log(interaction, embed)
        
        # Add to mod logs storage
        db.add_mod_log(user.id, interaction.user.id, 'ban', reason, proof, None, case_id)
        
        # Ban the user
        await user.ban(reason=reason, delete_message_days=0)
        await interaction.followup.send(f"✅ {user.mention} has been permanently banned from the server. Case ID: #{case_id}")
    except discord.Forbidden:
        await interaction.followup.send("❌ I don't have permission to ban this user!", ephemeral=True)
    except Exception as e:
        print(f"Error in ban command: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)

@tree.command(name='chatlock', description='Lock the current channel for 5 minutes')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.checks.has_permissions(manage_channels=True)
async def chatlock(interaction: discord.Interaction):
    """Lock the current channel for 5 minutes"""
    try:
        await interaction.response.defer()
        channel = interaction.channel
        
        if channel.id in locked_channels:
            await interaction.followup.send("❌ This channel is already locked!", ephemeral=True)
            return
        
        # Store original permissions for all roles that can view the channel
        role_permissions = {}
        
        # Lock the channel for all roles (including @everyone)
        # First handle @everyone role
        overwrite = channel.overwrites_for(interaction.guild.default_role)
        original_permission = overwrite.send_messages
        role_permissions[interaction.guild.default_role.id] = original_permission
        overwrite.send_messages = False
        await channel.set_permissions(interaction.guild.default_role, overwrite=overwrite)
        
        # Then handle all other roles that have permission overwrites
        for role, overwrite in channel.overwrites.items():
            if isinstance(role, discord.Role):
                # Only lock roles that have view_channel permission (or no explicit deny)
                if overwrite.view_channel is not False:  # Role can view the channel
                    original_permission = overwrite.send_messages
                    role_permissions[role.id] = original_permission
                    overwrite.send_messages = False
                    await channel.set_permissions(role, overwrite=overwrite)
        
        # Store the locked state
        locked_channels[channel.id] = role_permissions
        
        # Send lock message
        lock_embed = discord.Embed(
            title="🔒 Channel Locked",
            description="This channel has been locked for 5 minutes.",
            color=discord.Color.red(),
            timestamp=datetime.utcnow()
        )
        lock_embed.set_footer(text=f"Locked by {interaction.user}")
        await channel.send(embed=lock_embed)
        
        await interaction.followup.send("✅ Channel locked for 5 minutes.", ephemeral=True)
        
        # Unlock after 5 minutes
        await asyncio.sleep(300)  # 5 minutes
        
        if channel.id in locked_channels:
            role_permissions = locked_channels[channel.id]
            
            # Restore @everyone permissions
            overwrite = channel.overwrites_for(interaction.guild.default_role)
            overwrite.send_messages = role_permissions.get(interaction.guild.default_role.id)
            await channel.set_permissions(interaction.guild.default_role, overwrite=overwrite)
            
            # Restore all other role permissions
            for role_id, original_permission in role_permissions.items():
                if role_id != interaction.guild.default_role.id:
                    role = interaction.guild.get_role(role_id)
                    if role:
                        overwrite = channel.overwrites_for(role)
                        overwrite.send_messages = original_permission
                        await channel.set_permissions(role, overwrite=overwrite)
            
            # Remove from locked channels
            del locked_channels[channel.id]
            
            unlock_embed = discord.Embed(
                title="🔓 Channel Unlocked",
                description="This channel has been unlocked.",
                color=discord.Color.green(),
                timestamp=datetime.utcnow()
            )
            await channel.send(embed=unlock_embed)
    except discord.Forbidden:
        await interaction.followup.send("❌ I don't have permission to manage this channel!", ephemeral=True)
    except Exception as e:
        print(f"Error in chatlock command: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)

@tree.command(name='modlogs', description='View moderation logs for a user')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.describe(user='The user to view mod logs for')
@app_commands.checks.has_permissions(view_audit_log=True)
async def modlogs(interaction: discord.Interaction, user: discord.Member):
    """View moderation logs for a user"""
    try:
        await interaction.response.defer(ephemeral=True)
        
        logs = db.get_mod_logs(user.id)
        if not logs or len(logs) == 0:
            await interaction.followup.send(f"❌ No moderation logs found for {user.mention}.", ephemeral=True)
            return
        
        # Database already returns logs ordered by timestamp DESC, so no need to reverse
        
        embed = discord.Embed(
            title=f"📋 Moderation Logs for {user.display_name}",
            description=f"Total infractions: {len(logs)}",
            color=discord.Color.blue(),
            timestamp=discord.utils.utcnow()
        )
        
        # Show up to 10 most recent logs
        for i, log_entry in enumerate(logs[:10], 1):
            moderator = interaction.guild.get_member(log_entry['moderator_id'])
            moderator_name = moderator.mention if moderator else f"Unknown ({log_entry['moderator_id']})"
            
            case_id = log_entry.get('case_id', 'N/A')
            value = f"**Case ID:** #{case_id}\n"
            value += f"**Moderator:** {moderator_name}\n"
            if log_entry.get('duration'):
                value += f"**Duration:** {log_entry['duration']}\n"
            value += f"**Reason:** {log_entry.get('reason', 'N/A')}\n"
            if log_entry.get('proof'):
                value += f"**Proof:** {log_entry['proof']}\n"
            timestamp = log_entry['timestamp']
            if isinstance(timestamp, datetime):
                value += f"**Time:** {timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}"
            else:
                value += f"**Time:** {timestamp}"
            
            embed.add_field(
                name=f"{i}. {log_entry.get('action_type', 'UNKNOWN').upper()}",
                value=value,
                inline=False
            )
        
        if len(logs) > 10:
            embed.set_footer(text=f"Showing 10 most recent. Total: {len(logs)}")
        
        await interaction.followup.send(embed=embed, ephemeral=True)
    except Exception as e:
        print(f"Error in modlogs command: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)

@tree.command(name='modlog-remove', description='Remove a moderation log entry by case ID')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.describe(
    user='The user whose mod log to modify',
    case_id='The case ID to remove'
)
@app_commands.checks.has_permissions(manage_guild=True)
async def modlog_remove(interaction: discord.Interaction, user: discord.Member, case_id: int):
    """Remove a moderation log entry by case ID"""
    try:
        await interaction.response.defer(ephemeral=True)
        
        # Check if user has any mod logs and find the entry
        logs = db.get_mod_logs(user.id)
        removed_entry = None
        for log_entry in logs:
            if log_entry.get('case_id') == case_id:
                removed_entry = log_entry
                break
        
        if not removed_entry:
            await interaction.followup.send(f"❌ Case ID #{case_id} not found for {user.mention}.", ephemeral=True)
            return
        
        # Remove the log entry from database
        db.remove_mod_log(case_id)
        
        # Create confirmation embed
        embed = discord.Embed(
            title="✅ Mod Log Removed",
            color=discord.Color.green(),
            timestamp=discord.utils.utcnow()
        )
        embed.add_field(name="👤 User", value=f"{user.mention} ({user.id})", inline=False)
        embed.add_field(name="📋 Case ID", value=f"#{case_id}", inline=False)
        embed.add_field(name="🔨 Action", value=removed_entry.get('action_type', 'Unknown').upper(), inline=False)
        embed.add_field(name="👮 Removed by", value=f"{interaction.user.mention} ({interaction.user.id})", inline=False)
        embed.set_footer(text=f"Case ID: {case_id}")
        
        await interaction.followup.send(embed=embed, ephemeral=True)
    except Exception as e:
        print(f"Error in modlog-remove command: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)


# ============================================================================
# GROUP ADMINISTRATION COMMANDS
# ============================================================================

def generate_hr_letter(action_type: str, user_mention: str, date: datetime, reason: str, warning_number: str = None) -> str:
    """Generate HR letter in the specified format"""
    date_str = date.strftime("%m/%d/%Y")
    
    # Determine action-specific content
    if action_type == "suspend":
        title = "SUSPENSION NOTICE"
        opening = f"Greetings, {user_mention}. After a thorough discussion with the Human Resources Department, it is with deep regret to inform you that as of {date_str}, you have been suspended due to {reason}."
        closing = "We hope to see you improve from your previous performance(s) within WashVerse. Please note that this suspension is temporary. If you violate our regulations again, you will face further consequences, up to and including termination."
    elif action_type == "demote":
        title = "DEMOTION NOTICE"
        opening = f"Greetings, {user_mention}. After a thorough discussion with the Human Resources Department, it is with deep regret to inform you that as of {date_str}, you have been demoted due to {reason}."
        closing = "We hope to see you improve from your previous performance(s) within WashVerse. Please note that continued violations may result in further consequences, up to and including termination."
    elif action_type == "terminate":
        title = "TERMINATION NOTICE"
        opening = f"Greetings, {user_mention}. After a thorough discussion with the Human Resources Department, it is with deep regret to inform you that as of {date_str}, you have been terminated from your position due to {reason}."
        closing = "We appreciate the time you spent with WashVerse and wish you the best in your future endeavors."
    elif action_type == "warn":
        title = "WARNING NOTICE"
        opening = f"Greetings, {user_mention}. After a thorough discussion with the Human Resources Department, it is with deep regret to inform you that as of {date_str}, you have been warned due to {reason}."
        warning_text = f"Please note that this is your {warning_number} warning. If you violate our regulations again, you will receive a{'nother' if warning_number != 'FIRST' else ' second'} warning, and if you fail to change your behaviors, you will be terminated from your position."
        closing = f"We hope to see you improve from your previous performance(s) within WashVerse. {warning_text} We wish you the best of luck during your career here at WashVerse!"
    elif action_type == "loa":
        title = "LEAVE OF ABSENCE NOTICE"
        opening = f"Greetings, {user_mention}. After a thorough discussion with the Human Resources Department, you have been granted a Leave of Absence starting {date_str}."
        closing = "We hope this time allows you to address your personal matters. We look forward to your return and wish you the best during this period."
    else:
        title = "NOTICE"
        opening = f"Greetings, {user_mention}. After a thorough discussion with the Human Resources Department, it is with deep regret to inform you that as of {date_str}, action has been taken due to {reason}."
        closing = "We hope to see you improve from your previous performance(s) within WashVerse."
    
    letter = f"""{title}
{opening} While working at WashVerse, you are expected to perform your duties efficiently and represent WashVerse accordingly.
In addition, there are a set of regulations and expectations that you must abide by to prevent any consequences within WashWorks.
Rules and Regulations:
➜ You are not permitted to discuss this letter or your outcome results with anyone.
➜ Do not cause drama or unnecessary events due to your outcome.
{closing}
If you have any questions or concerns, please don't hesitate to contact me or another member of the Human Resources Department. Have a nice day ahead!
Username, Rank
Human Resources Department"""
    
    return letter

async def send_hr_letter_dm(user: discord.User, letter: str):
    """Send HR letter to user's DMs"""
    try:
        # Split letter into chunks if too long (Discord limit is 2000 chars)
        if len(letter) <= 2000:
            await user.send(f"```\n{letter}\n```")
        else:
            # Send in code blocks, splitting if necessary
            chunks = [letter[i:i+1900] for i in range(0, len(letter), 1900)]
            for chunk in chunks:
                await user.send(f"```\n{chunk}\n```")
    except discord.Forbidden:
        # User has DMs disabled
        pass
    except Exception as e:
        print(f"Error sending HR letter DM: {e}")

def parse_date(date_str: str) -> datetime:
    """Parse date string in MM/DD/YYYY or YYYY-MM-DD format"""
    try:
        # Try MM/DD/YYYY format first
        try:
            return datetime.strptime(date_str, "%m/%d/%Y")
        except ValueError:
            # Try YYYY-MM-DD format
            return datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        raise ValueError(f"Invalid date format: {date_str}. Use MM/DD/YYYY or YYYY-MM-DD")

@tree.command(name='suspend', description='Suspend a user in the Roblox group')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.describe(
    user='The Roblox username to suspend',
    time='Suspension duration (e.g., 5d, 1w, 14d) - minimum 3 days',
    reason='Reason for the suspension',
    proof='Proof (optional)'
)
@app_commands.checks.has_permissions(administrator=True)
async def suspend(interaction: discord.Interaction, user: str, time: str, reason: str, proof: str = None):
    """Suspend a user by ranking them to customer, then restore after duration"""
    try:
        await interaction.response.defer(ephemeral=True)
        
        # Parse time duration
        try:
            duration = parse_time(time)
            duration_str = format_timedelta(duration)
            # Check minimum 3 days
            if duration < timedelta(days=3):
                await interaction.followup.send("❌ Suspension duration must be at least 3 days.", ephemeral=True)
                return
        except ValueError as e:
            await interaction.followup.send(f"❌ {str(e)}", ephemeral=True)
            return
        
        # Get Roblox user ID from username
        try:
            roblox_user_id = await RobloxAPI.get_user_id(user)
            if not roblox_user_id:
                await interaction.followup.send(f"❌ Roblox user '{user}' not found.", ephemeral=True)
                return
        except Exception as e:
            await interaction.followup.send(f"❌ Error looking up Roblox user: {str(e)}", ephemeral=True)
            return
        
        # Get current rank
        try:
            current_rank_info = await RobloxAPI.get_user_group_rank(roblox_user_id, ROBLOX_GROUP_ID)
            if not current_rank_info:
                await interaction.followup.send(f"❌ Roblox user '{user}' is not in the Roblox group.", ephemeral=True)
                return
            current_rank = current_rank_info['rank']
        except Exception as e:
            await interaction.followup.send(f"❌ Error fetching user's rank: {str(e)}", ephemeral=True)
            return
        
        # Rank user to customer
        try:
            result = await OpenCloudAPI.rank_user(roblox_user_id, ROBLOX_GROUP_ID, CUSTOMER_RANK_ID)
            if not result:
                await interaction.followup.send(f"❌ Failed to suspend user. Check logs for details. Ensure your API key is a User API key with groups:read and groups:write scopes.", ephemeral=True)
                return
        except Exception as e:
            await interaction.followup.send(f"❌ Error suspending user: {str(e)}", ephemeral=True)
            return
        
        # Create Series log
        try:
            await SeriesAPI.create_log(roblox_user_id, "suspend", reason, proof, interaction.user.id)
        except Exception as e:
            print(f"Warning: Failed to create Series log: {e}")
        
        # Store suspension for restoration
        restore_time = discord.utils.utcnow() + duration
        db.add_scheduled_suspension(roblox_user_id, current_rank, restore_time, user)
        
        # Generate and send HR letter to command runner
        letter = generate_hr_letter("suspend", user, discord.utils.utcnow(), reason)
        await send_hr_letter_dm(interaction.user, letter)
        
        # Schedule restoration
        async def restore_suspension():
            await asyncio.sleep(duration.total_seconds())
            # Check if still in database
            suspensions = db.get_scheduled_suspensions()
            if roblox_user_id in suspensions:
                try:
                    original_rank = suspensions[roblox_user_id]['original_rank']
                    await OpenCloudAPI.rank_user(roblox_user_id, ROBLOX_GROUP_ID, original_rank)
                    db.remove_scheduled_suspension(roblox_user_id)
                    print(f"Restored user {roblox_user_id} to rank {original_rank}")
                except Exception as e:
                    print(f"Error restoring user {roblox_user_id}: {e}")
        
        bot.loop.create_task(restore_suspension())
        
        await interaction.followup.send(f"✅ Roblox user '{user}' has been suspended for {duration_str}. HR letter sent to your DMs.", ephemeral=True)
    except Exception as e:
        print(f"Error in suspend command: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)

@tree.command(name='demote', description='Demote a user in the Roblox group')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.describe(
    user='The Roblox username to demote',
    reason='Reason for the demotion',
    proof='Proof (optional)'
)
@app_commands.checks.has_permissions(administrator=True)
async def demote(interaction: discord.Interaction, user: str, reason: str, proof: str = None):
    """Demote a user down 1 rank in the Roblox group"""
    try:
        await interaction.response.defer(ephemeral=True)
        
        # Get Roblox user ID from username
        try:
            roblox_user_id = await RobloxAPI.get_user_id(user)
            if not roblox_user_id:
                await interaction.followup.send(f"❌ Roblox user '{user}' not found.", ephemeral=True)
                return
        except Exception as e:
            await interaction.followup.send(f"❌ Error looking up Roblox user: {str(e)}", ephemeral=True)
            return
        
        # Get current rank
        try:
            current_rank_info = await RobloxAPI.get_user_group_rank(roblox_user_id, ROBLOX_GROUP_ID)
            if not current_rank_info:
                await interaction.followup.send(f"❌ Roblox user '{user}' is not in the Roblox group.", ephemeral=True)
                return
            current_rank = current_rank_info['rank']
            if current_rank <= 1:
                await interaction.followup.send(f"❌ Roblox user '{user}' is already at the lowest rank.", ephemeral=True)
                return
        except Exception as e:
            await interaction.followup.send(f"❌ Error fetching user's rank: {str(e)}", ephemeral=True)
            return
        
        # Demote by 1 rank
        new_rank = current_rank - 1
        try:
            result = await OpenCloudAPI.rank_user(roblox_user_id, ROBLOX_GROUP_ID, new_rank)
            if not result:
                await interaction.followup.send(f"❌ Failed to demote user. Check logs for details. Ensure your API key is a User API key with groups:read and groups:write scopes.", ephemeral=True)
                return
        except Exception as e:
            await interaction.followup.send(f"❌ Error demoting user: {str(e)}", ephemeral=True)
            return
        
        # Create Series log
        try:
            await SeriesAPI.create_log(roblox_user_id, "demote", reason, proof, interaction.user.id)
        except Exception as e:
            print(f"Warning: Failed to create Series log: {e}")
        
        # Generate and send HR letter to command runner
        letter = generate_hr_letter("demote", user, discord.utils.utcnow(), reason)
        await send_hr_letter_dm(interaction.user, letter)
        
        await interaction.followup.send(f"✅ Roblox user '{user}' has been demoted from rank {current_rank} to rank {new_rank}. HR letter sent to your DMs.", ephemeral=True)
    except Exception as e:
        print(f"Error in demote command: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)

@tree.command(name='terminate', description='Terminate a user from the Roblox group')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.describe(
    user='The Roblox username to terminate',
    reason='Reason for the termination'
)
@app_commands.checks.has_permissions(administrator=True)
async def terminate(interaction: discord.Interaction, user: str, reason: str):
    """Terminate a user by ranking them to customer"""
    try:
        await interaction.response.defer(ephemeral=True)
        
        # Get Roblox user ID from username
        try:
            roblox_user_id = await RobloxAPI.get_user_id(user)
            if not roblox_user_id:
                await interaction.followup.send(f"❌ Roblox user '{user}' not found.", ephemeral=True)
                return
        except Exception as e:
            await interaction.followup.send(f"❌ Error looking up Roblox user: {str(e)}", ephemeral=True)
            return
        
        # Check if user is in group
        try:
            current_rank_info = await RobloxAPI.get_user_group_rank(roblox_user_id, ROBLOX_GROUP_ID)
            if not current_rank_info:
                await interaction.followup.send(f"❌ {user.mention} is not in the Roblox group.", ephemeral=True)
                return
        except Exception as e:
            await interaction.followup.send(f"❌ Error fetching user's rank: {str(e)}", ephemeral=True)
            return
        
        # Rank user to customer
        try:
            result = await OpenCloudAPI.rank_user(roblox_user_id, ROBLOX_GROUP_ID, CUSTOMER_RANK_ID)
            if not result:
                await interaction.followup.send(f"❌ Failed to terminate user. Check logs for details. Ensure your API key is a User API key with groups:read and groups:write scopes.", ephemeral=True)
                return
        except Exception as e:
            await interaction.followup.send(f"❌ Error terminating user: {str(e)}", ephemeral=True)
            return
        
        # Create Series log
        try:
            await SeriesAPI.create_log(roblox_user_id, "terminate", reason, None, interaction.user.id)
        except Exception as e:
            print(f"Warning: Failed to create Series log: {e}")
        
        # Generate and send HR letter to command runner
        letter = generate_hr_letter("terminate", user, discord.utils.utcnow(), reason)
        await send_hr_letter_dm(interaction.user, letter)
        
        await interaction.followup.send(f"✅ Roblox user '{user}' has been terminated. HR letter sent to your DMs.", ephemeral=True)
    except Exception as e:
        print(f"Error in terminate command: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)

@tree.command(name='loa', description='Grant a user Leave of Absence')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.describe(
    user='The Roblox username to grant LOA',
    start_date='Start date (MM/DD/YYYY or YYYY-MM-DD)',
    end_date='End date (MM/DD/YYYY or YYYY-MM-DD)',
    reason='Reason for the LOA'
)
@app_commands.checks.has_permissions(administrator=True)
async def loa(interaction: discord.Interaction, user: str, start_date: str, end_date: str, reason: str):
    """Grant a user Leave of Absence and manage the LOA role"""
    try:
        await interaction.response.defer(ephemeral=True)
        
        if not LOA_ROLE_ID:
            await interaction.followup.send("❌ LOA role ID not configured.", ephemeral=True)
            return
        
        # Get Roblox user ID from username
        try:
            roblox_user_id = await RobloxAPI.get_user_id(user)
            if not roblox_user_id:
                await interaction.followup.send(f"❌ Roblox user '{user}' not found.", ephemeral=True)
                return
        except Exception as e:
            await interaction.followup.send(f"❌ Error looking up Roblox user: {str(e)}", ephemeral=True)
            return
        
        # Parse dates
        try:
            start_dt = parse_date(start_date)
            end_dt = parse_date(end_date)
            if end_dt <= start_dt:
                await interaction.followup.send("❌ End date must be after start date.", ephemeral=True)
                return
        except ValueError as e:
            await interaction.followup.send(f"❌ {str(e)}", ephemeral=True)
            return
        
        # Try to find Discord user if they're verified
        discord_member = None
        verified_users_dict = db.get_all_verified_users()
        for discord_id, verified_roblox_id in verified_users_dict.items():
            if verified_roblox_id == roblox_user_id:
                discord_member = interaction.guild.get_member(discord_id)
                break
        
        # Add LOA Discord role if user is verified
        if discord_member:
            # Get LOA role
            loa_role = interaction.guild.get_role(LOA_ROLE_ID)
            if loa_role:
                try:
                    await discord_member.add_roles(loa_role, reason=f"Leave of Absence: {reason}")
                except Exception as e:
                    print(f"Warning: Could not add LOA role to Discord user: {e}")
        
        # Store LOA for automatic removal (using roblox_user_id as key)
        guild_id = interaction.guild.id
        db.add_scheduled_loa(roblox_user_id, start_dt, end_dt, LOA_ROLE_ID, guild_id, user, discord_member.id if discord_member else None, reason)
        
        # Generate and send HR letter to command runner
        letter = generate_hr_letter("loa", user, start_dt, reason)
        await send_hr_letter_dm(interaction.user, letter)
        
        # Schedule role removal and expiration notice
        async def handle_loa_expiration():
            now = discord.utils.utcnow()
            wait_seconds = (end_dt - now).total_seconds()
            if wait_seconds > 0:
                await asyncio.sleep(wait_seconds)
            
            # Check if still in database
            loas = db.get_scheduled_loa()
            if roblox_user_id in loas:
                try:
                    loa_data = loas[roblox_user_id]
                    # Remove LOA Discord role if user is verified
                    if loa_data.get('discord_user_id'):
                        guild = bot.get_guild(guild_id)
                        if guild:
                            member = guild.get_member(loa_data['discord_user_id'])
                            if member:
                                loa_role = guild.get_role(LOA_ROLE_ID)
                                if loa_role:
                                    await member.remove_roles(loa_role, reason="LOA expired")
                                
                                # Send expiration notice to Discord user if verified
                                expiration_letter = f"""LEAVE OF ABSENCE EXPIRATION NOTICE
Greetings, {member.mention}. Your Leave of Absence has expired as of {end_dt.strftime('%m/%d/%Y')}. 
You are expected to return to your duties. If you have any questions or concerns, please contact the Human Resources Department.
Human Resources Department"""
                                await send_hr_letter_dm(member, expiration_letter)
                    
                    db.remove_scheduled_loa(roblox_user_id)
                    print(f"LOA expired for Roblox user {roblox_user_id} ({user})")
                except Exception as e:
                    print(f"Error handling LOA expiration for user {roblox_user_id}: {e}")
        
        bot.loop.create_task(handle_loa_expiration())
        
        if discord_member:
            await interaction.followup.send(f"✅ Roblox user '{user}' ({discord_member.mention}) has been granted Leave of Absence from {start_date} to {end_date}. HR letter sent to your DMs.", ephemeral=True)
        else:
            await interaction.followup.send(f"✅ Roblox user '{user}' has been granted Leave of Absence from {start_date} to {end_date}. (Note: User is not verified on Discord, so LOA role was not assigned). HR letter sent to your DMs.", ephemeral=True)
    except Exception as e:
        print(f"Error in loa command: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)


# ============================================================================
# SUGGESTION COMMANDS
# ============================================================================

@tree.command(name='suggest', description='Create a suggestion')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.describe(suggestion='Your suggestion')
async def suggest(interaction: discord.Interaction, suggestion: str):
    """Create a suggestion"""
    try:
        await interaction.response.defer(ephemeral=True)
        
        if not SUGGESTIONS_CHANNEL_ID:
            await interaction.followup.send("❌ Suggestions channel is not configured!", ephemeral=True)
            return
        
        suggestions_channel = interaction.guild.get_channel(SUGGESTIONS_CHANNEL_ID)
        if not suggestions_channel:
            await interaction.followup.send("❌ Suggestions channel not found!", ephemeral=True)
            return
        
        # Create suggestion embed
        embed = discord.Embed(
            title="💡 New Suggestion",
            description=suggestion,
            color=discord.Color.blue(),
            timestamp=datetime.utcnow()
        )
        embed.set_author(name=interaction.user.display_name, icon_url=interaction.user.avatar.url if interaction.user.avatar else None)
        embed.set_footer(text=f"Suggested by {interaction.user} (ID: {interaction.user.id})")
        
        # Send suggestion
        message = await suggestions_channel.send(embed=embed)
        
        # Add reactions
        await message.add_reaction("✅")
        await message.add_reaction("❌")
        
        # Store suggestion
        db.add_suggestion(message.id, interaction.user.id, suggestion)
        
        await interaction.followup.send(f"✅ Your suggestion has been posted in {suggestions_channel.mention}!", ephemeral=True)
    except Exception as e:
        print(f"Error in suggest command: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)

@tree.command(name='suggestion-approve', description='Approve a suggestion')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.describe(message_id='The message ID of the suggestion to approve')
@app_commands.checks.has_permissions(administrator=True)
async def suggestion_approve(interaction: discord.Interaction, message_id: str):
    """Approve a suggestion (Devs & Owners only)"""
    try:
        await interaction.response.defer(ephemeral=True)
        
        try:
            msg_id = int(message_id)
        except ValueError:
            await interaction.followup.send("❌ Invalid message ID!", ephemeral=True)
            return
        
        suggestion_data = db.get_suggestion(msg_id)
        if not suggestion_data:
            await interaction.followup.send("❌ Suggestion not found! Make sure you're using the correct message ID.", ephemeral=True)
            return
        if suggestion_data['status'] != 'pending':
            await interaction.followup.send(f"❌ This suggestion has already been {suggestion_data['status']}!", ephemeral=True)
            return
        
        if not SUGGESTIONS_CHANNEL_ID:
            await interaction.followup.send("❌ Suggestions channel is not configured!", ephemeral=True)
            return
        
        suggestions_channel = interaction.guild.get_channel(SUGGESTIONS_CHANNEL_ID)
        if not suggestions_channel:
            await interaction.followup.send("❌ Suggestions channel not found!", ephemeral=True)
            return
        
        try:
            message = await suggestions_channel.fetch_message(msg_id)
        except discord.NotFound:
            await interaction.followup.send("❌ Message not found!", ephemeral=True)
            return
        
        # Update suggestion status
        db.update_suggestion_status(msg_id, 'approved', approver_id=interaction.user.id)
        
        # Update embed
        embed = message.embeds[0] if message.embeds else discord.Embed(title="💡 Suggestion", description=suggestion_data['suggestion'])
        embed.color = discord.Color.green()
        embed.add_field(name="✅ Status", value=f"Approved by {interaction.user.mention}", inline=False)
        
        await message.edit(embed=embed)
        await interaction.followup.send("✅ Suggestion approved!", ephemeral=True)
    except Exception as e:
        print(f"Error in suggestion-approve command: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)

@tree.command(name='suggestion-deny', description='Deny a suggestion')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.describe(message_id='The message ID of the suggestion to deny')
@app_commands.checks.has_permissions(administrator=True)
async def suggestion_deny(interaction: discord.Interaction, message_id: str):
    """Deny a suggestion (Devs & Owners only)"""
    try:
        await interaction.response.defer(ephemeral=True)
        
        try:
            msg_id = int(message_id)
        except ValueError:
            await interaction.followup.send("❌ Invalid message ID!", ephemeral=True)
            return
        
        suggestion_data = db.get_suggestion(msg_id)
        if not suggestion_data:
            await interaction.followup.send("❌ Suggestion not found! Make sure you're using the correct message ID.", ephemeral=True)
            return
        if suggestion_data['status'] != 'pending':
            await interaction.followup.send(f"❌ This suggestion has already been {suggestion_data['status']}!", ephemeral=True)
            return
        
        if not SUGGESTIONS_CHANNEL_ID:
            await interaction.followup.send("❌ Suggestions channel is not configured!", ephemeral=True)
            return
        
        suggestions_channel = interaction.guild.get_channel(SUGGESTIONS_CHANNEL_ID)
        if not suggestions_channel:
            await interaction.followup.send("❌ Suggestions channel not found!", ephemeral=True)
            return
        
        try:
            message = await suggestions_channel.fetch_message(msg_id)
        except discord.NotFound:
            await interaction.followup.send("❌ Message not found!", ephemeral=True)
            return
        
        # Update suggestion status
        db.update_suggestion_status(msg_id, 'denied', denier_id=interaction.user.id)
        
        # Update embed
        embed = message.embeds[0] if message.embeds else discord.Embed(title="💡 Suggestion", description=suggestion_data['suggestion'])
        embed.color = discord.Color.red()
        embed.add_field(name="❌ Status", value=f"Denied by {interaction.user.mention}", inline=False)
        
        await message.edit(embed=embed)
        await interaction.followup.send("✅ Suggestion denied!", ephemeral=True)
    except Exception as e:
        print(f"Error in suggestion-deny command: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)


# ============================================================================
# AFFILIATE & COMMUNICATIONS MANAGEMENT
# ============================================================================

def extract_roblox_group_id(group_link: str) -> int:
    """Extract Roblox group ID from a group link"""
    import re
    # Extract group ID from URLs like https://www.roblox.com/groups/123456/...
    match = re.search(r'/groups/(\d+)', group_link)
    if match:
        return int(match.group(1))
    # If it's just a number, try to parse it
    try:
        return int(group_link)
    except:
        return None


@tree.command(name='viewalliances', description='View all registered affiliates and their channel links')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.checks.has_permissions(administrator=True)
async def viewalliances(interaction: discord.Interaction):
    """View all registered affiliates and their channel links"""
    try:
        await interaction.response.defer(ephemeral=True)
        
        alliances = db.get_all_alliances()
        
        if not alliances:
            await interaction.followup.send("❌ No alliances registered yet.", ephemeral=True)
            return
        
        embed = discord.Embed(
            title="📋 Registered Affiliates",
            color=discord.Color.blue()
        )
        
        alliances_text = ""
        for alliance in alliances:
            group_name = alliance['group_name']
            notifications_channel_id = alliance.get('notifications_channel_id')
            chat_channel_id = alliance.get('chat_channel_id')
            
            channel_links = []
            if notifications_channel_id:
                channel_links.append(f"[Notifications](https://discord.com/channels/{AFFILIATES_SERVER_ID}/{notifications_channel_id})")
            if chat_channel_id:
                channel_links.append(f"[Chat](https://discord.com/channels/{AFFILIATES_SERVER_ID}/{chat_channel_id})")
            
            channel_text = " | ".join(channel_links) if channel_links else "No channels"
            alliances_text += f"**{group_name}**\n{channel_text}\n\n"
        
        embed.description = alliances_text if alliances_text else "No alliances registered."
        await interaction.followup.send(embed=embed, ephemeral=True)
    except Exception as e:
        print(f"Error in viewalliances command: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)


@tree.command(name='viewrepresentatives', description='View all assigned representatives for each Roblox group')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.checks.has_permissions(administrator=True)
async def viewrepresentatives(interaction: discord.Interaction):
    """View all assigned representatives for each Roblox group"""
    try:
        await interaction.response.defer(ephemeral=True)
        
        representatives = db.get_all_representatives()
        alliances = db.get_all_alliances()
        
        # Create a mapping of group_id/alliance_id to alliance info
        alliance_map = {a['id']: a for a in alliances}
        alliance_by_group_id = {a.get('roblox_group_id'): a for a in alliances if a.get('roblox_group_id')}
        
        # Group representatives by group/alliance
        reps_by_group = {}
        for rep in representatives:
            group_id = rep.get('roblox_group_id')
            alliance_id = rep.get('alliance_id')
            
            if alliance_id and alliance_id in alliance_map:
                group_name = alliance_map[alliance_id]['group_name']
            elif group_id and group_id in alliance_by_group_id:
                group_name = alliance_by_group_id[group_id]['group_name']
            elif group_id:
                group_name = f"Group {group_id}"
            elif alliance_id:
                group_name = f"Alliance ID {alliance_id}"
            else:
                group_name = "Unknown Group"
            
            if group_name not in reps_by_group:
                reps_by_group[group_name] = []
            
            discord_user_id = rep['discord_user_id']
            member = interaction.guild.get_member(discord_user_id)
            if member:
                reps_by_group[group_name].append(member.mention)
            else:
                reps_by_group[group_name].append(f"<@{discord_user_id}>")
        
        if not reps_by_group:
            await interaction.followup.send("❌ No representatives assigned yet.", ephemeral=True)
            return
        
        embed = discord.Embed(
            title="👥 Representatives by Group",
            color=discord.Color.blue()
        )
        
        for group_name, reps in reps_by_group.items():
            reps_text = ", ".join(reps) if reps else "None assigned"
            embed.add_field(name=group_name, value=reps_text, inline=False)
        
        await interaction.followup.send(embed=embed, ephemeral=True)
    except Exception as e:
        print(f"Error in viewrepresentatives command: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)


@tree.command(name='assignrep', description='Assign a representative to a group')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.describe(
    user='The Discord user to assign as representative',
    group='The Roblox group ID or group name'
)
@app_commands.checks.has_permissions(administrator=True)
async def assignrep(interaction: discord.Interaction, user: discord.Member, group: str):
    """Assign a representative to a group"""
    try:
        await interaction.response.defer(ephemeral=True)
        
        # Try to find alliance by group name or group ID
        alliance = None
        roblox_group_id = None
        
        # Check if group is a number (group ID)
        try:
            roblox_group_id = int(group)
            alliance = db.get_alliance(roblox_group_id=roblox_group_id)
        except ValueError:
            # Try to find by group name
            alliance = db.get_alliance(group_name=group)
            if alliance:
                roblox_group_id = alliance.get('roblox_group_id')
        
        if not alliance:
            await interaction.followup.send(f"❌ Group '{group}' not found. Please create the alliance first using `/createalliance`.", ephemeral=True)
            return
        
        # Add representative
        alliance_id = alliance['id']
        db.add_representative(user.id, roblox_group_id=roblox_group_id, alliance_id=alliance_id)
        
        # Send links to the new representative
        rep_server_link = alliance.get('rep_server_link')
        group_link = alliance.get('group_link')
        
        dm_embed = discord.Embed(
            title="🎯 Representative Assignment",
            description=f"You have been assigned as a representative for **{alliance['group_name']}**",
            color=discord.Color.green()
        )
        
        if rep_server_link:
            dm_embed.add_field(name="Representative Server", value=rep_server_link, inline=False)
        if group_link:
            dm_embed.add_field(name="Group Link", value=group_link, inline=False)
        
        try:
            await user.send(embed=dm_embed)
        except discord.Forbidden:
            pass  # User has DMs disabled
        
        # Notify existing representatives about the change
        existing_reps = db.get_representatives(alliance_id=alliance_id)
        notifications_channel_id = alliance.get('notifications_channel_id')
        
        if notifications_channel_id and AFFILIATES_SERVER_ID:
            affiliates_guild = bot.get_guild(AFFILIATES_SERVER_ID)
            if affiliates_guild:
                notifications_channel = affiliates_guild.get_channel(notifications_channel_id)
                if notifications_channel:
                    notify_embed = discord.Embed(
                        title="👥 Representative Change",
                        description=f"{user.mention} has been assigned as a representative for **{alliance['group_name']}**",
                        color=discord.Color.blue()
                    )
                    await notifications_channel.send(embed=notify_embed)
        
        await interaction.followup.send(f"✅ {user.mention} has been assigned as a representative for **{alliance['group_name']}**.", ephemeral=True)
    except Exception as e:
        print(f"Error in assignrep command: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)


@tree.command(name='changerep', description='Change the representative for a group')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.describe(
    user='The Discord user to set as representative',
    group='The Roblox group ID or group name'
)
@app_commands.checks.has_permissions(administrator=True)
async def changerep(interaction: discord.Interaction, user: discord.Member, group: str):
    """Change the representative for a group (removes old reps, adds new one)"""
    try:
        await interaction.response.defer(ephemeral=True)
        
        # Try to find alliance by group name or group ID
        alliance = None
        roblox_group_id = None
        
        # Check if group is a number (group ID)
        try:
            roblox_group_id = int(group)
            alliance = db.get_alliance(roblox_group_id=roblox_group_id)
        except ValueError:
            # Try to find by group name
            alliance = db.get_alliance(group_name=group)
            if alliance:
                roblox_group_id = alliance.get('roblox_group_id')
        
        if not alliance:
            await interaction.followup.send(f"❌ Group '{group}' not found.", ephemeral=True)
            return
        
        # Remove all existing representatives for this alliance
        existing_reps = db.get_representatives(alliance_id=alliance['id'])
        for rep in existing_reps:
            db.remove_representative(rep['discord_user_id'], alliance_id=alliance['id'])
        
        # Add new representative
        alliance_id = alliance['id']
        db.add_representative(user.id, roblox_group_id=roblox_group_id, alliance_id=alliance_id)
        
        # Send links to the new representative
        rep_server_link = alliance.get('rep_server_link')
        group_link = alliance.get('group_link')
        
        dm_embed = discord.Embed(
            title="🎯 Representative Assignment",
            description=f"You have been assigned as a representative for **{alliance['group_name']}**",
            color=discord.Color.green()
        )
        
        if rep_server_link:
            dm_embed.add_field(name="Representative Server", value=rep_server_link, inline=False)
        if group_link:
            dm_embed.add_field(name="Group Link", value=group_link, inline=False)
        
        try:
            await user.send(embed=dm_embed)
        except discord.Forbidden:
            pass  # User has DMs disabled
        
        # Notify existing representatives about the change
        notifications_channel_id = alliance.get('notifications_channel_id')
        if notifications_channel_id and AFFILIATES_SERVER_ID:
            affiliates_guild = bot.get_guild(AFFILIATES_SERVER_ID)
            if affiliates_guild:
                notifications_channel = affiliates_guild.get_channel(notifications_channel_id)
                if notifications_channel:
                    notify_embed = discord.Embed(
                        title="👥 Representative Change",
                        description=f"{user.mention} has been assigned as the new representative for **{alliance['group_name']}**",
                        color=discord.Color.blue()
                    )
                    await notifications_channel.send(embed=notify_embed)
        
        await interaction.followup.send(f"✅ Representative for **{alliance['group_name']}** has been changed to {user.mention}.", ephemeral=True)
    except Exception as e:
        print(f"Error in changerep command: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)


# Modal for creating an alliance (step-by-step prompt via modal)
class CreateAllianceModal(discord.ui.Modal, title='Create Alliance'):
    """Modal for creating a new alliance"""
    group_name = discord.ui.TextInput(
        label='Group Name',
        placeholder='Enter the group name',
        required=True,
        max_length=100
    )
    group_link = discord.ui.TextInput(
        label='Group Link',
        placeholder='https://www.roblox.com/groups/123456/...',
        required=False,
        max_length=200
    )
    rep_server_link = discord.ui.TextInput(
        label='Representative Server Link',
        placeholder='Discord invite link to representative server',
        required=False,
        max_length=200
    )
    
    async def on_submit(self, interaction: discord.Interaction):
        """Handle modal submission"""
        try:
            await interaction.response.defer(ephemeral=True)
            
            group_name = self.group_name.value
            group_link = self.group_link.value or None
            rep_server_link = self.rep_server_link.value or None
            
            # Extract Roblox group ID from link if provided
            roblox_group_id = None
            if group_link:
                roblox_group_id = extract_roblox_group_id(group_link)
            
            # Check if alliance already exists
            existing = db.get_alliance(group_name=group_name)
            if existing:
                await interaction.followup.send(f"❌ An alliance with the name '{group_name}' already exists!", ephemeral=True)
                return
            
            # Create category and channels in affiliates server
            if not AFFILIATES_SERVER_ID:
                await interaction.followup.send("❌ Affiliates server ID is not configured!", ephemeral=True)
                return
            
            affiliates_guild = bot.get_guild(AFFILIATES_SERVER_ID)
            if not affiliates_guild:
                await interaction.followup.send("❌ Affiliates server not found!", ephemeral=True)
                return
            
            # Check bot permissions
            if not affiliates_guild.me.guild_permissions.manage_channels:
                await interaction.followup.send("❌ Bot doesn't have permission to manage channels in the affiliates server!", ephemeral=True)
                return
            
            # Create category
            category = await affiliates_guild.create_category(group_name)
            
            # Create channels
            notifications_channel = await category.create_text_channel('notifications')
            chat_channel = await category.create_text_channel('chat')
            
            # Create role for the alliance
            role = await affiliates_guild.create_role(name=group_name, mentionable=True)
            
            # Set permissions for the role to view and send messages in the category
            await category.set_permissions(role, view_channel=True, send_messages=True, read_message_history=True)
            
            # Add alliance to database
            alliance_id = db.add_alliance(
                group_name=group_name,
                group_link=group_link,
                rep_server_link=rep_server_link,
                roblox_group_id=roblox_group_id,
                category_id=category.id,
                notifications_channel_id=notifications_channel.id,
                chat_channel_id=chat_channel.id,
                role_id=role.id
            )
            
            # Send welcome message in notifications channel
            welcome_embed = discord.Embed(
                title="Welcome to your affiliate category with WashVerse!",
                description="We're glad to have you as an affiliate with WashVerse! As a representative we expect that you constantly check this server to complete our check-ins, let us know about your group's happenings, and any events you would like to collaborate on. Our representatives are also expected to do the same within your affiliate communications tool as well.",
                color=0x99CFFB  # Color: 99CFFB
            )
            await notifications_channel.send(embed=welcome_embed)
            
            await interaction.followup.send(
                f"✅ Alliance '{group_name}' created successfully!\n"
                f"Category: {category.mention}\n"
                f"Channels: {notifications_channel.mention}, {chat_channel.mention}\n"
                f"Role: {role.mention}\n\n"
                f"Now use `/assignrep` to assign representatives.",
                ephemeral=True
            )
        except Exception as e:
            print(f"Error creating alliance: {e}")
            import traceback
            traceback.print_exc()
            await interaction.followup.send("❌ An error occurred while creating the alliance. Please try again later.", ephemeral=True)


@tree.command(name='createalliance', description='Create a new affiliate alliance (interactive setup)')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.checks.has_permissions(administrator=True)
async def createalliance(interaction: discord.Interaction):
    """Create a new affiliate alliance"""
    try:
        await interaction.response.send_modal(CreateAllianceModal())
    except Exception as e:
        print(f"Error in createalliance command: {e}")
        import traceback
        traceback.print_exc()
        # If we can't send the modal, try to send an error message
        if not interaction.response.is_done():
            try:
                await interaction.response.send_message("❌ An error occurred. Please try again later.", ephemeral=True)
            except:
                try:
                    await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)
                except:
                    pass


@tree.command(name='checkin', description='Send a weekly alliance check-in to all alliance representative channels')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.checks.has_permissions(administrator=True)
async def checkin(interaction: discord.Interaction):
    """Send a weekly alliance check-in to all alliance representative channels"""
    try:
        await interaction.response.defer(ephemeral=True)
        
        if not AFFILIATES_SERVER_ID:
            await interaction.followup.send("❌ Affiliates server ID is not configured!", ephemeral=True)
            return
        
        affiliates_guild = bot.get_guild(AFFILIATES_SERVER_ID)
        if not affiliates_guild:
            await interaction.followup.send("❌ Affiliates server not found!", ephemeral=True)
            return
        
        alliances = db.get_all_alliances()
        
        if not alliances:
            await interaction.followup.send("❌ No alliances registered yet.", ephemeral=True)
            return
        
        checkin_embed = discord.Embed(
            title="📋 Weekly Alliance Check-In",
            description="This is your weekly check-in! Please let us know about any updates, events, or collaborations.",
            color=discord.Color.blue()
        )
        
        success_count = 0
        failed_count = 0
        
        for alliance in alliances:
            notifications_channel_id = alliance.get('notifications_channel_id')
            if notifications_channel_id:
                try:
                    channel = affiliates_guild.get_channel(notifications_channel_id)
                    if channel:
                        await channel.send(embed=checkin_embed)
                        success_count += 1
                except Exception as e:
                    print(f"Error sending check-in to {alliance['group_name']}: {e}")
                    failed_count += 1
        
        await interaction.followup.send(
            f"✅ Weekly check-in sent!\n"
            f"Successfully sent to {success_count} channel(s)\n"
            f"Failed to send to {failed_count} channel(s)",
            ephemeral=True
        )
    except Exception as e:
        print(f"Error in checkin command: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)


class TrelloAPI:
    """Simple Trello API client for OTD queue"""
    
    BASE_URL = "https://api.trello.com/1"
    
    @staticmethod
    async def get_cards_from_list(list_id: str) -> List[dict]:
        """Get cards from a Trello list"""
        if not TRELLO_API_KEY or not TRELLO_TOKEN:
            return []
        
        async with aiohttp.ClientSession() as session:
            try:
                url = f"{TrelloAPI.BASE_URL}/lists/{list_id}/cards"
                params = {
                    'key': TRELLO_API_KEY,
                    'token': TRELLO_TOKEN
                }
                async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                    if resp.status == 200:
                        return await resp.json()
            except Exception as e:
                print(f"Trello API error: {e}")
        
        return []
    
    @staticmethod
    async def get_board_lists(board_id: str) -> List[dict]:
        """Get all lists from a Trello board"""
        api_key = TRELLO_API_KEY.strip() if TRELLO_API_KEY else ''
        token = TRELLO_TOKEN.strip() if TRELLO_TOKEN else ''
        if not api_key or not token:
            return []
        
        async with aiohttp.ClientSession() as session:
            try:
                url = f"{TrelloAPI.BASE_URL}/boards/{board_id}/lists"
                params = {
                    'key': api_key,
                    'token': token
                }
                async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                    if resp.status == 200:
                        return await resp.json()
            except Exception as e:
                print(f"Trello API error: {e}")
        
        return []


@tree.command(name='otd', description='Send an "Of the Day" post from Trello queue')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.checks.has_permissions(administrator=True)
async def otd(interaction: discord.Interaction):
    """Send an "Of the Day" post from Trello queue"""
    try:
        await interaction.response.defer(ephemeral=True)
        
        # Debug: Check if values are set (strip whitespace in case of issues)
        api_key = TRELLO_API_KEY.strip() if TRELLO_API_KEY else ''
        token = TRELLO_TOKEN.strip() if TRELLO_TOKEN else ''
        board_id = TRELLO_BOARD_ID.strip() if TRELLO_BOARD_ID else ''
        
        if not board_id or not api_key or not token:
            await interaction.followup.send(f"❌ Trello API is not configured! (API Key: {'SET' if api_key else 'MISSING'}, Token: {'SET' if token else 'MISSING'}, Board ID: {'SET' if board_id else 'MISSING'})", ephemeral=True)
            return
        
        # Get lists from board (typically looking for a "Queue" or "OTD Queue" list)
        lists = await TrelloAPI.get_board_lists(board_id)
        
        if not lists:
            await interaction.followup.send("❌ Could not fetch Trello lists. Check your API credentials.", ephemeral=True)
            return
        
        # Find the queue list (usually named "Queue", "OTD Queue", etc.)
        queue_list = None
        for lst in lists:
            if 'queue' in lst.get('name', '').lower() or 'otd' in lst.get('name', '').lower():
                queue_list = lst
                break
        
        # If no queue list found, use the first list
        if not queue_list and lists:
            queue_list = lists[0]
        
        if not queue_list:
            await interaction.followup.send("❌ No lists found in Trello board.", ephemeral=True)
            return
        
        # Get cards from the queue list
        cards = await TrelloAPI.get_cards_from_list(queue_list['id'])
        
        if not cards or len(cards) == 0:
            # No cards in queue - notify Communications Leads
            if COMMUNICATIONS_LEADS_CHANNEL_ID:
                comm_channel = interaction.guild.get_channel(COMMUNICATIONS_LEADS_CHANNEL_ID)
                if comm_channel:
                    await comm_channel.send("⚠️ **OTD Queue Alert**: There are no items in the OTD queue. Please add items to the queue.")
                    await interaction.followup.send("❌ No items in Trello queue. Communications Leads have been notified.", ephemeral=True)
                else:
                    await interaction.followup.send("❌ No items in Trello queue, and Communications Leads channel not found.", ephemeral=True)
            else:
                await interaction.followup.send("❌ No items in Trello queue. Communications Leads channel is not configured.", ephemeral=True)
            return
        
        # Get the first card (oldest in queue)
        card = cards[0]
        card_name = card.get('name', 'Untitled')
        card_desc = card.get('desc', '')
        card_url = card.get('url', '')
        
        # Create embed for OTD post
        otd_embed = discord.Embed(
            title=f"🌟 {card_name}",
            description=card_desc if card_desc else "Check out today's featured content!",
            color=discord.Color.gold(),
            url=card_url
        )
        otd_embed.set_footer(text="From Trello OTD Queue")
        
        # Determine which channel to send to
        target_channel = None
        if OTD_CHANNEL_ID:
            target_channel = interaction.guild.get_channel(OTD_CHANNEL_ID)
        
        # Fall back to command channel if OTD_CHANNEL_ID not set or channel not found
        if not target_channel:
            target_channel = interaction.channel
        
        # Build message content (with role ping if configured)
        content = ""
        if OTD_PING_ROLE_ID:
            role = interaction.guild.get_role(OTD_PING_ROLE_ID)
            if role:
                content = role.mention
        
        # Send OTD post
        await target_channel.send(content=content, embed=otd_embed)
        await interaction.followup.send(f"✅ OTD post sent to {target_channel.mention}! ({card_name})", ephemeral=True)
    except Exception as e:
        print(f"Error in otd command: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)


# ============================================================================
# TRAINING & SESSION MANAGEMENT
# ============================================================================

@tree.command(name='training', description='Announce a training session')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.describe(
    announce_type='Type of announcement (announce or management announce)',
    start_time='Start time (e.g., "2:00 PM", "14:00", "in 30 minutes")',
    host='The host of the training',
    co_host='The co-host of the training (optional)'
)
@app_commands.checks.has_permissions(administrator=True)
async def training(interaction: discord.Interaction, announce_type: str, start_time: str, host: discord.Member, co_host: discord.Member = None):
    """Announce a training session"""
    try:
        await interaction.response.defer(ephemeral=True)
        
        announce_type_lower = announce_type.lower()
        
        if announce_type_lower not in ['announce', 'management announce']:
            await interaction.followup.send("❌ Invalid announce type! Use 'announce' or 'management announce'.", ephemeral=True)
            return
        
        # Determine which channel to use
        if announce_type_lower == 'announce':
            if not PUBLIC_SESSIONS_CHANNEL_ID:
                await interaction.followup.send("❌ Public sessions channel is not configured!", ephemeral=True)
                return
            target_channel = interaction.guild.get_channel(PUBLIC_SESSIONS_CHANNEL_ID)
            if not target_channel:
                await interaction.followup.send("❌ Public sessions channel not found!", ephemeral=True)
                return
        else:  # management announce
            if not MANAGEMENT_CHAT_CHANNEL_ID:
                await interaction.followup.send("❌ Management chat channel is not configured!", ephemeral=True)
                return
            target_channel = interaction.guild.get_channel(MANAGEMENT_CHAT_CHANNEL_ID)
            if not target_channel:
                await interaction.followup.send("❌ Management chat channel not found!", ephemeral=True)
                return
        
        # Create embed
        embed = discord.Embed(
            title="Training is starting soon!",
            description=f"Join the {TRAINING_CENTER_LOCATION} for our session starting soon! Get a chance to rank up after participating in a training session, expanding your skills in the washing universe.",
            color=discord.Color.blue()
        )
        
        embed.add_field(name="⏰ Start Time", value=start_time, inline=True)
        embed.add_field(name="👤 Host", value=host.mention, inline=True)
        if co_host:
            embed.add_field(name="👥 Co-Host", value=co_host.mention, inline=True)
        
        # Build message content (with role ping if configured)
        content = ""
        if SESSIONS_PING_ROLE_ID:
            role = interaction.guild.get_role(SESSIONS_PING_ROLE_ID)
            if role:
                content = role.mention
        
        await target_channel.send(content=content, embed=embed)
        await interaction.followup.send(f"✅ Training announcement sent to {target_channel.mention}!", ephemeral=True)
    except Exception as e:
        print(f"Error in training command: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)


@tree.command(name='shift', description='Announce a shift')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.describe(
    start_time='Start time (e.g., "2:00 PM", "14:00", "in 30 minutes")',
    host='The host of the shift',
    co_host='The co-host of the shift (optional)'
)
@app_commands.checks.has_permissions(administrator=True)
async def shift(interaction: discord.Interaction, start_time: str, host: discord.Member, co_host: discord.Member = None):
    """Announce a shift"""
    try:
        await interaction.response.defer(ephemeral=True)
        
        if not PUBLIC_SESSIONS_CHANNEL_ID:
            await interaction.followup.send("❌ Public sessions channel is not configured!", ephemeral=True)
            return
        
        target_channel = interaction.guild.get_channel(PUBLIC_SESSIONS_CHANNEL_ID)
        if not target_channel:
            await interaction.followup.send("❌ Public sessions channel not found!", ephemeral=True)
            return
        
        # Create embed
        embed = discord.Embed(
            title="Shift is starting soon!",
            description=f"Join the {CAR_WASH_LOCATION} for our session starting soon! Come down and get your car washed, or be on the other end and assist in washing our premium-level guests!",
            color=discord.Color.green()
        )
        
        embed.add_field(name="⏰ Start Time", value=start_time, inline=True)
        embed.add_field(name="👤 Host", value=host.mention, inline=True)
        if co_host:
            embed.add_field(name="👥 Co-Host", value=co_host.mention, inline=True)
        
        # Build message content (with role ping if configured)
        content = ""
        if SESSIONS_PING_ROLE_ID:
            role = interaction.guild.get_role(SESSIONS_PING_ROLE_ID)
            if role:
                content = role.mention
        
        await target_channel.send(content=content, embed=embed)
        await interaction.followup.send(f"✅ Shift announcement sent to {target_channel.mention}!", ephemeral=True)
    except Exception as e:
        print(f"Error in shift command: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)


@tree.command(name='log', description='Request a log for a session')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.describe(
    role='The role you want to log for',
    host='The host of the session'
)
async def log(interaction: discord.Interaction, role: str, host: discord.Member):
    """Create a log request for a session"""
    try:
        await interaction.response.defer(ephemeral=True)
        
        # Add log to database
        db.add_session_log(host.id, interaction.user.id, role)
        
        await interaction.followup.send(f"✅ Log request submitted! You requested a log for **{role}** from {host.mention}'s session.", ephemeral=True)
    except Exception as e:
        print(f"Error in log command: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)


@tree.command(name='viewlog', description='View all log requests for a host')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.describe(host='The host to view logs for')
@app_commands.checks.has_permissions(administrator=True)
async def viewlog(interaction: discord.Interaction, host: discord.Member):
    """View all log requests for a host"""
    try:
        await interaction.response.defer(ephemeral=True)
        
        logs = db.get_session_logs_by_host(host.id)
        
        if not logs:
            await interaction.followup.send(f"❌ No log requests found for {host.mention}.", ephemeral=True)
            return
        
        embed = discord.Embed(
            title=f"Log Requests for {host.display_name}",
            color=discord.Color.blue()
        )
        
        # Group logs by requester
        logs_by_requester = {}
        for log_entry in logs:
            requester_id = log_entry['requester_discord_id']
            if requester_id not in logs_by_requester:
                logs_by_requester[requester_id] = []
            logs_by_requester[requester_id].append(log_entry['role'])
        
        # Build embed fields
        for requester_id, roles in logs_by_requester.items():
            requester = interaction.guild.get_member(requester_id)
            requester_name = requester.mention if requester else f"<@{requester_id}>"
            roles_text = ", ".join(roles)
            embed.add_field(name=requester_name, value=roles_text, inline=False)
        
        await interaction.followup.send(embed=embed, ephemeral=True)
    except Exception as e:
        print(f"Error in viewlog command: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)


@tree.command(name='lock', description='Announce a session lock')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.checks.has_permissions(administrator=True)
async def lock(interaction: discord.Interaction):
    """Announce a session lock"""
    try:
        await interaction.response.defer(ephemeral=True)
        
        if not PUBLIC_SESSIONS_CHANNEL_ID:
            await interaction.followup.send("❌ Public sessions channel is not configured!", ephemeral=True)
            return
        
        target_channel = interaction.guild.get_channel(PUBLIC_SESSIONS_CHANNEL_ID)
        if not target_channel:
            await interaction.followup.send("❌ Public sessions channel not found!", ephemeral=True)
            return
        
        embed = discord.Embed(
            title="🔒 Session Lock",
            description="This session is now locked.",
            color=discord.Color.orange()
        )
        
        await target_channel.send(embed=embed)
        await interaction.followup.send(f"✅ Session lock announcement sent to {target_channel.mention}!", ephemeral=True)
    except Exception as e:
        print(f"Error in lock command: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)


@tree.command(name='conclude', description='Announce a session conclusion')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.checks.has_permissions(administrator=True)
async def conclude(interaction: discord.Interaction):
    """Announce a session conclusion"""
    try:
        await interaction.response.defer(ephemeral=True)
        
        if not PUBLIC_SESSIONS_CHANNEL_ID:
            await interaction.followup.send("❌ Public sessions channel is not configured!", ephemeral=True)
            return
        
        target_channel = interaction.guild.get_channel(PUBLIC_SESSIONS_CHANNEL_ID)
        if not target_channel:
            await interaction.followup.send("❌ Public sessions channel not found!", ephemeral=True)
            return
        
        embed = discord.Embed(
            title="✅ Session Concluded",
            description="This session has concluded. Thank you for participating!",
            color=discord.Color.green()
        )
        
        await target_channel.send(embed=embed)
        await interaction.followup.send(f"✅ Session conclusion announcement sent to {target_channel.mention}!", ephemeral=True)
    except Exception as e:
        print(f"Error in conclude command: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)


# ============================================================================
# SUPPORT & TICKET SYSTEM
# ============================================================================

# Support Panel View with Dropdown
class SupportPanelView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
    
    async def on_error(self, interaction: discord.Interaction, error: Exception, item):
        """Handle errors in the view"""
        print(f"Error in SupportPanelView: {error}")
        import traceback
        traceback.print_exc()
        try:
            await interaction.response.send_message("❌ An error occurred. Please try again later.", ephemeral=True)
        except:
            pass
    
    @discord.ui.select(
        placeholder="Select an option to contact the staff team",
        options=[
            discord.SelectOption(
                label="General Support",
                description="If you need general support, please select this option.",
                emoji="💬",
                value="general"
            ),
            discord.SelectOption(
                label="Communications",
                description="Speak to someone from Communications.",
                emoji="📢",
                value="communications"
            ),
            discord.SelectOption(
                label="Human Resources",
                description="Speak to someone from Human Resources.",
                emoji="💼",
                value="human_resources"
            ),
            discord.SelectOption(
                label="Operations",
                description="Speak to someone from Operations.",
                emoji="⚙️",
                value="operations"
            ),
            discord.SelectOption(
                label="Bug Reports",
                description="If you need to report a bug, please select this option.",
                emoji="🐛",
                value="bug_reports"
            )
        ]
    )
    async def support_select(self, interaction: discord.Interaction, select: discord.ui.Select):
        """Handle support panel selection"""
        department = select.values[0]
        await interaction.response.send_modal(TicketCreationModal(department))

# Ticket Creation Modal
class TicketCreationModal(discord.ui.Modal, title='Create Support Ticket'):
    def __init__(self, department: str):
        super().__init__()
        self.department = department
    
    inquiry = discord.ui.TextInput(
        label='Why are you contacting us?',
        placeholder='Please provide details about your inquiry...',
        required=True,
        max_length=1000,
        style=discord.TextStyle.paragraph
    )
    
    async def on_submit(self, interaction: discord.Interaction):
        """Handle ticket creation"""
        try:
            await interaction.response.defer(ephemeral=True)
            
            # Get user's Roblox info if verified
            roblox_user_id = db.get_verified_user(interaction.user.id)
            roblox_username = None
            roblox_rank = None
            
            if roblox_user_id:
                try:
                    rank_info = await RobloxAPI.get_user_group_rank(roblox_user_id, ROBLOX_GROUP_ID)
                    if rank_info:
                        roblox_rank = rank_info.get('name', 'Unknown')
                    profile = await RobloxAPI.get_user_profile(roblox_user_id)
                    if profile:
                        roblox_username = profile.get('name', 'Unknown')
                except:
                    pass
            
            # Get department info
            dept_name = DEPARTMENT_NAMES.get(self.department, 'Support')
            dept_role_id = DEPARTMENT_ROLES.get(self.department, 0)
            
            # Determine category for ticket channel
            category = None
            if TICKETS_CATEGORY_ID:
                category = interaction.guild.get_channel(TICKETS_CATEGORY_ID)
            
            # Get user's display name for channel name
            username = interaction.user.display_name or interaction.user.name
            username_clean = re.sub(r'[^a-zA-Z0-9_-]', '', username.replace(' ', ''))[:20]
            dept_prefix = DEPARTMENT_PREFIXES.get(self.department, 'ticket')
            
            # Create ticket channel/thread
            channel_name = f"{dept_prefix}-{username_clean.lower()}"
            
            # Create channel with proper permissions
            overwrites = {
                interaction.guild.default_role: discord.PermissionOverwrite(view_channel=False),
                interaction.user: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
                interaction.guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_messages=True, read_message_history=True)
            }
            
            # Add department role if configured
            if dept_role_id:
                dept_role = interaction.guild.get_role(dept_role_id)
                if dept_role:
                    overwrites[dept_role] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)
            
            # Create the channel
            ticket_channel = await interaction.guild.create_text_channel(
                name=channel_name,
                category=category,
                overwrites=overwrites,
                reason=f"Support ticket created by {interaction.user}"
            )
            
            # Add ticket to database first to get ticket ID
            ticket_id = db.add_ticket(
                thread_id=ticket_channel.id,
                user_id=interaction.user.id,
                department=self.department,
                inquiry_type=dept_name,
                message=self.inquiry.value,
                roblox_user_id=roblox_user_id,
                roblox_username=roblox_username,
                roblox_rank=roblox_rank
            )
            
            # Create timestamp for embed
            timestamp = int(datetime.now().timestamp())
            
            # Send initial embeds
            thread_created_embed = discord.Embed(
                title="📩 Support Thread Created",
                description="This support thread has been created. Please wait for our support team, and provide details about your inquiry if needed below.",
                color=discord.Color.green()
            )
            
            thread_info_embed = discord.Embed(
                title="📄 Support Thread Info",
                color=discord.Color.blue()
            )
            thread_info_embed.add_field(name="🎟 Support Thread", value=f"`#{ticket_id}`", inline=False)
            if roblox_username:
                thread_info_embed.add_field(name="👤 Roblox User", value=roblox_username, inline=True)
            if roblox_rank:
                thread_info_embed.add_field(name="⭐ Roblox Rank", value=roblox_rank, inline=True)
            thread_info_embed.add_field(name="📋 Inquiry", value=f"👤 {dept_name}", inline=False)
            thread_info_embed.add_field(name="🕒 Created", value=f"<t:{timestamp}:F>", inline=False)
            thread_info_embed.add_field(name="💬 Message", value=self.inquiry.value[:1024], inline=False)
            
            # Create buttons view
            buttons_view = TicketButtonsView(ticket_id, ticket_channel.id)
            
            await ticket_channel.send(embed=thread_created_embed)
            await ticket_channel.send(embed=thread_info_embed, view=buttons_view)
            
            # Send support log
            log_embed = discord.Embed(
                title="📩 Ticket Created",
                color=discord.Color.green(),
                timestamp=discord.utils.utcnow()
            )
            log_embed.add_field(name="🎟 Ticket ID", value=f"#{ticket_id}", inline=True)
            log_embed.add_field(name="👤 User", value=f"{interaction.user.mention} ({interaction.user.id})", inline=True)
            if roblox_username:
                log_embed.add_field(name="🎮 Roblox User", value=roblox_username, inline=True)
            log_embed.add_field(name="📋 Department", value=dept_name, inline=True)
            log_embed.add_field(name="💬 Inquiry", value=self.inquiry.value[:500] + "..." if len(self.inquiry.value) > 500 else self.inquiry.value, inline=False)
            log_embed.add_field(name="🔗 Channel", value=ticket_channel.mention, inline=True)
            await send_support_log(interaction.guild, log_embed)
            
            await interaction.followup.send(f"✅ Your support ticket has been created! Check {ticket_channel.mention}", ephemeral=True)
        except Exception as e:
            print(f"Error creating ticket: {e}")
            import traceback
            traceback.print_exc()
            await interaction.followup.send("❌ An error occurred while creating your ticket. Please try again later.", ephemeral=True)

# Ticket Buttons View
class TicketButtonsView(discord.ui.View):
    def __init__(self, ticket_id: int, thread_id: int):
        super().__init__(timeout=None)
        self.ticket_id = ticket_id
        self.thread_id = thread_id
    
    @discord.ui.button(label='Claim', style=discord.ButtonStyle.primary, emoji='✅')
    async def claim_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Claim a ticket"""
        try:
            await interaction.response.defer()
            
            ticket = db.get_ticket(thread_id=self.thread_id)
            if not ticket:
                await interaction.followup.send("❌ Ticket not found!", ephemeral=True)
                return
            
            if ticket['status'] != 'open':
                await interaction.followup.send("❌ This ticket is already closed!", ephemeral=True)
                return
            
            if ticket['claimed_by']:
                claimed_user = interaction.guild.get_member(ticket['claimed_by'])
                if claimed_user:
                    await interaction.followup.send(f"❌ This ticket is already claimed by {claimed_user.mention}!", ephemeral=True)
                    return
            
            # Check if user has the department role
            dept_role_id = DEPARTMENT_ROLES.get(ticket['department'], 0)
            if dept_role_id:
                member_roles = [r.id for r in interaction.user.roles]
                if dept_role_id not in member_roles:
                    await interaction.followup.send(f"❌ You don't have permission to claim this ticket! This ticket is for {DEPARTMENT_NAMES.get(ticket['department'], 'Support')}.", ephemeral=True)
                    return
            
            # Claim the ticket
            db.update_ticket(self.thread_id, claimed_by=interaction.user.id)
            
            # Update channel permissions to only allow claimed user and ticket creator
            channel = interaction.guild.get_channel(self.thread_id)
            if channel:
                # Remove send_messages from department role
                if dept_role_id:
                    dept_role = interaction.guild.get_role(dept_role_id)
                    if dept_role:
                        await channel.set_permissions(dept_role, view_channel=True, send_messages=False, read_message_history=True)
                
                # Allow claimed user to send messages
                await channel.set_permissions(interaction.user, view_channel=True, send_messages=True, read_message_history=True)
            
            # Send claim message
            claim_embed = discord.Embed(
                description=f"{interaction.user.mention} has claimed this ticket. Please give them a moment to review the information you have provided us.",
                color=discord.Color.blue()
            )
            await interaction.followup.send(embed=claim_embed)
            
            # Send support log
            log_embed = discord.Embed(
                title="✅ Ticket Claimed",
                color=discord.Color.blue(),
                timestamp=discord.utils.utcnow()
            )
            log_embed.add_field(name="🎟 Ticket ID", value=f"#{ticket['id']}", inline=True)
            log_embed.add_field(name="👤 Claimed By", value=f"{interaction.user.mention} ({interaction.user.id})", inline=True)
            log_embed.add_field(name="📋 Department", value=DEPARTMENT_NAMES.get(ticket['department'], 'Unknown'), inline=True)
            log_embed.add_field(name="🔗 Channel", value=channel.mention if channel else "N/A", inline=True)
            await send_support_log(interaction.guild, log_embed)
        except Exception as e:
            print(f"Error claiming ticket: {e}")
            import traceback
            traceback.print_exc()
            await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)
    
    @discord.ui.button(label='Close', style=discord.ButtonStyle.danger, emoji='🔒')
    async def close_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Close a ticket"""
        try:
            await interaction.response.defer()
            
            ticket = db.get_ticket(thread_id=self.thread_id)
            if not ticket:
                await interaction.followup.send("❌ Ticket not found!", ephemeral=True)
                return
            
            if ticket['status'] == 'closed':
                await interaction.followup.send("❌ This ticket is already closed!", ephemeral=True)
                return
            
            # Create transcript before closing
            if not ticket.get('transcript_created'):
                await create_ticket_transcript(interaction.guild, self.thread_id, ticket)
            
            # Update ticket status
            closed_time = datetime.now()
            db.update_ticket(self.thread_id, status='closed', closed_at=closed_time.isoformat())
            
            # Send support log before deleting channel
            log_embed = discord.Embed(
                title="🔒 Ticket Closed",
                color=discord.Color.red(),
                timestamp=discord.utils.utcnow()
            )
            log_embed.add_field(name="🎟 Ticket ID", value=f"#{ticket['id']}", inline=True)
            log_embed.add_field(name="👤 Closed By", value=f"{interaction.user.mention} ({interaction.user.id})", inline=True)
            log_embed.add_field(name="👤 Ticket Creator", value=f"<@{ticket['user_id']}>", inline=True)
            log_embed.add_field(name="📋 Department", value=DEPARTMENT_NAMES.get(ticket['department'], 'Unknown'), inline=True)
            if ticket.get('claimed_by'):
                claimed_user = interaction.guild.get_member(ticket['claimed_by'])
                if claimed_user:
                    log_embed.add_field(name="✅ Was Claimed By", value=claimed_user.mention, inline=True)
            log_embed.add_field(name="🕒 Closed At", value=f"<t:{int(closed_time.timestamp())}:F>", inline=False)
            await send_support_log(interaction.guild, log_embed)
            
            # Delete the channel
            channel = interaction.guild.get_channel(self.thread_id)
            if channel:
                await channel.delete(reason=f"Ticket closed by {interaction.user}")
            
            await interaction.followup.send("✅ Ticket closed successfully!", ephemeral=True)
        except Exception as e:
            print(f"Error closing ticket: {e}")
            import traceback
            traceback.print_exc()
            await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)
    
    @discord.ui.button(label='Create Transcript', style=discord.ButtonStyle.secondary, emoji='📄')
    async def transcript_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Create a transcript"""
        try:
            await interaction.response.defer()
            
            ticket = db.get_ticket(thread_id=self.thread_id)
            if not ticket:
                await interaction.followup.send("❌ Ticket not found!", ephemeral=True)
                return
            
            transcript_file = await create_ticket_transcript(interaction.guild, self.thread_id, ticket)
            
            if transcript_file:
                await interaction.followup.send("✅ Transcript created!", file=transcript_file, ephemeral=True)
                db.update_ticket(self.thread_id, transcript_created=True)
            else:
                await interaction.followup.send("❌ Failed to create transcript.", ephemeral=True)
        except Exception as e:
            print(f"Error creating transcript: {e}")
            import traceback
            traceback.print_exc()
            await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)

async def create_ticket_transcript(guild: discord.Guild, channel_id: int, ticket: dict) -> Optional[discord.File]:
    """Create an HTML transcript of a ticket channel"""
    try:
        channel = guild.get_channel(channel_id)
        if not channel:
            return None
        
        # Build HTML transcript
        html_content = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>Ticket #{ticket.get('id', 'Unknown')} Transcript</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; background: #36393f; color: #dcddde; }}
        .header {{ background: #2f3136; padding: 20px; border-radius: 5px; margin-bottom: 20px; }}
        .message {{ background: #2f3136; padding: 10px; margin: 10px 0; border-radius: 5px; border-left: 3px solid #5865f2; }}
        .author {{ font-weight: bold; color: #5865f2; }}
        .timestamp {{ color: #72767d; font-size: 0.9em; }}
        .content {{ margin-top: 5px; }}
        .embed {{ background: #2f3136; border-left: 4px solid #5865f2; padding: 10px; margin: 10px 0; }}
        .embed-title {{ font-weight: bold; color: #5865f2; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>Ticket Transcript</h1>
        <p><strong>Ticket ID:</strong> #{ticket.get('id', 'Unknown')}</p>
        <p><strong>User:</strong> {ticket.get('roblox_username', 'Unknown')} (Discord: {ticket.get('user_id', 'Unknown')})</p>
        <p><strong>Department:</strong> {DEPARTMENT_NAMES.get(ticket.get('department', ''), 'Unknown')}</p>
        <p><strong>Created:</strong> {ticket.get('created_at', 'Unknown')}</p>
    </div>
"""
        
        # Fetch messages
        async for message in channel.history(limit=None, oldest_first=True):
            author_name = message.author.display_name or message.author.name
            timestamp = message.created_at.strftime("%Y-%m-%d %H:%M:%S UTC")
            
            content_escaped = html.escape(message.content) if message.content else '(No content)'
            author_name_escaped = html.escape(author_name)
            
            html_content += f"""
    <div class="message">
        <div class="author">{author_name_escaped}</div>
        <div class="timestamp">{timestamp}</div>
        <div class="content">{content_escaped}</div>
"""
            
            # Add embeds
            for embed in message.embeds:
                embed_title = html.escape(embed.title) if embed.title else 'Embed'
                embed_desc = html.escape(embed.description) if embed.description else ''
                html_content += f"""
        <div class="embed">
            <div class="embed-title">{embed_title}</div>
            <div>{embed_desc}</div>
        </div>
"""
            
            html_content += "    </div>\n"
        
        html_content += """
</body>
</html>
"""
        
        # Create file
        filename = f"ticket_{ticket.get('id', 'unknown')}_transcript.html"
        with open(filename, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        file = discord.File(filename, filename=filename)
        
        # Clean up file after a delay (async)
        async def cleanup_file():
            await asyncio.sleep(60)  # Wait 60 seconds
            try:
                if os.path.exists(filename):
                    os.remove(filename)
            except:
                pass
        
        asyncio.create_task(cleanup_file())
        
        return file
    except Exception as e:
        print(f"Error creating transcript: {e}")
        import traceback
        traceback.print_exc()
        return None

@tree.command(name='createpanel', description='Create the support panel')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.checks.has_permissions(administrator=True)
async def createpanel(interaction: discord.Interaction):
    """Create the support panel"""
    try:
        await interaction.response.defer(ephemeral=True)
        
        if not SUPPORT_PANEL_CHANNEL_ID:
            await interaction.followup.send("❌ Support panel channel is not configured!", ephemeral=True)
            return
        
        panel_channel = interaction.guild.get_channel(SUPPORT_PANEL_CHANNEL_ID)
        if not panel_channel:
            await interaction.followup.send("❌ Support panel channel not found!", ephemeral=True)
            return
        
        # Check if panel already exists
        existing_panel = db.get_support_panel(panel_channel.id)
        if existing_panel:
            try:
                # Try to fetch and update existing panel
                existing_message = await panel_channel.fetch_message(existing_panel['message_id'])
                view = SupportPanelView()
                panel_embed = discord.Embed(
                    title="🆘 Support Helpdesk",
                    description="If you need assistance from our Support Team, please select one of the options below to help you get started!",
                    color=discord.Color.blue()
                )
                await existing_message.edit(embed=panel_embed, view=view)
                await interaction.followup.send(f"✅ Support panel updated in {panel_channel.mention}!", ephemeral=True)
                return
            except discord.NotFound:
                # Message was deleted, create new one
                db.remove_support_panel(panel_channel.id)
            except Exception as e:
                print(f"Error updating existing panel: {e}")
        
        # Create panel embed
        panel_embed = discord.Embed(
            title="🆘 Support Helpdesk",
            description="If you need assistance from our Support Team, please select one of the options below to help you get started!",
            color=discord.Color.blue()
        )
        
        view = SupportPanelView()
        message = await panel_channel.send(embed=panel_embed, view=view)
        
        # Store panel message ID
        db.add_support_panel(panel_channel.id, message.id)
        
        await interaction.followup.send(f"✅ Support panel created in {panel_channel.mention}!", ephemeral=True)
    except Exception as e:
        print(f"Error creating support panel: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)

@tree.command(name='transfer', description='Transfer a ticket to a different department')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.describe(department='The department to transfer the ticket to')
@app_commands.choices(department=[
    app_commands.Choice(name='General Support', value='general'),
    app_commands.Choice(name='Communications', value='communications'),
    app_commands.Choice(name='Human Resources', value='human_resources'),
    app_commands.Choice(name='Operations', value='operations'),
    app_commands.Choice(name='Bug Reports', value='bug_reports')
])
@app_commands.checks.has_permissions(administrator=True)
async def transfer(interaction: discord.Interaction, department: str):
    """Transfer a ticket to a different department"""
    try:
        await interaction.response.defer(ephemeral=True)
        
        if not isinstance(interaction.channel, discord.TextChannel):
            await interaction.followup.send("❌ This command can only be used in a ticket channel!", ephemeral=True)
            return
        
        ticket = db.get_ticket(thread_id=interaction.channel.id)
        if not ticket:
            await interaction.followup.send("❌ This is not a valid ticket channel!", ephemeral=True)
            return
        
        if ticket['status'] == 'closed':
            await interaction.followup.send("❌ Cannot transfer a closed ticket!", ephemeral=True)
            return
        
        old_dept = ticket['department']
        new_dept = department
        
        # Get new department info
        new_dept_name = DEPARTMENT_NAMES.get(new_dept, 'Support')
        new_dept_role_id = DEPARTMENT_ROLES.get(new_dept, 0)
        new_dept_prefix = DEPARTMENT_PREFIXES.get(new_dept, 'ticket')
        
        # Update channel name
        username_clean = re.sub(r'[^a-zA-Z0-9_-]', '', (ticket.get('roblox_username') or 'user').replace(' ', ''))[:20]
        new_channel_name = f"{new_dept_prefix}-{username_clean.lower()}"
        await interaction.channel.edit(name=new_channel_name)
        
        # Update permissions
        overwrites = interaction.channel.overwrites.copy()
        
        # Remove old department role
        old_dept_role_id = DEPARTMENT_ROLES.get(old_dept, 0)
        if old_dept_role_id:
            old_dept_role = interaction.guild.get_role(old_dept_role_id)
            if old_dept_role and old_dept_role in overwrites:
                del overwrites[old_dept_role]
        
        # Add new department role
        if new_dept_role_id:
            new_dept_role = interaction.guild.get_role(new_dept_role_id)
            if new_dept_role:
                overwrites[new_dept_role] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)
        
        await interaction.channel.edit(overwrites=overwrites)
        
        # Update database
        db.update_ticket(interaction.channel.id, department=new_dept)
        
        # Send support log
        log_embed = discord.Embed(
            title="🔄 Ticket Transferred",
            color=discord.Color.orange(),
            timestamp=discord.utils.utcnow()
        )
        log_embed.add_field(name="🎟 Ticket ID", value=f"#{ticket['id']}", inline=True)
        log_embed.add_field(name="👤 Transferred By", value=f"{interaction.user.mention} ({interaction.user.id})", inline=True)
        log_embed.add_field(name="📋 From", value=DEPARTMENT_NAMES.get(old_dept, 'Unknown'), inline=True)
        log_embed.add_field(name="📋 To", value=new_dept_name, inline=True)
        log_embed.add_field(name="🔗 Channel", value=interaction.channel.mention, inline=True)
        await send_support_log(interaction.guild, log_embed)
        
        await interaction.followup.send(f"✅ Ticket transferred to {new_dept_name}!", ephemeral=True)
    except Exception as e:
        print(f"Error transferring ticket: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)

@tree.command(name='add', description='Add a user to the current ticket')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.describe(user='The user to add to the ticket')
@app_commands.checks.has_permissions(administrator=True)
async def add_user(interaction: discord.Interaction, user: discord.Member):
    """Add a user to a ticket"""
    try:
        await interaction.response.defer(ephemeral=True)
        
        if not isinstance(interaction.channel, discord.TextChannel):
            await interaction.followup.send("❌ This command can only be used in a ticket channel!", ephemeral=True)
            return
        
        ticket = db.get_ticket(thread_id=interaction.channel.id)
        if not ticket:
            await interaction.followup.send("❌ This is not a valid ticket channel!", ephemeral=True)
            return
        
        # Add user to channel
        await interaction.channel.set_permissions(user, view_channel=True, send_messages=True, read_message_history=True)
        
        # Send support log
        log_embed = discord.Embed(
            title="➕ User Added to Ticket",
            color=discord.Color.green(),
            timestamp=discord.utils.utcnow()
        )
        log_embed.add_field(name="🎟 Ticket ID", value=f"#{ticket['id']}", inline=True)
        log_embed.add_field(name="👤 Added By", value=f"{interaction.user.mention} ({interaction.user.id})", inline=True)
        log_embed.add_field(name="➕ User Added", value=f"{user.mention} ({user.id})", inline=True)
        log_embed.add_field(name="🔗 Channel", value=interaction.channel.mention, inline=True)
        await send_support_log(interaction.guild, log_embed)
        
        await interaction.followup.send(f"✅ {user.mention} has been added to this ticket!", ephemeral=True)
    except Exception as e:
        print(f"Error adding user to ticket: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)

@tree.command(name='24hr', description='Set 24 hour inactivity timer for ticket')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.checks.has_permissions(administrator=True)
async def set_24hr(interaction: discord.Interaction):
    """Set 24 hour inactivity timer"""
    await set_inactivity_timer(interaction, 24)

@tree.command(name='12hr', description='Set 12 hour inactivity timer for ticket')
@app_commands.guilds(discord.Object(id=921922548088832050))
@app_commands.checks.has_permissions(administrator=True)
async def set_12hr(interaction: discord.Interaction):
    """Set 12 hour inactivity timer"""
    await set_inactivity_timer(interaction, 12)

async def set_inactivity_timer(interaction: discord.Interaction, hours: int):
    """Set inactivity timer for a ticket"""
    try:
        await interaction.response.defer(ephemeral=True)
        
        if not isinstance(interaction.channel, discord.TextChannel):
            await interaction.followup.send("❌ This command can only be used in a ticket channel!", ephemeral=True)
            return
        
        ticket = db.get_ticket(thread_id=interaction.channel.id)
        if not ticket:
            await interaction.followup.send("❌ This is not a valid ticket channel!", ephemeral=True)
            return
        
        if ticket['status'] == 'closed':
            await interaction.followup.send("❌ Cannot set timer for a closed ticket!", ephemeral=True)
            return
        
        # Calculate deadline
        deadline = datetime.now() + timedelta(hours=hours)
        
        # Add timer to database
        db.add_inactivity_timer(interaction.channel.id, hours, deadline)
        
        # Send warning message
        embed = discord.Embed(
            title=f"⏰ {hours} Hour Response Required",
            description=f"This ticket requires a response within {hours} hours or it will automatically close.",
            color=discord.Color.orange()
        )
        embed.add_field(name="Deadline", value=f"<t:{int(deadline.timestamp())}:F>", inline=False)
        await interaction.channel.send(embed=embed)
        
        # Send support log
        log_embed = discord.Embed(
            title=f"⏰ Inactivity Timer Set",
            color=discord.Color.orange(),
            timestamp=discord.utils.utcnow()
        )
        log_embed.add_field(name="🎟 Ticket ID", value=f"#{ticket['id']}", inline=True)
        log_embed.add_field(name="👤 Set By", value=f"{interaction.user.mention} ({interaction.user.id})", inline=True)
        log_embed.add_field(name="⏰ Duration", value=f"{hours} hours", inline=True)
        log_embed.add_field(name="🕒 Deadline", value=f"<t:{int(deadline.timestamp())}:F>", inline=False)
        log_embed.add_field(name="🔗 Channel", value=interaction.channel.mention, inline=True)
        await send_support_log(interaction.guild, log_embed)
        
        await interaction.followup.send(f"✅ {hours} hour inactivity timer set! Ticket will auto-close if no response.", ephemeral=True)
    except Exception as e:
        print(f"Error setting inactivity timer: {e}")
        import traceback
        traceback.print_exc()
        await interaction.followup.send("❌ An error occurred. Please try again later.", ephemeral=True)

# Restore support panel views on startup
async def restore_support_panels():
    """Restore support panel views after bot restart"""
    await asyncio.sleep(5)  # Wait for bot to be fully ready
    try:
        if not SUPPORT_PANEL_CHANNEL_ID:
            return
        
        for guild in bot.guilds:
            panel_channel = guild.get_channel(SUPPORT_PANEL_CHANNEL_ID)
            if panel_channel:
                panel_data = db.get_support_panel(panel_channel.id)
                if panel_data:
                    try:
                        message = await panel_channel.fetch_message(panel_data['message_id'])
                        view = SupportPanelView()
                        await message.edit(view=view)
                        print(f"✓ Restored support panel view in {panel_channel.name}")
                    except discord.NotFound:
                        # Message was deleted, remove from database
                        db.remove_support_panel(panel_channel.id)
                        print(f"✗ Support panel message not found, removed from database")
                    except Exception as e:
                        print(f"Error restoring support panel: {e}")
    except Exception as e:
        print(f"Error in restore_support_panels: {e}")

# Auto-close expired tickets
async def check_inactivity_timers():
    """Check and close expired tickets"""
    while True:
        await asyncio.sleep(60)  # Check every minute
        try:
            expired = db.get_expired_inactivity_timers()
            for timer in expired:
                thread_id = timer['thread_id']
                ticket = db.get_ticket(thread_id=thread_id)
                
                if ticket and ticket['status'] == 'open':
                    # Get guild and channel
                    for guild in bot.guilds:
                        channel = guild.get_channel(thread_id)
                        if channel:
                            # Create transcript before closing
                            if not ticket.get('transcript_created'):
                                await create_ticket_transcript(guild, thread_id, ticket)
                            
                            try:
                                # Send closing message
                                embed = discord.Embed(
                                    title="🔒 Ticket Auto-Closed",
                                    description="This ticket has been automatically closed due to inactivity.",
                                    color=discord.Color.red()
                                )
                                await channel.send(embed=embed)
                                
                                # Update ticket status
                                closed_time = datetime.now()
                                db.update_ticket(thread_id, status='closed', closed_at=closed_time.isoformat())
                                
                                # Send support log
                                log_embed = discord.Embed(
                                    title="🔒 Ticket Auto-Closed (Inactivity)",
                                    color=discord.Color.red(),
                                    timestamp=discord.utils.utcnow()
                                )
                                log_embed.add_field(name="🎟 Ticket ID", value=f"#{ticket['id']}", inline=True)
                                log_embed.add_field(name="👤 Ticket Creator", value=f"<@{ticket['user_id']}>", inline=True)
                                log_embed.add_field(name="📋 Department", value=DEPARTMENT_NAMES.get(ticket['department'], 'Unknown'), inline=True)
                                log_embed.add_field(name="⏰ Timer Duration", value=f"{timer['hours']} hours", inline=True)
                                log_embed.add_field(name="🕒 Closed At", value=f"<t:{int(closed_time.timestamp())}:F>", inline=False)
                                await send_support_log(guild, log_embed)
                                
                                # Delete channel
                                await asyncio.sleep(2)
                                await channel.delete(reason="Auto-closed due to inactivity")
                            except discord.NotFound:
                                # Channel already deleted
                                pass
                            except Exception as e:
                                print(f"Error auto-closing ticket {thread_id}: {e}")
                            
                            # Remove timer
                            db.remove_inactivity_timer(thread_id)
                            break
        except Exception as e:
            print(f"Error checking inactivity timers: {e}")

# Cleanup expired verification codes periodically
async def cleanup_expired_codes():
    """Clean up expired verification codes"""
    while True:
        await asyncio.sleep(60)  # Check every minute
        now = datetime.now()
        expired = [user_id for user_id, data in verification_codes.items() if now > data['expiry']]
        for user_id in expired:
            del verification_codes[user_id]


# Run the bot
if __name__ == '__main__':
    # Load bot token from environment
    token = os.getenv('DISCORD_BOT_TOKEN')
    if not token or token == 'your_discord_bot_token_here':
        print("ERROR: DISCORD_BOT_TOKEN environment variable not set!")
        print("Please set your Discord bot token in the .env file")
        exit(1)
    
    bot.run(token)