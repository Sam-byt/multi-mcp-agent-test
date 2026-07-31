#!/bin/bash

# Start FastAPI Backend in background
echo "🚀 Starting FastAPI Backend on port 8000..."
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 &

# Wait for backend initialization
sleep 3

# Start Streamlit Frontend in foreground
echo "🌐 Starting Streamlit Frontend on port 8501..."
streamlit run frontend/app.py --server.port 8501 --server.address 0.0.0.0
