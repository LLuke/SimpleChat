#!/bin/bash
# Convenience script to run integration tests using existing API server

set -e

APP_PORT=5000

echo "=== SimpleChat Integration Test Runner ==="
echo "App port: $APP_PORT"
echo ""

# Function to cleanup on exit
cleanup() {
    echo ""
    echo "[Cleanup] Stopping Flask app..."
    kill $APP_PID 2>/dev/null || true
    exit 0
}

trap cleanup EXIT INT TERM

# Start Flask app
echo "[1] Starting Flask app on port $APP_PORT..."
python -c "
import app
app.app.run(host='127.0.0.1', port=$APP_PORT, debug=False, use_reloader=False)
" &
APP_PID=$!
sleep 2

# Check if Flask is running
if ! kill -0 $APP_PID 2>/dev/null; then
    echo "ERROR: Flask app failed to start"
    exit 1
fi

echo "[2] Running integration tests..."
echo ""

# Run tests
python -m integration_tests.test_integration

TEST_RESULT=$?

echo ""
echo "=== Tests complete ==="

exit $TEST_RESULT
