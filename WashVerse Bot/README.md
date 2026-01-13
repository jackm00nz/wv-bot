# William from WashVerse - Discord Bot

> **📖 Looking to host this bot?** Check out [HOSTING_GUIDE.md](HOSTING_GUIDE.md) for a comprehensive hosting guide!

A Discord bot for the WashVerse Roblox Car Wash Group that handles Roblox-to-Discord verification and automatic role assignment.

## Features

- 🔐 **Roblox Account Verification**: Verify your Roblox account by linking it to your Discord account
- 🎭 **Automatic Role Assignment**: Automatically assign Discord roles based on your Roblox group rank
- ✅ **Secure Verification Process**: Uses verification codes in Roblox profile descriptions

## Setup

### Prerequisites

- Python 3.8 or higher
- A Discord bot token (create one at https://discord.com/developers/applications)
- Your Roblox group ID

### Installation

1. **Clone or download this repository**

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Create a `.env` file**:
   ```bash
   cp .env.example .env
   ```

4. **Configure your `.env` file**:
   - `DISCORD_BOT_TOKEN`: Your Discord bot token
   - `ROBLOX_GROUP_ID`: Your Roblox group ID (found in your group URL)
   - `VERIFICATION_CHANNEL_ID`: (Optional) Channel ID for verification commands
   - `VERIFIED_ROLE_ID`: Discord role ID for the verified role (assigned to all verified users)
   - `RANK_ROLE_MAPPING`: JSON mapping of Roblox rank IDs to Discord role IDs
     ```json
     {"1": "123456789012345678", "2": "987654321098765432"}
     ```

5. **Set up Discord Bot Permissions**:
   - Make sure your bot has the following permissions:
     - Send Messages
     - Embed Links
     - Manage Roles
     - Read Message History
   - The bot's role should be higher than the roles it needs to assign

6. **Run the bot**:
   
   **Option 1: Using the startup script (Recommended)**:
   ```bash
   ./start.sh
   ```
   
   **Option 2: Run directly**:
   ```bash
   python bot.py
   ```
   
   **Management commands**:
   - `./start.sh` - Start the bot in the background
   - `./stop.sh` - Stop the running bot
   - `./status.sh` - Check if the bot is running and view status

## Usage

### Verification Commands

All commands use Discord slash commands (type `/` to see available commands):

- `/verify <roblox_username>` - Start the verification process
- `/confirm` - Confirm verification after adding the code to your Roblox profile
- `/checkrank` - Check your current verified rank (coming soon)
- `/unverify` - Unlink your Roblox account (coming soon)

### Verification Process

1. User runs `/verify <roblox_username>`
2. Bot generates a unique verification code
3. User adds the code to their Roblox profile description
4. User runs `/confirm` to complete verification
5. Bot checks the code in the profile and assigns appropriate roles

## Role Configuration

### Verified Role

The `VERIFIED_ROLE_ID` is assigned to all users who successfully verify their Roblox account. This role indicates that the user has linked their Roblox account to their Discord account.

### Rank-Based Role Mapping

To set up rank-based role mapping, you need to know:
- Your Roblox group's rank IDs (1 = Guest, 2 = Member, etc.)
- Your Discord role IDs (right-click role → Copy ID, with Developer Mode enabled)

Add these to your `.env` file in JSON format. You can assign either a single role or multiple roles per rank (comma-separated):

**Single role per rank:**
```json
{"1": "discord_role_id_1", "2": "discord_role_id_2"}
```

**Multiple roles per rank (comma-separated):**
```json
{"1": "discord_role_id_1,discord_role_id_2", "2": "discord_role_id_3"}
```

**Note**: Users receive both the verified role AND their rank-based role(s) upon successful verification.

## Troubleshooting

- **Bot doesn't assign roles**: Make sure the bot's role is higher than the target roles in Discord server settings
- **Verification fails**: Ensure the user is a member of the Roblox group and the code is in their profile description
- **API errors**: Check your internet connection and Roblox API status

## Future Enhancements

- Persistent storage for verified users (database)
- Automatic rank updates
- Verification code removal from profiles
- Admin commands for managing verified users
- Multiple group support

## License

This project is for the WashVerse Roblox Car Wash Group.