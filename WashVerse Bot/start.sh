#!/bin/bash

# William from WashVerse Bot - Startup Script

BOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BOT_FILE="$BOT_DIR/bot.py"
LOG_FILE="$BOT_DIR/bot.log"
PID_FILE="$BOT_DIR/bot.pid"

cd "$BOT_DIR"

# Check if bot is already running
if [ -f "$PID_FILE" ]; then
    PID=$(cat "$PID_FILE")
    if ps -p "$PID" > /dev/null 2>&1; then
        echo "❌ Bot is already running (PID: $PID)"
        echo "   To stop it, run: ./stop.sh"
        exit 1
    else
        # Remove stale PID file
        rm -f "$PID_FILE"
    fi
fi

# Check if Python 3 is available
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 is not installed or not in PATH"
    exit 1
fi

# Check if bot.py exists
if [ ! -f "$BOT_FILE" ]; then
    echo "❌ bot.py not found in $BOT_DIR"
    exit 1
fi

# Check if .env file exists
if [ ! -f "$BOT_DIR/.env" ]; then
    echo "❌ .env file not found!"
    echo "   Please create a .env file with your configuration"
    exit 1
fi

echo "🚀 Starting William from WashVerse Bot..."
echo "📁 Directory: $BOT_DIR"
echo "📝 Log file: $LOG_FILE"
echo ""

# Start the bot in the background (with -u for unbuffered output)
nohup python3 -u "$BOT_FILE" > "$LOG_FILE" 2>&1 &
BOT_PID=$!

# Save PID
echo $BOT_PID > "$PID_FILE"

# Wait a moment to check if it started successfully
sleep 2

# Check if process is still running
if ps -p "$BOT_PID" > /dev/null 2>&1; then
    echo "✅ Bot started successfully!"
    echo "   PID: $BOT_PID"
    echo "   Log: tail -f $LOG_FILE"
    echo ""
    echo "📋 Recent log output:"
    tail -10 "$LOG_FILE" 2>/dev/null || echo "   (No output yet)"
    echo ""
    echo "💡 To view live logs: tail -f $LOG_FILE"
    echo "💡 To stop the bot: ./stop.sh"
else
    echo "❌ Bot failed to start. Check the log file:"
    echo "   cat $LOG_FILE"
    rm -f "$PID_FILE"
    exit 1
fi
