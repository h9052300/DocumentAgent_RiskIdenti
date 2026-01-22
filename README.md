# 📝 DocumentAgent - 智能文檔審核系統

![License](https://img.shields.io/badge/license-MIT-blue.svg)
![Python](https://img.shields.io/badge/backend-FastAPI-green.svg)
![React](https://img.shields.io/badge/frontend-React%20%7C%20Vite-blue.svg)
![AI](https://img.shields.io/badge/AI-Ollama%20%7C%20Qwen-purple.svg)

**DocumentAgent** 是一個本地化的智能文檔審查解決方案，結合了高精度 OCR (MinerU) 與大語言模型 (LLM)，旨在自動化處理**合約審查**與**發票驗證**工作流。本系統確保數據隱私，所有推論皆在本地 GPU 上執行。

## ✨ 核心功能

### 1. ⚖️ 智能合約審查 (Contract Audit)

- **高精度解析**：利用 MinerU 將 PDF 合約轉換為結構化 Markdown，保留排版資訊。
- **風險偵測**：自動識別潛在法律風險（如：單方解除勞動合同、賠償條款不對等）。
- **強制介入邏輯**：針對特定高風險關鍵字（如「辭退」、「解除勞動」）實施強制扣分與紅色警示。
- **審查報告**：生成包含風險等級 (High/Medium/Low)、問題描述及修改建議的 JSON 報告。

### 2. 🧾 發票自動驗證 (Invoice Verification)

- **OCR 識別**：支援增值稅專用發票與普通發票的關鍵欄位提取。
- **多重校驗 Agent**：
  - **完整性校驗**：檢查必填欄位（如稅號、開票人）是否缺失。
  - **格式校驗**：驗證發票代碼、號碼及日期格式。
  - **計算校驗**：自動核算「金額 + 稅額 = 價稅合計」及行項目總和。
  - **業務規則校驗**：檢查稅率是否符合標準（如 5%, 13%）。

## 🏗️ 系統架構 (Architecture)

* **Frontend (前端)**: React, Vite, TypeScript, Tailwind CSS, Radix UI
* **Backend (後端)**: Python, FastAPI, Uvicorn
* **OCR Engine**: MinerU (Magic-PDF) - 部署於 Docker 容器
* **LLM Engine**: Ollama (Local) - 運行 Qwen 2.5 / Qwen 3 模型
* **Orchestration**: LangChain

```mermaid
graph LR
    A[Frontend UI] -- API/Upload --> B(FastAPI Backend)
    B -- Request --> C{Processing Pipeline}
    C -- 1. Parse PDF --> D[MinerU Service]
    D -- Structured JSON --> C
    C -- 2. Analyze Text --> E[Ollama LLM]
    C -- 3. Validate Rules --> F[Rule Engine]
    E & F --> G[Final Report]
    G --> A
```



---

## 🚀 快速開始 (Quick Start)

### 1. 環境需求 (Prerequisites)
* **OS**: Ubuntu 22.04+ / Windows 11 (WSL2)
* **GPU**: NVIDIA RTX 3090/4090 (推薦 24GB VRAM 以運行 MinerU 與 LLM)
* **Driver**: NVIDIA Driver 580+ (需支援 CUDA 12.8)
* **Software**: Docker, Python 3.10+, Node.js 18+

### 2. 服務部署流程

#### 步驟 A: 啟動 OCR 服務 (MinerU)
請參考 `MinerU 本地化部署手冊` 啟動 Docker 容器：
```bash
# 確保 MinerU API 在 Port 8666 運行
curl http://localhost:8666/file_parse
```



#### 步驟 B: 啟動 LLM 服務 (Ollama)

Bash

```
# 下載所需模型
ollama pull qwen2.5:7b   # 用於合約審查
ollama pull qwen3-vl:8b  # 用於發票 OCR
ollama pull qwen3:32b    # 用於發票邏輯驗證 (可選)

# 啟動服務
ollama serve
```

#### 步驟 C: 啟動後端 (Backend)

Bash

```
cd backend

# 1. 建立虛擬環境
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 2. 安裝依賴
pip install -r requirements.txt

# 3. 配置環境變量 (.env)
cp .env.example .env
# 確保 .env 內容指向正確的本地服務:
# MINERU_API_URL=http://localhost:8666/file_parse
# OPENAI_BASE_URL=http://localhost:11434/v1

# 4. 啟動伺服器
python main.py
# Server running at [http://0.0.0.0:8000](http://0.0.0.0:8000)
```

#### 步驟 D: 啟動前端 (Frontend)

Bash

```
cd frontend

# 1. 安裝依賴
npm install

# 2. 啟動開發模式
npm run dev
# UI running at http://localhost:5173
```

------

## ⚙️ 設定檔說明 (.env)

位於 `backend/.env`：

Ini, TOML

```
# PDF 解析伺服器 (MinerU)
MINERU_API_URL=[http://192.168.204.34:8666/file_parse](http://192.168.204.34:8666/file_parse)

# AI 模型連線設定 (Ollama)
# 注意：必須保留 /v1 結尾以相容 OpenAI SDK
OPENAI_BASE_URL=http://localhost:11434/v1
OPENAI_API_KEY=ollama

# 指定使用的模型名稱
CONTRACT_AUDIT_MODEL=qwen2.5:7b
```

------

## 🔌 API 接口概覽

| **方法** | **端點**                 | **描述**                                 |
| -------- | ------------------------ | ---------------------------------------- |
| **POST** | `/api/contract/overview` | 上傳合約並觸發 MinerU 解析與 AI 初步審查 |
| **POST** | `/api/contract/audit`    | 根據合約 ID 獲取詳細風險報告             |
| **POST** | `/api/invoice/upload`    | 上傳發票圖片進行 OCR 識別                |
| **POST** | `/api/invoice/validate`  | 提交發票數據進行多 Agent 邏輯驗證        |

------

## 🔧 常見問題排除 (Troubleshooting)

**Q1: 前端顯示「白畫面」或無法讀取數據？**

- **原因**：Python 後端回傳 `snake_case` (如 `overall_score`)，但 React 前端預期 `camelCase` (如 `overallScore`)。
- **解法**：後端 `main.py` 已內建自動轉換器，請確保 API 回傳結構包含轉換後的駝峰欄位。

**Q2: MinerU 報錯 "Connection Refused"？**

- 檢查 Docker 容器是否存活：`docker ps`
- 檢查防火牆是否允許 8666 端口。

**Q3: LLM 回應速度過慢？**

- 請檢查顯存 (VRAM) 使用量 (`nvidia-smi`)。
- 若顯存不足，請在 `contract_agents.py` 中將模型降級為 `qwen2.5:7b` 或更小的量化版本。

**Q4: Error 804: forward compatibility...**

- **原因**：NVIDIA 驅動版本過舊，不支援容器內的 CUDA 12.8。

- **解法**：升級宿主機驅動至 **580+** 版本。
