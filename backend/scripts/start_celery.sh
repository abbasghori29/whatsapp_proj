#!/bin/bash

echo "🚀 Starting WhatsApp CRM Celery Services..."

# Function to handle cleanup on script exit
cleanup() {
    echo ""
    echo "🛑 Stopping Celery services..."
    kill $WORKER_PID $BEAT_PID 2>/dev/null
    echo "✅ Celery services stopped"
    exit 0
}

# Set up trap to cleanup on script exit
trap cleanup SIGINT SIGTERM

# Navigate to project root
cd "$(dirname "$0")/.." || exit 1

echo "📂 Working directory: $(pwd)"

# Start Celery Worker in background
echo "🔧 Starting Celery Worker..."
celery -A config.celery_config worker --loglevel=info &
WORKER_PID=$!

# Wait a moment for worker to start
sleep 3

# Start Celery Beat Scheduler in background
echo "⏰ Starting Celery Beat Scheduler..."
celery -A config.celery_config beat --loglevel=info &
BEAT_PID=$!

echo ""
echo "✅ Celery services started successfully!"
echo ""
echo "📋 Running Services:"
echo "   - Celery Worker (PID: $WORKER_PID): Processing background tasks"
echo "   - Celery Beat (PID: $BEAT_PID): Scheduling automatic attachment cleanup (daily at 2:00 AM)"
echo ""
echo "📊 Monitor tasks at: http://localhost:8000/api/attachments/cleanup/info"
echo "🔧 Press Ctrl+C to stop all services"
echo ""

# Wait for background processes
wait $WORKER_PID $BEAT_PID