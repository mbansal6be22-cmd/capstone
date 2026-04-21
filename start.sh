#!/bin/bash

echo "🚀 Starting Expense Claim Validator..."

# Start FastAPI (NO --reload in Docker)
echo "📡 Starting FastAPI on port 8000..."
uvicorn app.main:app --host 0.0.0.0 --port 8000 &

FASTAPI_PID=$!

# Wait until FastAPI is ready
echo "⏳ Waiting for FastAPI to start..."
for i in {1..20}
do
    if curl -s http://localhost:8000/ > /dev/null; then
        echo "✅ FastAPI is running!"
        break
    fi
    sleep 2
done

# Fail if FastAPI didn't start
if ! curl -s http://localhost:8000/ > /dev/null; then
    echo "❌ FastAPI failed to start"
    exit 1
fi

# Start Streamlit
echo "🎨 Starting Streamlit on port 8501..."
streamlit run app.py \
    --server.port=8501 \
    --server.address=0.0.0.0 \
    --server.headless=true &

STREAMLIT_PID=$!

# Keep container alive and track both processes
wait $FASTAPI_PID $STREAMLIT_PID