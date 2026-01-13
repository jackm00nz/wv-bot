#!/bin/bash

# William from WashVerse Bot - Status Script

BOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_FILE="$BOT_DIR/bot.pid"
LOG_FILE="$BOT_DIR/bot.log"

cd "$BOT_DIR"

echo "📊 William from WashVerse Bot - Status"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

if [ ! -f "$PID_FILE" ]; then
    echo "❌ Bot is NOT running (no PID file found)"
    exit 1
fi

PID=$(cat "$PID_FILE")

if ps -p "$PID" > /dev/null 2>&1; then
    echo "✅ Bot is RUNNING"
    echo "   PID: $PID"
    echo ""
    
    # Show process info
    echo "📋 Process Information:"
    ps -p "$PID" -o pid,etime,pcpu,pmem,command 2>/dev/null || echo "   (Unable to get process info)"
    echo ""
    
    # Show recent log output
    if [ -f "$LOG_FILE" ]; then
        echo "📝 Recent Log Output (last 15 lines):"
        echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        tail -15 "$LOG_FILE" 2>/dev/null || echo "   (No log output)"
    else
        echo "⚠️  Log file not found: $LOG_FILE"
    fi
else
    echo "❌ Bot is NOT running (PID file exists but process not found)"
    echo "   Removing stale PID file..."
    rm -f "$PID_FILE"
    exit 1
fi
