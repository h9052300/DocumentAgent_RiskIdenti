import os
import re
import requests
import json
import pdfplumber
from typing import List, Any
from pydantic import BaseModel, Field
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage

# ==========================================
# 1. 定義審查報告結構
# ==========================================
class RiskItem(BaseModel):
    clause: str = Field(description="有風險的條款原文")
    risk_level: str = Field(description="風險等級: HIGH, MEDIUM, LOW")
    description: str = Field(description="風險說明")
    suggestion: str = Field(description="修改建議")

class ContractReviewReport(BaseModel):
    overall_score: int = Field(description="合約評分 0-100")
    summary: str = Field(description="整體審查總結")
    risks: List[RiskItem] = Field(default=[])

# ==========================================
# 2. 定義合同審查系統
# ==========================================
class ContractAuditSystem:
    def __init__(self, api_key: str = "ollama", base_url: str = None, mineru_url: str = None):
        self.llm_base_url = base_url or "http://localhost:11434/v1"
        self.llm_model = "qwen2.5:7b" # ✅ 鎖定 7B 模型，確保顯存安全
        
        # URL 清洗
        raw_url = mineru_url or os.getenv("MINERU_API_URL", "http://192.168.204.34:8666/file_parse")
        if "](" in raw_url: raw_url = raw_url.split("](")[1].split(")")[0]
        self.mineru_url = raw_url.replace("[", "").replace("]", "").strip()
        
        print(f"⚖️  Contract System 初始化: LLM={self.llm_model}")
        
        self.llm = ChatOpenAI(
            model=self.llm_model,
            api_key=api_key,
            base_url=self.llm_base_url,
            temperature=0.1,
            max_tokens=4000
        )

    def _release_ollama_memory(self):
        try:
            requests.post("http://localhost:11434/api/generate", 
                          json={"model": self.llm_model, "keep_alive": 0}, timeout=1)
        except: pass

    def _find_md_content_recursive(self, data: Any) -> str:
        if isinstance(data, dict):
            if "md_content" in data and isinstance(data["md_content"], str): return data["md_content"]
            if "content" in data and isinstance(data["content"], str): return data["content"]
            for value in data.values():
                if isinstance(value, (dict, list)):
                    found = self._find_md_content_recursive(value)
                    if found: return found
        elif isinstance(data, list):
            for item in data:
                found = self._find_md_content_recursive(item)
                if found: return found
        return ""

    def _parse_pdf_mineru(self, file_path: str) -> str:
        if not self.mineru_url.startswith("http"): raise ConnectionError("URL Error")
        print(f"🌐 傳送至 MinerU: {self.mineru_url}")
        try:
            filename = os.path.basename(file_path)
            with open(file_path, 'rb') as f:
                files = {'files': (filename, f, 'application/pdf')}
                response = requests.post(self.mineru_url, files=files, timeout=120)
            if response.status_code == 200:
                results = response.json()
                return self._find_md_content_recursive(results)
            raise ConnectionError(f"MinerU Error: {response.text}")
        except Exception as e:
            print(f"❌ MinerU 錯誤: {e}")
            raise e 

    def _clean_json_string(self, text: str) -> str:
        text = re.sub(r'^```json\s*', '', text, flags=re.MULTILINE)
        text = re.sub(r'^```\s*', '', text, flags=re.MULTILINE)
        text = re.sub(r'```$', '', text, flags=re.MULTILINE)
        match = re.search(r'\{.*\}', text, re.DOTALL)
        if match: text = match.group(0)
        return text.strip()

    def audit(self, file_path: str) -> ContractReviewReport:
        try:
            self._release_ollama_memory()
            contract_text = ""
            try:
                contract_text = self._parse_pdf_mineru(file_path)
            except:
                print("⚠️ 切換本地解析...")
                with pdfplumber.open(file_path) as pdf:
                    contract_text = "\n".join([p.extract_text() or "" for p in pdf.pages])

            if not contract_text or len(contract_text) < 10:
                return ContractReviewReport(overall_score=0, summary="無法讀取內容", risks=[])
            
            if len(contract_text) > 8000: contract_text = contract_text[:8000]

            print("🧠 AI 正在審查...")
            
            prompt = f"""
            你是一位嚴格的台灣的法務專家。請審查以下文件：
            {contract_text}
            
            請輸出 JSON (繁體中文)：
            {{
                "overall_score": 評分(0-100),
                "summary": "總結",
                "risks": [{{ "clause": "原文", "risk_level": "HIGH/MEDIUM/LOW", "description": "說明", "suggestion": "建議" }}]
            }}
            """
            
            response = self.llm.invoke([
                SystemMessage(content="JSON Output Only."),
                HumanMessage(content=prompt)
            ])
            
            content = self._clean_json_string(response.content)
            data = json.loads(content, strict=False)
            
            # 🔥🔥🔥 強制介入邏輯 (Rule-Based) 🔥🔥🔥
            # 包含繁體與簡體關鍵字
            keywords = [
                "解除勞動", "終止勞動", "辭退", "開除", "離職申請", 
                "解除劳动", "终止劳动", "辞退", "开除", "离职申请", "通知书"
            ]
            
            is_risky_doc = any(k in contract_text for k in keywords)
            
            if is_risky_doc:
                print(f"⚠️ 檢測到高風險關鍵字 (Hit)，啟動強制扣分！")
                
                # 1. 強制扣分
                if data.get("overall_score", 0) > 60:
                    data["overall_score"] = 50
                
                # 2. 強制修改總結
                warning_msg = "【嚴重警告】此文件涉及勞動合同解除，屬於極高風險文件。"
                if warning_msg not in data.get("summary", ""):
                    data["summary"] = warning_msg + "\n" + data.get("summary", "")
                
                # 3. 確保 risks 列表存在
                if "risks" not in data or not isinstance(data["risks"], list):
                    data["risks"] = []
                
                # 4. 強制插入一條 HIGH 風險
                has_high = any(r.get("risk_level") == "HIGH" for r in data["risks"])
                if not has_high:
                    data["risks"].insert(0, {
                        "clause": "解除勞動合同通知 (文件性質)",
                        "risk_level": "HIGH",
                        "description": "這是一份解除勞動關係的法律文件。若非員工自願或無重大過失，公司單方解除可能涉及違法解僱。",
                        "suggestion": "建議要求公司出具具體違規事證，並諮詢律師，切勿貿然簽署。"
                    })

            return ContractReviewReport(**data)
            
        except Exception as e:
            print(f"❌ 審查失敗: {e}")
            return ContractReviewReport(overall_score=0, summary=f"分析失敗: {str(e)}", risks=[])
        finally:
            self._release_ollama_memory()