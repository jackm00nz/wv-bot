# Hosting Guide for William from WashVerse Bot - DigitalOcean Edition

This guide will walk you through hosting your Discord bot on **DigitalOcean**, a popular and reliable VPS provider.

## Table of Contents
1. [Why DigitalOcean?](#why-digitalocean)
2. [Prerequisites](#prerequisites)
3. [Creating Your DigitalOcean Droplet](#creating-your-digitalocean-droplet)
4. [Initial Server Setup](#initial-server-setup)
5. [Bot Installation](#bot-installation)
6. [Running the Bot](#running-the-bot)
7. [Keeping the Bot Running](#keeping-the-bot-running)
8. [Monitoring & Maintenance](#monitoring--maintenance)
9. [Troubleshooting](#troubleshooting)
10. [DigitalOcean-Specific Tips](#digitalocean-specific-tips)

---

## Why DigitalOcean?

**DigitalOcean** is an excellent choice for hosting Discord bots because:
- ✅ **Simple pricing**: $6/month for 1GB RAM, 1 vCPU (perfect for Discord bots)
- ✅ **Easy setup**: User-friendly control panel
- ✅ **Reliable**: 99.99% uptime SLA
- ✅ **Great documentation**: Extensive guides and tutorials
- ✅ **Free credits**: $200 credit for new users (60 days)
- ✅ **Global data centers**: Choose the location closest to you
- ✅ **Backups**: Automated daily backups available ($1/month)

**Recommended Droplet Specs for this bot:**
- **Basic Plan**: $6/month
  - 1 GB RAM
  - 1 vCPU
  - 25 GB SSD
  - 1 TB transfer
  - Perfect for small to medium Discord servers

- **Professional Plan**: $12/month (if you have many features/commands)
  - 2 GB RAM
  - 1 vCPU
  - 50 GB SSD
  - 2 TB transfer

---

## Prerequisites

Before you begin, ensure you have:
- ✅ A DigitalOcean account ([Sign up here](https://m.do.co/c/your-referral-link) - get $200 free credit!)
- ✅ Discord Bot Token
- ✅ All API keys (Roblox OpenCloud, Series API, Trello)
- ✅ All Discord Channel/Role IDs configured
- ✅ A credit card or PayPal account (for DigitalOcean billing)
- ✅ Basic command line knowledge (we'll guide you through everything!)

---

## Creating Your DigitalOcean Droplet

### Step 1: Sign Up for DigitalOcean

1. Go to [digitalocean.com](https://www.digitalocean.com)
2. Click **"Sign Up"** and create an account
3. Verify your email address
4. Add a payment method (required, but you get $200 free credit!)

### Step 2: Create a New Droplet

1. **Log in** to your DigitalOcean dashboard
2. Click the **"Create"** button (top right)
3. Select **"Droplets"**

### Step 3: Choose Your Configuration

**Image (Operating System):**
- Select **"Ubuntu"**
- Choose **Ubuntu 22.04 (LTS)** or **Ubuntu 24.04 (LTS)** - Recommended
- LTS = Long Term Support (more stable)

**Plan:**
- Select **"Regular"** (not CPU-Optimized)
- Choose **"Basic"** plan ($6/month)
  - 1 GB RAM / 1 vCPU / 25 GB SSD

**Datacenter Region:**
- Choose the region **closest to you** or your Discord server users
- Popular choices:
  - **New York** (US East)
  - **San Francisco** (US West)
  - **Amsterdam** (Europe)
  - **Singapore** (Asia)

**Authentication:**
- **Recommended**: Select **"SSH keys"**
  - If you don't have an SSH key, click **"New SSH Key"**
  - Follow the instructions to generate and add your key
  - This is more secure than passwords
- **Alternative**: Select **"Password"** and set a strong password

**Finalize:**
- **Hostname**: `washverse-bot` (or any name you prefer)
- **Enable backups**: Optional ($1/month) - Recommended for production
- **Enable monitoring**: Free - Recommended
- **Add tags**: Optional (e.g., `discord-bot`, `washverse`)

### Step 4: Create the Droplet

1. Click **"Create Droplet"**
2. Wait 1-2 minutes for your droplet to be created
3. You'll receive an email with your droplet's IP address

### Step 5: Get Your Droplet Information

1. In your DigitalOcean dashboard, click on your new droplet
2. Note your **IP address** (e.g., `157.230.123.45`)
3. If you used SSH keys, you're ready to connect!
4. If you used a password, note it down securely

---

## Initial Server Setup

### Step 1: Connect to Your Droplet

**On macOS/Linux:**
```bash
ssh root@YOUR_DROPLET_IP
# Example: ssh root@157.230.123.45
```

**On Windows:**
- Use **PuTTY** (download from [putty.org](https://www.putty.org/))
- Or use **Windows Terminal** (Windows 10/11) with SSH built-in
- Or use **WSL** (Windows Subsystem for Linux)

**First connection:**
- You'll see a security warning - type `yes` to continue
- If using SSH keys, you'll connect immediately
- If using password, enter the password you set

### Step 2: Update System Packages

```bash
# Update package list
apt update

# Upgrade all packages
apt upgrade -y

# Install essential tools
apt install -y curl wget git ufw htop
```

### Step 3: Create a Non-Root User (Security Best Practice)

```bash
# Create a new user for the bot
adduser washverse-bot

# Add user to sudo group (for administrative tasks)
usermod -aG sudo washverse-bot

# Switch to the new user
su - washverse-bot
```

**Note:** From now on, use `sudo` before commands that need root privileges.

### Step 4: Set Up SSH Key for New User (Optional but Recommended)

```bash
# Create .ssh directory
mkdir -p ~/.ssh
chmod 700 ~/.ssh

# Copy root's authorized_keys (if you used SSH keys)
sudo cp /root/.ssh/authorized_keys ~/.ssh/
sudo chown washverse-bot:washverse-bot ~/.ssh/authorized_keys
chmod 600 ~/.ssh/authorized_keys
```

### Step 5: Install Python 3.10+

```bash
# Check if Python 3 is installed
python3 --version

# Ubuntu 22.04+ comes with Python 3.10+, but let's make sure
# Install Python and essential tools
sudo apt install -y python3 python3-pip python3-venv python3-dev

# Verify installation
python3 --version  # Should show 3.10 or higher
pip3 --version
```

### Step 6: Configure Firewall (UFW)

```bash
# Enable firewall
sudo ufw enable

# Allow SSH (important - do this first!)
sudo ufw allow 22/tcp

# Allow HTTP/HTTPS (if you plan to add a web interface later)
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp

# Check firewall status
sudo ufw status
```

**Note:** Discord bots don't need any incoming ports - they connect outbound to Discord's servers.

---

## Bot Installation

### Step 1: Upload Bot Files to Droplet

**Option A: Using SCP (from your local machine)**

```bash
# From your local machine (macOS/Linux)
scp -r "/Users/braydenkozak/WashVerse Bot"/* washverse-bot@YOUR_DROPLET_IP:~/washverse-bot/

# Example:
# scp -r "/Users/braydenkozak/WashVerse Bot"/* washverse-bot@157.230.123.45:~/washverse-bot/
```

**Option B: Using Git (if you have a repository)**

```bash
# On the droplet
cd ~
git clone https://github.com/yourusername/washverse-bot.git
cd washverse-bot
```

**Option C: Using SFTP Client (FileZilla, WinSCP, etc.)**

1. Download [FileZilla](https://filezilla-project.org/) or [WinSCP](https://winscp.net/)
2. Connect using:
   - **Host**: Your droplet IP
   - **Username**: `washverse-bot` (or `root`)
   - **Password**: Your password (or use SSH key)
   - **Port**: 22
3. Upload all bot files to `~/washverse-bot/`

**Option D: Using DigitalOcean Spaces + wget (for large files)**

1. Upload files to DigitalOcean Spaces (object storage)
2. Download on droplet:
```bash
wget https://your-space-url.com/bot-files.zip
unzip bot-files.zip
```

### Step 2: Navigate to Bot Directory

```bash
cd ~/washverse-bot
ls -la  # Verify files are there
```

### Step 3: Create Virtual Environment

```bash
# Create virtual environment
python3 -m venv venv

# Activate virtual environment
source venv/bin/activate

# You should see (venv) in your prompt
```

### Step 4: Install Dependencies

```bash
# Make sure you're in the virtual environment
source venv/bin/activate

# Upgrade pip
pip install --upgrade pip

# Install bot dependencies
pip install -r requirements.txt
```

### Step 5: Create Environment File

```bash
# Copy the example file
cp env.example .env

# Edit the .env file
nano .env
# or
vim .env
```

**Fill in all required values** (see `env.example` for reference):
```env
DISCORD_BOT_TOKEN=your_bot_token_here
ROBLOX_GROUP_ID=your_group_id
VERIFICATION_CHANNEL_ID=your_channel_id
VERIFIED_ROLE_ID=your_role_id
RANK_ROLE_MAPPING={"1": "role_id1,role_id2", "2": "role_id3"}
# ... (all other variables)
```

**Save and exit:**
- Nano: `Ctrl+X`, then `Y`, then `Enter`
- Vim: Press `Esc`, type `:wq`, press `Enter`

**Secure the .env file:**
```bash
chmod 600 .env  # Only owner can read/write
```

### Step 6: Test the Bot

```bash
# Make sure you're in the virtual environment
source venv/bin/activate

# Test run (will stop when you press Ctrl+C)
python3 bot.py
```

**If you see:**
```
william.fromwashverse#5204 has connected to Discord!
Bot is in X guild(s)
```

**Congratulations!** Your bot is working! Press `Ctrl+C` to stop it.

---

## Running the Bot

### Option 1: Using systemd (Recommended)

systemd is the standard service manager on Ubuntu and will automatically:
- Start the bot on system boot
- Restart the bot if it crashes
- Manage logs
- Run in the background

**Step 1: Create systemd service file**

```bash
sudo nano /etc/systemd/system/washverse-bot.service
```

**Step 2: Add the following content:**

```ini
[Unit]
Description=William from WashVerse Discord Bot
After=network.target

[Service]
Type=simple
User=washverse-bot
WorkingDirectory=/home/washverse-bot/washverse-bot
Environment="PATH=/home/washverse-bot/washverse-bot/venv/bin"
ExecStart=/home/washverse-bot/washverse-bot/venv/bin/python3 /home/washverse-bot/washverse-bot/bot.py
Restart=always
RestartSec=10
StandardOutput=append:/home/washverse-bot/washverse-bot/bot.log
StandardError=append:/home/washverse-bot/washverse-bot/bot.log

[Install]
WantedBy=multi-user.target
```

**Important:** 
- Update paths if your bot is in a different location
- Make sure the `User` matches your bot user (`washverse-bot`)

**Step 3: Reload systemd and start the bot**

```bash
# Reload systemd to recognize the new service
sudo systemctl daemon-reload

# Enable the bot to start on boot
sudo systemctl enable washverse-bot

# Start the bot
sudo systemctl start washverse-bot

# Check status
sudo systemctl status washverse-bot
```

**You should see:**
```
● washverse-bot.service - William from WashVerse Discord Bot
     Loaded: loaded (/etc/systemd/system/washverse-bot.service; enabled; vendor preset: enabled)
     Active: active (running) since ...
```

**Useful systemd commands:**
```bash
# Start bot
sudo systemctl start washverse-bot

# Stop bot
sudo systemctl stop washverse-bot

# Restart bot
sudo systemctl restart washverse-bot

# Check status
sudo systemctl status washverse-bot

# View logs (real-time)
sudo journalctl -u washverse-bot -f

# View last 100 lines
sudo journalctl -u washverse-bot -n 100

# View logs since today
sudo journalctl -u washverse-bot --since today
```

### Option 2: Using the Provided Scripts

The bot comes with `start.sh`, `stop.sh`, and `status.sh` scripts:

```bash
# Make scripts executable
chmod +x start.sh stop.sh status.sh

# Start the bot
./start.sh

# Check status
./status.sh

# Stop the bot
./stop.sh
```

**Note:** These scripts work, but systemd is more robust for production use.

---

## Keeping the Bot Running

### Automatic Restart on Failure

**systemd** (already configured):
- `Restart=always` ensures the bot restarts on failure
- `RestartSec=10` waits 10 seconds before restarting

### Starting on System Boot

**systemd:**
```bash
# Already enabled with: sudo systemctl enable washverse-bot
# Verify it's enabled:
sudo systemctl is-enabled washverse-bot
# Should output: enabled
```

### DigitalOcean Droplet Auto-Start

DigitalOcean droplets automatically start on boot by default. If your droplet is stopped and restarted, the bot will automatically start thanks to systemd.

---

## Monitoring & Maintenance

### Viewing Logs

**systemd logs:**
```bash
# Real-time logs
sudo journalctl -u washverse-bot -f

# Last 100 lines
sudo journalctl -u washverse-bot -n 100

# Logs since today
sudo journalctl -u washverse-bot --since today

# Logs from specific date
sudo journalctl -u washverse-bot --since "2024-01-01" --until "2024-01-02"
```

**Direct log file:**
```bash
tail -f ~/washverse-bot/bot.log
```

**DigitalOcean Monitoring:**
- DigitalOcean provides free monitoring in the dashboard
- View CPU, memory, disk usage, and network stats
- Set up alerts for high resource usage

### Updating the Bot

```bash
# Stop the bot
sudo systemctl stop washverse-bot

# Navigate to bot directory
cd ~/washverse-bot

# Pull latest changes (if using git)
git pull

# Activate virtual environment
source venv/bin/activate

# Update dependencies (if requirements.txt changed)
pip install -r requirements.txt --upgrade

# Start the bot
sudo systemctl start washverse-bot

# Check status
sudo systemctl status washverse-bot
```

### Backup Database

**Manual backup:**
```bash
# Create backups directory
mkdir -p ~/washverse-bot/backups

# Create backup
cp ~/washverse-bot/bot_data.db ~/washverse-bot/backups/bot_data_$(date +%Y%m%d_%H%M%S).db
```

**Automatic daily backups with cron:**
```bash
# Edit crontab
crontab -e

# Add this line (runs daily at 2 AM):
0 2 * * * cp /home/washverse-bot/washverse-bot/bot_data.db /home/washverse-bot/washverse-bot/backups/bot_data_$(date +\%Y\%m\%d).db

# Save and exit
```

**DigitalOcean Snapshots:**
- DigitalOcean allows you to create snapshots of your entire droplet
- Go to your droplet → Snapshots → Take Snapshot
- Cost: $0.05/GB/month
- Great for full system backups

**DigitalOcean Spaces Backup (Recommended):**
1. Create a DigitalOcean Space (object storage)
2. Install `s3cmd` or use `rclone`
3. Set up automated backups to Spaces:

```bash
# Install s3cmd
sudo apt install s3cmd

# Configure (follow prompts)
s3cmd --configure

# Backup script
#!/bin/bash
BACKUP_FILE="bot_data_$(date +%Y%m%d_%H%M%S).db"
cp ~/washverse-bot/bot_data.db ~/backups/$BACKUP_FILE
s3cmd put ~/backups/$BACKUP_FILE s3://your-space-name/backups/
```

### Resource Monitoring

**On the server:**
```bash
# Check CPU and memory usage
htop
# or
top

# Check disk space
df -h

# Check bot process
ps aux | grep bot.py

# Check system resources
free -h  # Memory
df -h    # Disk space
```

**DigitalOcean Dashboard:**
- Go to your droplet in the DigitalOcean dashboard
- View real-time graphs for:
  - CPU usage
  - Memory usage
  - Disk I/O
  - Network traffic
- Set up alerts for high usage

---

## Troubleshooting

### Bot Won't Start

1. **Check systemd logs:**
   ```bash
   sudo journalctl -u washverse-bot -n 50
   ```

2. **Check if Python is correct version:**
   ```bash
   python3 --version  # Should be 3.10+
   ```

3. **Verify .env file exists and is configured:**
   ```bash
   ls -la ~/washverse-bot/.env
   cat ~/washverse-bot/.env | grep -v "TOKEN\|KEY"  # Check config (hides sensitive data)
   ```

4. **Test manually:**
   ```bash
   cd ~/washverse-bot
   source venv/bin/activate
   python3 bot.py
   ```

5. **Check file permissions:**
   ```bash
   sudo chown -R washverse-bot:washverse-bot ~/washverse-bot
   chmod 600 ~/washverse-bot/.env
   ```

### Bot Keeps Crashing

1. **Check error logs:**
   ```bash
   sudo journalctl -u washverse-bot -n 100 | grep -i error
   ```

2. **Check server resources:**
   ```bash
   free -h  # Check memory
   df -h     # Check disk space
   htop      # Check CPU usage
   ```

3. **Verify all API keys are correct** in `.env`

4. **Check Discord API status:** https://discordstatus.com/

5. **Review rate limits** - your bot might be hitting Discord rate limits

### Permission Errors

```bash
# Fix file permissions
sudo chown -R washverse-bot:washverse-bot ~/washverse-bot
chmod +x ~/washverse-bot/*.sh
chmod 600 ~/washverse-bot/.env
```

### Database Locked Errors

```bash
# Stop the bot first
sudo systemctl stop washverse-bot

# Check for lock files
ls -la ~/washverse-bot/*.db-*

# Remove lock files if found (be careful - only if bot is stopped!)
# rm ~/washverse-bot/*.db-*

# Restart bot
sudo systemctl start washverse-bot
```

### Can't Connect to Server

1. **Check if droplet is running:**
   - Go to DigitalOcean dashboard
   - Check droplet status

2. **Check firewall:**
   ```bash
   sudo ufw status
   ```

3. **Test SSH connection:**
   ```bash
   ssh washverse-bot@YOUR_DROPLET_IP
   ```

4. **Check if bot can reach Discord:**
   ```bash
   curl https://discord.com/api/v10/gateway
   ```

### High Resource Usage

If your bot is using too much CPU or memory:

1. **Check what's using resources:**
   ```bash
   htop
   ```

2. **Consider upgrading your droplet:**
   - Go to DigitalOcean dashboard
   - Click "Resize" on your droplet
   - Choose a larger plan

3. **Optimize your bot code** (if applicable)

---

## DigitalOcean-Specific Tips

### 1. Enable Monitoring

1. Go to your droplet in DigitalOcean dashboard
2. Click **"Monitoring"** tab
3. Enable **"Monitoring"** (free)
4. Set up alerts for:
   - High CPU usage (>80%)
   - High memory usage (>80%)
   - Disk space (<20% free)

### 2. Enable Backups

1. Go to your droplet
2. Click **"Backups"** tab
3. Enable **"Backups"** ($1/month)
4. Backups run daily at a time you choose
5. Keep 7 days of backups

### 3. Use DigitalOcean Spaces for File Storage

If you need to store large files (transcripts, logs, etc.):

1. Create a Space in DigitalOcean
2. Use `s3cmd` or `rclone` to sync files
3. Much cheaper than droplet storage for large files

### 4. Set Up Alerts

1. Go to **"Monitoring"** → **"Alerts"**
2. Create alerts for:
   - High CPU usage
   - High memory usage
   - Disk space warnings
   - Droplet down

### 5. Use Tags for Organization

Tag your droplets for easy organization:
- `discord-bot`
- `washverse`
- `production` or `development`

### 6. Cost Optimization

- **Use the smallest droplet** that works for your bot ($6/month)
- **Enable monitoring** (free) to track usage
- **Use Spaces** for large file storage instead of droplet storage
- **Take snapshots** before major changes (one-time cost)
- **Delete unused resources** to avoid charges

### 7. Security Best Practices

1. **Use SSH keys** instead of passwords
2. **Disable root login** (after setting up a user):
   ```bash
   sudo nano /etc/ssh/sshd_config
   # Set: PermitRootLogin no
   sudo systemctl restart sshd
   ```
3. **Keep system updated:**
   ```bash
   sudo apt update && sudo apt upgrade -y
   ```
4. **Use firewall (UFW)** - already configured above
5. **Regular backups** - enable DigitalOcean backups

### 8. Scaling Up

If you need more resources:

1. **Resize droplet:**
   - Go to droplet → **"Resize"**
   - Choose larger plan
   - Droplet will reboot (bot will auto-restart with systemd)

2. **Add more droplets** for load balancing (advanced)

3. **Use DigitalOcean App Platform** for easier scaling (more expensive)

---

## Quick Reference

### Essential Commands

```bash
# Start bot
sudo systemctl start washverse-bot

# Stop bot
sudo systemctl stop washverse-bot

# Restart bot
sudo systemctl restart washverse-bot

# Check status
sudo systemctl status washverse-bot

# View logs (real-time)
sudo journalctl -u washverse-bot -f

# View last 100 lines
sudo journalctl -u washverse-bot -n 100
```

### File Locations

- Bot directory: `/home/washverse-bot/washverse-bot/`
- Logs: `/home/washverse-bot/washverse-bot/bot.log` or `sudo journalctl -u washverse-bot`
- Database: `/home/washverse-bot/washverse-bot/bot_data.db`
- Config: `/home/washverse-bot/washverse-bot/.env`
- Service file: `/etc/systemd/system/washverse-bot.service`

### DigitalOcean Dashboard

- **Droplets**: View and manage your server
- **Monitoring**: View resource usage graphs
- **Networking**: Configure firewall, load balancers
- **Backups**: Manage snapshots and backups
- **Billing**: View usage and costs

---

## Getting Help

### DigitalOcean Resources

- **Documentation**: [docs.digitalocean.com](https://docs.digitalocean.com)
- **Community**: [digitalocean.com/community](https://www.digitalocean.com/community)
- **Support**: Available in dashboard (depends on your plan)

### Bot-Specific Issues

1. Check the logs first: `sudo journalctl -u washverse-bot -n 100`
2. Verify all configuration in `.env`
3. Test the bot manually: `python3 bot.py`
4. Check Discord API status: https://discordstatus.com/

---

## Cost Breakdown

**Monthly Costs:**
- **Droplet (Basic)**: $6/month
- **Backups**: $1/month (optional but recommended)
- **Monitoring**: Free
- **Total**: ~$7/month

**One-Time Costs:**
- **Snapshots**: $0.05/GB/month (if you create snapshots)

**Free Credits:**
- New users get **$200 free credit** (60 days)
- That's enough for **33 months** of the basic plan!

---

**Congratulations! Your bot is now hosted on DigitalOcean! 🚀**

For questions or issues, check the logs first, then refer to DigitalOcean's excellent documentation.
