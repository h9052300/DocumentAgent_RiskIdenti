"""
文檔審核系統 - FastAPI 後端服務 (雙功能最終整合版)
"""
import os
import sys
import json
import uuid
import shutil
import traceback
from datetime import datetime
from typing import Optional, Dict, Any, List
from pathlib import Path

# 引入 Request 進行底層操作
from fastapi import FastAPI, File, UploadFile, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv

# 加載 .env
load_dotenv()
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

# 導入模組
from invoice_verification import InvoiceExtractionSystem, Invoice
from invoice_validation_agents import InvoiceValidationSystem
from contract_agents import ContractAuditSystem

# ==================== 全局快取 ====================
CONTRACT_CACHE: Dict[str, Any] = {}

# ==================== 初始化 ====================
app = FastAPI(title="Document Agent Backend")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

print("\n" + "="*50)
print("🚀 初始化系統 (最終版 - Full Fix)...")
print("="*50)

# 初始化 Agents
try:
    extraction_system = InvoiceExtractionSystem(
        api_key="ollama", base_url="http://localhost:11434/v1", model_name="qwen3-vl:8b"
    )
    print("✅ 發票 OCR 就緒")
except: extraction_system = None

try:
    validation_system = InvoiceValidationSystem(
        api_key="ollama", base_url="http://localhost:11434/v1", model_name="qwen3:32b"
    )
    print("✅ 發票 Logic 就緒")
except: validation_system = None

try:
    contract_system = ContractAuditSystem(
        api_key="ollama", base_url="http://localhost:11434/v1", mineru_url="[http://192.168.204.34:8666/file_parse](http://192.168.204.34:8666/file_parse)"
    )
    print("✅ 合同 MinerU+Logic 就緒")
except: contract_system = None

print("="*50 + "\n")

# ==================== 工具: 自動轉駝峰 ====================
def to_camel_case(snake_str: str) -> str:
    components = snake_str.split('_')
    return components[0] + ''.join(x.title() for x in components[1:])

def convert_to_frontend_format(data: Dict) -> Dict:
    """將後端資料轉為前端喜歡的格式 (CamelCase + Aliasing)"""
    new_data = {}
    for key, value in data.items():
        # 1. 保留原本的 snake_case
        new_data[key] = value
        # 2. 增加 camelCase
        if isinstance(key, str) and "_" in key:
            new_data[to_camel_case(key)] = value
            
    # 特殊處理 risks
    if "risks" in data:
        new_risks = []
        for r in data["risks"]:
            item = r.copy()
            # 補齊所有可能的欄位名
            item["riskLevel"] = item.get("risk_level")
            item["severity"] = item.get("risk_level")
            item["level"] = item.get("risk_level")
            
            item["title"] = item.get("clause")
            item["name"] = item.get("clause")
            
            item["content"] = item.get("description")
            item["detail"] = item.get("description")
            
            new_risks.append(item)
        new_data["risks"] = new_risks
        
    return new_data

# ==================== 數據模型 ====================
class InvoiceValidationRequest(BaseModel):
    invoice_id: str
    invoice_data: Dict[str, Any]

# ==================== 核心邏輯 (合約) ====================

async def process_contract(file: UploadFile):
    """處理合同上傳與審查"""
    try:
        print(f"📄 收到合同: {file.filename}")
        file_path = UPLOAD_DIR / f"{uuid.uuid4()}{os.path.splitext(file.filename)[1]}"
        with open(file_path, "wb") as buffer: shutil.copyfileobj(file.file, buffer)
        if not contract_system: raise HTTPException(500, "合同系統未初始化")

        print("🧠 開始審查 (MinerU + AI)...")
        report = contract_system.audit(str(file_path))
        
        c_id = str(uuid.uuid4())
        
        # 1. 原始資料
        risks_list = [risk.model_dump() for risk in report.risks]
        raw_data = {
            "contract_id": c_id,
            "filename": file.filename,
            "is_parsed": True,
            "status": "completed",
            "overall_score": report.overall_score,
            "summary": report.summary,
            "risks": risks_list,
        }
        
        # 2. 轉換為前端格式
        final_data = convert_to_frontend_format(raw_data)
        
        # 3. 結構嵌套 (兼容 data.report)
        final_data["report"] = final_data.copy()
        
        CONTRACT_CACHE[c_id] = final_data
        print(f"💾 結果已存入快取 ID: {c_id}")
        return {"success": True, "message": "審查完成", "data": final_data}
        
    except Exception as e:
        print(f"❌ 錯誤: {e}")
        return {"success": False, "message": str(e), "data": None}

# ==================== API 路由 ====================

@app.post("/api/invoice/upload")
async def upload_invoice(file: UploadFile = File(...)):
    try:
        file_path = UPLOAD_DIR / f"{uuid.uuid4()}{os.path.splitext(file.filename)[1]}"
        with open(file_path, "wb") as buffer: shutil.copyfileobj(file.file, buffer)
        if not extraction_system: raise Exception("發票系統未就緒")
        invoice = extraction_system.extract(str(file_path))
        return {"success": True, "message": "OK", "data": invoice.to_dict(), "invoice_id": str(uuid.uuid4())}
    except Exception as e: return {"success": False, "message": str(e)}

@app.post("/api/invoice/validate")
async def validate_invoice(request: InvoiceValidationRequest):
    try:
        if not validation_system: raise Exception("驗證系統未就緒")
        # ✅ 修正: 呼叫正確的方法名
        report = validation_system.validate_invoice(request.invoice_data)
        report_data = report.dict() if hasattr(report, "dict") else report
        return {"success": True, "message": "OK", "report": report_data}
    except Exception as e:
        print(f"❌ 發票驗證錯誤: {e}")
        return {"success": False, "message": str(e), "report": {"score": 0, "summary": "Error"}}

@app.post("/api/contract/overview")
async def route_overview(file: UploadFile = File(...)):
    return await process_contract(file)

@app.post("/api/contract/upload")
async def route_upload(file: UploadFile = File(...)):
    return await process_contract(file)

@app.post("/api/contract/audit")
async def route_audit(request: Request):
    try:
        # 萬能 ID 搜索
        c_id = None
        params = request.query_params
        c_id = params.get("contract_id") or params.get("id") or params.get("contractId")
        
        if not c_id:
            try:
                payload = await request.json()
                c_id = payload.get("contract_id") or payload.get("id") or payload.get("contractId")
                if not c_id and isinstance(payload.get("data"), dict):
                    c_id = payload["data"].get("contract_id")
            except: pass
        
        if not c_id:
            try:
                form = await request.form()
                c_id = form.get("contract_id") or form.get("id")
            except: pass

        if not c_id:
            if CONTRACT_CACHE:
                c_id = list(CONTRACT_CACHE.keys())[-1]
                print(f"🚑 Auto-ID: {c_id}")
            else:
                return {"success": False, "message": "No ID"}

        if c_id in CONTRACT_CACHE:
            print(f"✅ Hit Cache: {c_id}")
            cached_data = CONTRACT_CACHE[c_id]
            return {
                "success": True,
                "message": "審查成功",
                "data": cached_data,
                "report": cached_data["report"]
            }
        else:
            return {"success": False, "message": "Expired"}
            
    except Exception as e:
        print(f"❌ Contract Error: {e}")
        return {"success": False, "message": str(e)}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)