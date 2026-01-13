"""
Database module for persistent storage
Uses SQLite for simple, file-based database storage
"""
import sqlite3
import json
from typing import Dict, List, Optional, Tuple
from datetime import datetime
import os


class Database:
    """Database manager for bot data persistence"""
    
    def __init__(self, db_path: str = "bot_data.db"):
        """Initialize database connection"""
        self.db_path = db_path
        self.init_database()
    
    def get_connection(self):
        """Get database connection"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # Enable column access by name
        return conn
    
    def init_database(self):
        """Initialize database tables"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Verified users table (discord_id -> roblox_user_id)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS verified_users (
                discord_id INTEGER PRIMARY KEY,
                roblox_user_id INTEGER NOT NULL,
                verified_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Rank requirements table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS rank_requirements (
                rank INTEGER PRIMARY KEY,
                sessions_attended INTEGER DEFAULT 0,
                sessions_hosted INTEGER DEFAULT 0,
                minutes INTEGER DEFAULT 0,
                messages INTEGER DEFAULT 0,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Mod logs table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS mod_logs (
                case_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                moderator_id INTEGER NOT NULL,
                action_type TEXT NOT NULL,
                reason TEXT,
                proof TEXT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                duration TEXT,
                FOREIGN KEY (user_id) REFERENCES verified_users(discord_id)
            )
        ''')
        
        # Suggestions table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS suggestions (
                message_id INTEGER PRIMARY KEY,
                user_id INTEGER NOT NULL,
                suggestion TEXT NOT NULL,
                status TEXT DEFAULT 'pending',
                approver_id INTEGER,
                denier_id INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Scheduled suspensions table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS scheduled_suspensions (
                roblox_user_id INTEGER PRIMARY KEY,
                original_rank INTEGER NOT NULL,
                restore_time TIMESTAMP NOT NULL,
                roblox_username TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Scheduled LOA table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS scheduled_loa (
                roblox_user_id INTEGER PRIMARY KEY,
                end_date TIMESTAMP NOT NULL,
                role_id INTEGER NOT NULL,
                guild_id INTEGER NOT NULL,
                roblox_username TEXT,
                discord_user_id INTEGER,
                start_date TIMESTAMP NOT NULL,
                reason TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Alliances/Affiliates table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS alliances (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                group_name TEXT NOT NULL UNIQUE,
                group_link TEXT,
                rep_server_link TEXT,
                roblox_group_id INTEGER,
                category_id INTEGER,
                notifications_channel_id INTEGER,
                chat_channel_id INTEGER,
                role_id INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Representatives table (many-to-many: users can represent multiple groups, groups can have multiple reps)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS representatives (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                discord_user_id INTEGER NOT NULL,
                roblox_group_id INTEGER,
                alliance_id INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (alliance_id) REFERENCES alliances(id) ON DELETE CASCADE,
                UNIQUE(discord_user_id, roblox_group_id)
            )
        ''')
        
        # Session logs table (for /log command)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS session_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                host_discord_id INTEGER NOT NULL,
                requester_discord_id INTEGER NOT NULL,
                role TEXT NOT NULL,
                session_type TEXT DEFAULT 'session',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Support tickets table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS support_tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                thread_id INTEGER NOT NULL UNIQUE,
                user_id INTEGER NOT NULL,
                roblox_user_id INTEGER,
                roblox_username TEXT,
                roblox_rank TEXT,
                department TEXT NOT NULL,
                inquiry_type TEXT,
                message TEXT,
                claimed_by INTEGER,
                status TEXT DEFAULT 'open',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                closed_at TIMESTAMP,
                transcript_created BOOLEAN DEFAULT 0
            )
        ''')
        
        # Ticket inactivity timers table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS ticket_inactivity (
                thread_id INTEGER PRIMARY KEY,
                hours INTEGER NOT NULL,
                deadline TIMESTAMP NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Support panel messages table (for persistence)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS support_panels (
                channel_id INTEGER PRIMARY KEY,
                message_id INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        conn.commit()
        conn.close()
    
    # ========================================================================
    # Verified Users
    # ========================================================================
    
    def add_verified_user(self, discord_id: int, roblox_user_id: int):
        """Add or update verified user"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT OR REPLACE INTO verified_users (discord_id, roblox_user_id, verified_at)
            VALUES (?, ?, CURRENT_TIMESTAMP)
        ''', (discord_id, roblox_user_id))
        conn.commit()
        conn.close()
    
    def remove_verified_user(self, discord_id: int):
        """Remove verified user"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('DELETE FROM verified_users WHERE discord_id = ?', (discord_id,))
        conn.commit()
        conn.close()
    
    def get_verified_user(self, discord_id: int) -> Optional[int]:
        """Get Roblox user ID for Discord user"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT roblox_user_id FROM verified_users WHERE discord_id = ?', (discord_id,))
        row = cursor.fetchone()
        conn.close()
        return row['roblox_user_id'] if row else None
    
    def get_all_verified_users(self) -> Dict[int, int]:
        """Get all verified users as dictionary"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT discord_id, roblox_user_id FROM verified_users')
        rows = cursor.fetchall()
        conn.close()
        return {row['discord_id']: row['roblox_user_id'] for row in rows}
    
    # ========================================================================
    # Rank Requirements
    # ========================================================================
    
    def get_rank_requirement(self, rank: int) -> Optional[Dict[str, int]]:
        """Get requirements for a rank"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT sessions_attended, sessions_hosted, minutes, messages
            FROM rank_requirements WHERE rank = ?
        ''', (rank,))
        row = cursor.fetchone()
        conn.close()
        if row:
            return {
                'sessions_attended': row['sessions_attended'],
                'sessions_hosted': row['sessions_hosted'],
                'minutes': row['minutes'],
                'messages': row['messages']
            }
        return None
    
    def set_rank_requirement(self, rank: int, requirement_type: str, value: int):
        """Set a requirement for a rank"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Check if rank exists
        cursor.execute('SELECT rank FROM rank_requirements WHERE rank = ?', (rank,))
        if not cursor.fetchone():
            # Insert new row
            cursor.execute('''
                INSERT INTO rank_requirements (rank, sessions_attended, sessions_hosted, minutes, messages)
                VALUES (?, 0, 0, 0, 0)
            ''', (rank,))
        
        # Update the requirement
        cursor.execute(f'''
            UPDATE rank_requirements 
            SET {requirement_type} = ?, updated_at = CURRENT_TIMESTAMP
            WHERE rank = ?
        ''', (value, rank))
        conn.commit()
        conn.close()
    
    def get_all_rank_requirements(self) -> Dict[int, Dict[str, int]]:
        """Get all rank requirements"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM rank_requirements')
        rows = cursor.fetchall()
        conn.close()
        return {
            row['rank']: {
                'sessions_attended': row['sessions_attended'],
                'sessions_hosted': row['sessions_hosted'],
                'minutes': row['minutes'],
                'messages': row['messages']
            }
            for row in rows
        }
    
    # ========================================================================
    # Mod Logs
    # ========================================================================
    
    def add_mod_log(self, user_id: int, moderator_id: int, action_type: str, reason: str = None,
                    proof: str = None, duration: str = None, case_id: int = None) -> int:
        """Add a mod log entry"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        if case_id:
            cursor.execute('''
                INSERT INTO mod_logs (case_id, user_id, moderator_id, action_type, reason, proof, duration)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (case_id, user_id, moderator_id, action_type, reason, proof, duration))
        else:
            cursor.execute('''
                INSERT INTO mod_logs (user_id, moderator_id, action_type, reason, proof, duration)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (user_id, moderator_id, action_type, reason, proof, duration))
            case_id = cursor.lastrowid
        
        conn.commit()
        conn.close()
        return case_id
    
    def get_mod_logs(self, user_id: int) -> List[Dict]:
        """Get mod logs for a user"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT * FROM mod_logs 
            WHERE user_id = ?
            ORDER BY timestamp DESC
        ''', (user_id,))
        rows = cursor.fetchall()
        conn.close()
        return [dict(row) for row in rows]
    
    def remove_mod_log(self, case_id: int):
        """Remove a mod log entry"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('DELETE FROM mod_logs WHERE case_id = ?', (case_id,))
        conn.commit()
        conn.close()
    
    def get_next_case_id(self) -> int:
        """Get the next case ID"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT MAX(case_id) as max_id FROM mod_logs')
        row = cursor.fetchone()
        conn.close()
        return (row['max_id'] or 0) + 1
    
    # ========================================================================
    # Suggestions
    # ========================================================================
    
    def add_suggestion(self, message_id: int, user_id: int, suggestion: str):
        """Add a suggestion"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT OR REPLACE INTO suggestions (message_id, user_id, suggestion, status)
            VALUES (?, ?, ?, 'pending')
        ''', (message_id, user_id, suggestion))
        conn.commit()
        conn.close()
    
    def update_suggestion_status(self, message_id: int, status: str, approver_id: int = None, denier_id: int = None):
        """Update suggestion status"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            UPDATE suggestions 
            SET status = ?, approver_id = ?, denier_id = ?, updated_at = CURRENT_TIMESTAMP
            WHERE message_id = ?
        ''', (status, approver_id, denier_id, message_id))
        conn.commit()
        conn.close()
    
    def get_suggestion(self, message_id: int) -> Optional[Dict]:
        """Get a suggestion"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM suggestions WHERE message_id = ?', (message_id,))
        row = cursor.fetchone()
        conn.close()
        return dict(row) if row else None
    
    def get_all_suggestions(self) -> Dict[int, Dict]:
        """Get all suggestions"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM suggestions')
        rows = cursor.fetchall()
        conn.close()
        return {row['message_id']: dict(row) for row in rows}
    
    # ========================================================================
    # Scheduled Suspensions
    # ========================================================================
    
    def add_scheduled_suspension(self, roblox_user_id: int, original_rank: int, restore_time: datetime, roblox_username: str):
        """Add a scheduled suspension"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT OR REPLACE INTO scheduled_suspensions 
            (roblox_user_id, original_rank, restore_time, roblox_username)
            VALUES (?, ?, ?, ?)
        ''', (roblox_user_id, original_rank, restore_time.isoformat(), roblox_username))
        conn.commit()
        conn.close()
    
    def remove_scheduled_suspension(self, roblox_user_id: int):
        """Remove a scheduled suspension"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('DELETE FROM scheduled_suspensions WHERE roblox_user_id = ?', (roblox_user_id,))
        conn.commit()
        conn.close()
    
    def get_scheduled_suspensions(self) -> Dict[int, Dict]:
        """Get all scheduled suspensions"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM scheduled_suspensions')
        rows = cursor.fetchall()
        conn.close()
        result = {}
        for row in rows:
            result[row['roblox_user_id']] = {
                'original_rank': row['original_rank'],
                'restore_time': datetime.fromisoformat(row['restore_time']),
                'roblox_username': row['roblox_username']
            }
        return result
    
    # ========================================================================
    # Alliances/Affiliates
    # ========================================================================
    
    def add_alliance(self, group_name: str, group_link: str = None, rep_server_link: str = None,
                     roblox_group_id: int = None, category_id: int = None,
                     notifications_channel_id: int = None, chat_channel_id: int = None,
                     role_id: int = None) -> int:
        """Add an alliance/affiliate"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO alliances (group_name, group_link, rep_server_link, roblox_group_id,
                                 category_id, notifications_channel_id, chat_channel_id, role_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (group_name, group_link, rep_server_link, roblox_group_id,
              category_id, notifications_channel_id, chat_channel_id, role_id))
        alliance_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return alliance_id
    
    def get_alliance(self, alliance_id: int = None, group_name: str = None,
                     roblox_group_id: int = None) -> Optional[Dict]:
        """Get an alliance by ID, group name, or Roblox group ID"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        if alliance_id:
            cursor.execute('SELECT * FROM alliances WHERE id = ?', (alliance_id,))
        elif group_name:
            cursor.execute('SELECT * FROM alliances WHERE group_name = ?', (group_name,))
        elif roblox_group_id:
            cursor.execute('SELECT * FROM alliances WHERE roblox_group_id = ?', (roblox_group_id,))
        else:
            conn.close()
            return None
        
        row = cursor.fetchone()
        conn.close()
        return dict(row) if row else None
    
    def get_all_alliances(self) -> List[Dict]:
        """Get all alliances"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM alliances ORDER BY group_name')
        rows = cursor.fetchall()
        conn.close()
        return [dict(row) for row in rows]
    
    def update_alliance(self, alliance_id: int, **kwargs):
        """Update alliance fields"""
        if not kwargs:
            return
        
        conn = self.get_connection()
        cursor = conn.cursor()
        
        allowed_fields = ['group_name', 'group_link', 'rep_server_link', 'roblox_group_id',
                         'category_id', 'notifications_channel_id', 'chat_channel_id', 'role_id']
        updates = []
        values = []
        
        for field, value in kwargs.items():
            if field in allowed_fields:
                updates.append(f"{field} = ?")
                values.append(value)
        
        if updates:
            values.append(alliance_id)
            cursor.execute(f'''
                UPDATE alliances
                SET {', '.join(updates)}
                WHERE id = ?
            ''', values)
            conn.commit()
        
        conn.close()
    
    def delete_alliance(self, alliance_id: int):
        """Delete an alliance"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('DELETE FROM alliances WHERE id = ?', (alliance_id,))
        conn.commit()
        conn.close()
    
    # ========================================================================
    # Representatives
    # ========================================================================
    
    def add_representative(self, discord_user_id: int, roblox_group_id: int = None,
                          alliance_id: int = None) -> int:
        """Add a representative"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT OR REPLACE INTO representatives (discord_user_id, roblox_group_id, alliance_id)
            VALUES (?, ?, ?)
        ''', (discord_user_id, roblox_group_id, alliance_id))
        rep_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return rep_id
    
    def get_representatives(self, roblox_group_id: int = None,
                           alliance_id: int = None) -> List[Dict]:
        """Get representatives for a group or alliance"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        if roblox_group_id:
            cursor.execute('SELECT * FROM representatives WHERE roblox_group_id = ?', (roblox_group_id,))
        elif alliance_id:
            cursor.execute('SELECT * FROM representatives WHERE alliance_id = ?', (alliance_id,))
        else:
            cursor.execute('SELECT * FROM representatives')
        
        rows = cursor.fetchall()
        conn.close()
        return [dict(row) for row in rows]
    
    def get_all_representatives(self) -> List[Dict]:
        """Get all representatives"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM representatives')
        rows = cursor.fetchall()
        conn.close()
        return [dict(row) for row in rows]
    
    def remove_representative(self, discord_user_id: int, roblox_group_id: int = None,
                             alliance_id: int = None):
        """Remove a representative"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        if roblox_group_id:
            cursor.execute('DELETE FROM representatives WHERE discord_user_id = ? AND roblox_group_id = ?',
                         (discord_user_id, roblox_group_id))
        elif alliance_id:
            cursor.execute('DELETE FROM representatives WHERE discord_user_id = ? AND alliance_id = ?',
                         (discord_user_id, alliance_id))
        else:
            cursor.execute('DELETE FROM representatives WHERE discord_user_id = ?', (discord_user_id,))
        
        conn.commit()
        conn.close()
    
    # ========================================================================
    # Scheduled LOA
    # ========================================================================
    
    def add_scheduled_loa(self, roblox_user_id: int, start_date: datetime, end_date: datetime,
                         role_id: int, guild_id: int, roblox_username: str, discord_user_id: int = None, reason: str = None):
        """Add a scheduled LOA"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT OR REPLACE INTO scheduled_loa 
            (roblox_user_id, start_date, end_date, role_id, guild_id, roblox_username, discord_user_id, reason)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (roblox_user_id, start_date.isoformat(), end_date.isoformat(), role_id, guild_id, roblox_username, discord_user_id, reason))
        conn.commit()
        conn.close()
    
    def remove_scheduled_loa(self, roblox_user_id: int):
        """Remove a scheduled LOA"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('DELETE FROM scheduled_loa WHERE roblox_user_id = ?', (roblox_user_id,))
        conn.commit()
        conn.close()
    
    def get_scheduled_loa(self) -> Dict[int, Dict]:
        """Get all scheduled LOA"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM scheduled_loa')
        rows = cursor.fetchall()
        conn.close()
        result = {}
        for row in rows:
            result[row['roblox_user_id']] = {
                'end_date': datetime.fromisoformat(row['end_date']),
                'role_id': row['role_id'],
                'guild_id': row['guild_id'],
                'roblox_username': row['roblox_username'],
                'discord_user_id': row['discord_user_id'],
                'start_date': datetime.fromisoformat(row['start_date']),
                'reason': row['reason']
            }
        return result
    
    # ========================================================================
    # Support Tickets
    # ========================================================================
    
    def add_ticket(self, thread_id: int, user_id: int, department: str, inquiry_type: str = None,
                   message: str = None, roblox_user_id: int = None, roblox_username: str = None,
                   roblox_rank: str = None) -> int:
        """Add a support ticket"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO support_tickets (thread_id, user_id, roblox_user_id, roblox_username, roblox_rank,
                                        department, inquiry_type, message)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (thread_id, user_id, roblox_user_id, roblox_username, roblox_rank, department, inquiry_type, message))
        ticket_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return ticket_id
    
    def get_ticket(self, thread_id: int = None, ticket_id: int = None) -> Optional[Dict]:
        """Get a ticket by thread_id or ticket_id"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        if thread_id:
            cursor.execute('SELECT * FROM support_tickets WHERE thread_id = ?', (thread_id,))
        elif ticket_id:
            cursor.execute('SELECT * FROM support_tickets WHERE id = ?', (ticket_id,))
        else:
            conn.close()
            return None
        
        row = cursor.fetchone()
        conn.close()
        return dict(row) if row else None
    
    def update_ticket(self, thread_id: int, **kwargs):
        """Update ticket fields"""
        if not kwargs:
            return
        
        conn = self.get_connection()
        cursor = conn.cursor()
        
        allowed_fields = ['claimed_by', 'status', 'department', 'closed_at', 'transcript_created']
        updates = []
        values = []
        
        for field, value in kwargs.items():
            if field in allowed_fields:
                updates.append(f"{field} = ?")
                values.append(value)
        
        if updates:
            values.append(thread_id)
            cursor.execute(f'''
                UPDATE support_tickets
                SET {', '.join(updates)}
                WHERE thread_id = ?
            ''', values)
            conn.commit()
        
        conn.close()
    
    def get_tickets_by_user(self, user_id: int) -> List[Dict]:
        """Get all tickets for a user"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM support_tickets WHERE user_id = ? ORDER BY created_at DESC', (user_id,))
        rows = cursor.fetchall()
        conn.close()
        return [dict(row) for row in rows]
    
    def get_open_tickets(self) -> List[Dict]:
        """Get all open tickets"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM support_tickets WHERE status = "open" ORDER BY created_at DESC')
        rows = cursor.fetchall()
        conn.close()
        return [dict(row) for row in rows]
    
    # ========================================================================
    # Ticket Inactivity Timers
    # ========================================================================
    
    def add_inactivity_timer(self, thread_id: int, hours: int, deadline: datetime):
        """Add an inactivity timer for a ticket"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT OR REPLACE INTO ticket_inactivity (thread_id, hours, deadline)
            VALUES (?, ?, ?)
        ''', (thread_id, hours, deadline.isoformat()))
        conn.commit()
        conn.close()
    
    def get_inactivity_timer(self, thread_id: int) -> Optional[Dict]:
        """Get inactivity timer for a ticket"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM ticket_inactivity WHERE thread_id = ?', (thread_id,))
        row = cursor.fetchone()
        conn.close()
        if row:
            return {
                'thread_id': row['thread_id'],
                'hours': row['hours'],
                'deadline': datetime.fromisoformat(row['deadline']),
                'created_at': datetime.fromisoformat(row['created_at']) if row['created_at'] else None
            }
        return None
    
    def remove_inactivity_timer(self, thread_id: int):
        """Remove inactivity timer for a ticket"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('DELETE FROM ticket_inactivity WHERE thread_id = ?', (thread_id,))
        conn.commit()
        conn.close()
    
    def get_expired_inactivity_timers(self) -> List[Dict]:
        """Get all expired inactivity timers"""
        conn = self.get_connection()
        cursor = conn.cursor()
        now = datetime.now().isoformat()
        cursor.execute('SELECT * FROM ticket_inactivity WHERE deadline <= ?', (now,))
        rows = cursor.fetchall()
        conn.close()
        result = []
        for row in rows:
            result.append({
                'thread_id': row['thread_id'],
                'hours': row['hours'],
                'deadline': datetime.fromisoformat(row['deadline']),
                'created_at': datetime.fromisoformat(row['created_at']) if row['created_at'] else None
            })
        return result
    # ========================================================================
    # Support Panels
    # ========================================================================
    
    def add_support_panel(self, channel_id: int, message_id: int):
        """Store support panel message ID"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT OR REPLACE INTO support_panels (channel_id, message_id)
            VALUES (?, ?)
        ''', (channel_id, message_id))
        conn.commit()
        conn.close()
    
    def get_support_panel(self, channel_id: int) -> Optional[Dict]:
        """Get support panel for a channel"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM support_panels WHERE channel_id = ?', (channel_id,))
        row = cursor.fetchone()
        conn.close()
        return dict(row) if row else None
    
    def remove_support_panel(self, channel_id: int):
        """Remove support panel"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('DELETE FROM support_panels WHERE channel_id = ?', (channel_id,))
        conn.commit()
        conn.close()
