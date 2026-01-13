#!/bin/bash

# William from WashVerse Bot - Stop Script

BOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_FILE="$BOT_DIR/bot.pid"

cd "$BOT_DIR"

if [ ! -f "$PID_FILE" ]; then
    echo "❌ PID file not found. Bot may not be running."
    exit 1
fi

PID=$(cat "$PID_FILE")

if ! ps -p "$PID" > /dev/null 2>&1; then
    echo "❌ Bot process (PID: $PID) is not running"
    rm -f "$PID_FILE"
    exit 1
fi

echo "🛑 Stopping William from WashVerse Bot (PID: $PID)..."

# Try graceful shutdown first
kill "$PID" 2>/dev/null

# Wait a bit for graceful shutdown
sleep 2

# Check if still running
if ps -p "$PID" > /dev/null 2>&1; then
    echo "⚠️  Bot didn't stop gracefully, force killing..."
    kill -9 "$PID" 2>/dev/null
    sleep 1
fi

# Verify it's stopped
if ps -p "$PID" > /dev/null 2>&1; then
    echo "❌ Failed to stop bot"
    exit 1
else
    echo "✅ Bot stopped successfully"
    rm -f "$PID_FILE"
fi
