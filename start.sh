#!/bin/bash

# LLM Council - Start script

echo "Starting LLM Council..."
echo ""

# Start backend
echo "Starting backend on http://localhost:8001..."
uv run python -m backend.main &
BACKEND_PID=$!

# Wait a bit for backend to start
sleep 2

# Start frontend
echo "Starting frontend on http://localhost:5173..."
cd frontend
# Vite v7+ requires Node.js 20.19+ (Node 18 will crash with crypto.hash errors).
# We prefer using nvm (if installed) to pick a compatible Node version automatically.
export NVM_DIR="$HOME/.nvm"
if [ -s "$NVM_DIR/nvm.sh" ]; then
  # shellcheck disable=SC1090
  . "$NVM_DIR/nvm.sh"

  # Prefer the exact version we know works well with Vite 7, if installed.
  if nvm ls 20.19.6 >/dev/null 2>&1; then
    nvm use 20.19.6 >/dev/null
  else
    # Fallback: use the current LTS line (iron = Node 20).
    nvm use --lts=iron >/dev/null
  fi
else
  echo ""
  echo "✗ Frontend failed to start: Node.js 20.19+ is required by Vite."
  echo "  Install nvm (recommended) or upgrade Node, then re-run ./start.sh"
  echo "  nvm install 20.19.6 && nvm use 20.19.6"
  echo ""
  # Clean up backend if we can't start the frontend.
  kill "$BACKEND_PID" 2>/dev/null
  exit 1
fi

npm run dev &
FRONTEND_PID=$!

echo ""
echo "✓ LLM Council is running!"
echo "  Backend:  http://localhost:8001"
echo "  Frontend: http://localhost:5173"
echo ""
echo "Press Ctrl+C to stop both servers"

# Wait for Ctrl+C
trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; exit" SIGINT SIGTERM
wait
