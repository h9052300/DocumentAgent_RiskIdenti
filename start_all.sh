#!/bin/bash

echo "🚀 正在啟動 DocumentAgent (對外開放版)..."

# 1. 檢查 Ollama
if ! pgrep -x "ollama" > /dev/null; then
    echo "⚠️ Ollama 未啟動，正在嘗試啟動..."
    nohup ollama serve > ollama.log 2>&1 &
    sleep 5
else
    echo "✅ Ollama 運作中"
fi

# 2. 啟動後端 (背景執行)
echo "🔥 啟動後端 API..."
cd backend
source doc_agent_env/bin/activate
nohup python -m uvicorn main:app --host 0.0.0.0 --port 8000 > backend.log 2>&1 &
BACKEND_PID=$!
echo "   PID: $BACKEND_PID"

# 3. 啟動前端 (關鍵修正！！！)
echo "🎨 啟動前端介面..."
cd ../frontend

# 🔥 原本是 npm run dev，改成下面這樣：
# -- --host 0.0.0.0 會強制 Vite 監聽所有網卡，允許 192.168... 連線
npm run dev -- --host 0.0.0.0

# 當前端關閉時 (Ctrl+C)，自動殺死後端
kill $BACKEND_PID
echo "👋 系統已關閉"