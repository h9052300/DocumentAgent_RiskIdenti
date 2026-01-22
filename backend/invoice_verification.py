import os
import re
import json
import base64
from typing import List, Optional, Any

from pydantic import BaseModel, Field, field_validator
from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI
from dotenv import load_dotenv

load_dotenv()

# ==================== 0. 輔助工具 ====================
def clean_float(v: Any) -> float:
    """數值清洗"""
    if v is None: return 0.0
    if isinstance(v, (float, int)): return float(v)
    s = str(v).replace('¥', '').replace('元', '').replace(',', '').replace(' ', '')
    if '%' in s:
        try: return float(s.replace('%', '')) / 100
        except: return 0.0
    try: return float(s)
    except: return 0.0

def clean_string(v: Any) -> str:
    """字串清洗"""
    if v is None: return "" 
    return str(v).strip()

# ==================== 1. 數據模型 ====================

class LineItem(BaseModel):
    """發票明細"""
    row: str = Field(default="1")
    name: str = Field(default="未知商品")
    specification: str = Field(default="")
    unit: str = Field(default="")
    quantity: float = Field(default=0.0)
    unit_price: float = Field(default=0.0)
    amount: float = Field(default=0.0)
    tax_rate: float = Field(default=0.0)
    tax_amount: float = Field(default=0.0)

    @field_validator('quantity', 'unit_price', 'amount', 'tax_rate', 'tax_amount', mode='before')
    @classmethod
    def validate_numbers(cls, v):
        return clean_float(v)

    @field_validator('row', 'name', 'specification', 'unit', mode='before')
    @classmethod
    def validate_strings(cls, v):
        return clean_string(v)
        
    # 🔥 補上 dict 轉換方法 (LineItem 也可能被單獨呼叫)
    def to_dict(self):
        return self.model_dump()

class Invoice(BaseModel):
    """發票主表"""
    invoice_type: str = Field(default="未知發票類型")
    invoice_code: str = Field(default="")
    invoice_number: str = Field(default="")
    issue_date: str = Field(default="1970-01-01")
    check_code: str = Field(default="")

    purchaser_name: str = Field(default="")
    purchaser_tax_id: str = Field(default="")
    purchaser_address: str = Field(default="")
    purchaser_bank: str = Field(default="")
    seller_name: str = Field(default="")
    seller_tax_id: str = Field(default="")
    seller_address: str = Field(default="")
    seller_bank: str = Field(default="")

    total_amount: float = Field(default=0.0)
    total_tax: float = Field(default=0.0)
    total_amount_with_tax: float = Field(default=0.0)
    amount_in_words: str = Field(default="")

    line_items: List[LineItem] = Field(default_factory=list)
    verification_status: str = Field(default="pending")

    # validators...
    @field_validator(
        'invoice_type', 'invoice_code', 'invoice_number', 'check_code',
        'purchaser_name', 'purchaser_tax_id', 'purchaser_address', 'purchaser_bank',
        'seller_name', 'seller_tax_id', 'seller_address', 'seller_bank',
        'amount_in_words', mode='before'
    )
    @classmethod
    def handle_string_nulls(cls, v):
        return clean_string(v)

    @field_validator('total_amount', 'total_tax', 'total_amount_with_tax', mode='before')
    @classmethod
    def handle_float_nulls(cls, v):
        return clean_float(v)

    @field_validator('issue_date', mode='before')
    @classmethod
    def validate_date(cls, v):
        if not v: return "1970-01-01"
        s = str(v).replace("年", "-").replace("月", "-").replace("日", "").replace("/", "-")
        match = re.search(r'(\d{4})[-.](\d{1,2})[-.](\d{1,2})', s)
        if match:
            return f"{match.group(1)}-{match.group(2).zfill(2)}-{match.group(3).zfill(2)}"
        return "1970-01-01"

    # 🔥🔥🔥 關鍵修復：補上這個方法，解決 'no attribute to_dict' 錯誤 🔥🔥🔥
    def to_dict(self) -> dict:
        """轉換為字典 (相容舊代碼)"""
        # Pydantic v2 使用 model_dump()
        try:
            return self.model_dump()
        except AttributeError:
            # Pydantic v1 使用 dict()
            return self.dict()

# ==================== 2. 系統邏輯 ====================

class InvoiceExtractionSystem:
    def __init__(self, api_key="ollama", base_url="http://localhost:11434/v1", model_name="qwen3-vl:8b"):
        print(f"🔧 初始化強健型發票系統: {model_name}")
        self.llm = ChatOpenAI(
            model=model_name,
            api_key=api_key,
            base_url=base_url,
            temperature=0.01,
            max_tokens=2000
        )
        self.prompt = """請識別發票。嚴格只回傳 JSON。
{
  "invoice_type": "...",
  "invoice_number": "...",
  "issue_date": "YYYY-MM-DD",
  "purchaser_name": "...",
  "purchaser_tax_id": "...",
  "seller_name": "...",
  "seller_tax_id": "...",
  "total_amount": 0.0,
  "total_tax": 0.0,
  "total_amount_with_tax": 0.0,
  "line_items": [{"name": "...", "amount": 0.0}]
}
"""

    def extract_from_image(self, image_path: str) -> Invoice:
        return self.extract(image_path)

    def extract(self, image_path: str) -> Invoice:
        try:
            print(f"📷 讀取: {image_path}")
            with open(image_path, 'rb') as f:
                img_b64 = base64.b64encode(f.read()).decode()

            msg = HumanMessage(content=[
                {"type": "text", "text": self.prompt},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_b64}"}}
            ])

            print("⏳ AI 思考中...")
            res = self.llm.invoke([msg])
            text = res.content
            
            try:
                data = json.loads(text)
            except:
                match = re.search(r'```json\s*(.*?)\s*```', text, re.DOTALL)
                if match:
                    data = json.loads(match.group(1))
                else:
                    match = re.search(r'\{.*\}', text, re.DOTALL)
                    if match:
                        data = json.loads(match.group(0))
                    else:
                        raise ValueError("無法提取 JSON")

            invoice = Invoice.model_validate(data)
            print("✅ 識別成功")
            return invoice

        except Exception as e:
            print(f"❌ 識別崩潰 (救援模式): {e}")
            return Invoice(
                verification_status=f"系統錯誤: {str(e)[:50]}",
                invoice_number="ERROR"
            )

    def validate(self, invoice: Invoice):
        return {"status": "pass", "issues": []}