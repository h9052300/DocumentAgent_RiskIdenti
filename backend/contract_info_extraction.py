"""
合同信息提取模塊
用於從合同文本中提取關鍵信息：甲方、乙方、合同金額、履行期限等
"""

from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
import os


# ============================================
# 數據結構定義
# ============================================

class ContractOverview(BaseModel):
    """合同概覽信息"""
    model_config = ConfigDict(populate_by_name=True, extra='allow')

    # 基本信息
    contract_type: str = Field(default="", description="合同類型，如：勞動合同、買賣合同、服務合同等")
    contract_title: str = Field(default="", description="合同標題")

    # 主體信息
    party_a: str = Field(default="", description="甲方（公司/個人名稱）")
    party_a_type: str = Field(default="", description="甲方類型：公司/個人")
    party_a_details: str = Field(default="", description="甲方詳細信息（如統一社會信用代碼、地址等）")

    party_b: str = Field(default="", description="乙方（公司/個人名稱）")
    party_b_type: str = Field(default="", description="乙方類型：公司/個人")
    party_b_details: str = Field(default="", description="乙方詳細信息（如身份證號、地址等）")

    # 金額信息
    total_amount: str = Field(default="", description="合同總金額（如有）")
    amount_in_words: str = Field(default="", description="金額大寫")
    currency: str = Field(default="人民幣", description="幣種")

    # 時間信息
    effective_date: str = Field(default="", description="合同生效日期")
    expiry_date: str = Field(default="", description="合同到期日期")
    duration: str = Field(default="", description="合同期限/履行期限")
    signing_date: str = Field(default="", description="簽訂日期")

    # 其他關鍵信息
    key_terms: List[str] = Field(default_factory=list, description="關鍵條款摘要（如工資、違約責任等）")
    special_clauses: str = Field(default="", description="特殊條款說明")


# ============================================
# Prompt模板
# ============================================

CONTRACT_EXTRACTION_SYSTEM_PROMPT = """你是一個專業的合同信息提取助手。

你的任務是從合同文本中準確提取**主要合同**的關鍵信息，包括：
1. 合同類型和標題
2. 甲方、乙方的名稱和詳細信息
3. 合同金額（總金額、幣種）
4. 時間信息（生效日期、到期日期、履行期限）
5. 關鍵條款摘要（2-5條重要條款即可）

**重要提示：**
- 文檔可能包含多個表單或合同模板，請只提取**第一個主要合同**的信息
- 忽略其他附屬表單、通知書、意向書等
- 專注於提取合同的核心要素

**提取原則：**
- 必須從原文中精確提取，不要推測或編造
- 如果某項信息在原文中不存在，則保持為空字符串""
- 對於金額，要同時提取數字和大寫形式
- 對於日期，保持原文格式
- 甲方通常是用人單位/出賣方/服務提供方（如"AA公司"、公司名稱等）
- 乙方通常是員工/買受方/服務接受方（如員工姓名等）

**字段識別指南：**
- contract_type: 合同類型（如"勞動合同"、"解除勞動合同協議書"、"買賣合同"等）
- contract_title: 合同完整標題
- party_a: 甲方名稱（精確提取公司/個人名稱，如"AA公司"、"北京XX科技有限公司"）
- party_b: 乙方名稱（精確提取姓名或公司名）
- total_amount: 合同金額的數字部分（如"5000元"、"¥5000"）
- effective_date: 生效日期（如"2024年1月1日"）
- expiry_date: 到期/終止日期
- key_terms: 提取2-5條最重要的條款內容

**輸出要求：**
- 準確性優先於完整性
- 保持原文表述，不要改寫
- 只返回要求的字段，不要添加額外字段
"""

CONTRACT_EXTRACTION_USER_PROMPT = """請從以下合同文本中提取關鍵信息：

{text}

**重要提醒：**
1. 只提取以下字段：contract_type, contract_title, party_a, party_a_type, party_a_details, party_b, party_b_type, party_b_details, total_amount, amount_in_words, currency, effective_date, expiry_date, duration, signing_date, key_terms, special_clauses
2. 不要添加其他額外字段（如各種通知書、意向書的內容）
3. 如果文檔中沒有某個字段的信息，該字段留空即可
4. 專注於提取第一個主要合同的核心信息

請嚴格按照JSON格式返回提取結果。
"""


# ============================================
# 合同信息提取函數
# ============================================

def create_extraction_chain():
    """創建合同信息提取Chain"""

    # API配置
    api_key = os.getenv("OPENAI_API_KEY") or os.getenv("DASHSCOPE_API_KEY")
    base_url = os.getenv("OPENAI_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")

    if not api_key:
        raise ValueError("請設置 DASHSCOPE_API_KEY 或 OPENAI_API_KEY 環境變量")

    # 創建Prompt
    prompt = ChatPromptTemplate.from_messages([
        ("system", CONTRACT_EXTRACTION_SYSTEM_PROMPT),
        ("user", CONTRACT_EXTRACTION_USER_PROMPT)
    ])

    # 創建LLM
    llm = ChatOpenAI(
        model="qwen-plus",
        temperature=0,  # 信息提取需要確定性，溫度設為0
        max_tokens=4000,
        openai_api_key=api_key,
        openai_api_base=base_url
    )

    # 使用結構化輸出
    structured_llm = llm.with_structured_output(ContractOverview)

    # 創建Chain
    extraction_chain = prompt | structured_llm

    return extraction_chain


def extract_contract_info(text: str) -> ContractOverview:
    """
    從合同文本中提取關鍵信息

    Args:
        text: 合同文本內容

    Returns:
        ContractOverview: 提取的合同概覽信息
    """
    chain = create_extraction_chain()
    result = chain.invoke({"text": text})
    return result


def extract_contract_info_dict(text: str) -> dict:
    """
    從合同文本中提取關鍵信息（返回字典格式）

    Args:
        text: 合同文本內容

    Returns:
        dict: 提取的合同概覽信息
    """
    result = extract_contract_info(text)
    return result.model_dump()


# ============================================
# 測試代碼
# ============================================

if __name__ == "__main__":
    # 測試文本（使用更完整的勞動合同示例）
    test_contract = """
    勞動合同

    甲方：北京某某科技有限公司
    統一社會信用代碼：91110000XXXXXXXXXX
    地址：北京市海淀區中關村大街1號
    法定代表人：張總

    乙方：張三
    身份證號：110101199001011234
    住址：北京市朝陽區望京街道100號

    一、合同期限
    本合同自2024年1月1日起生效，至2027年12月31日止，期限為三年。
    乙方應於本合同簽訂後三日內到崗報到。

    二、工資待遇
    乙方月工資為人民幣伍仟元整（¥5,000），甲方應於每月15日前以銀行轉賬方式支付上月工資。

    三、違約責任
    如甲方未按時支付工資，應向乙方支付違約金。
    如乙方違約，應賠償甲方因此造成的實際經濟損失。

    四、其他
    本合同一式兩份，甲乙雙方各執一份。

    甲方（簽章）：北京某某科技有限公司
    乙方（簽字）：張三
    簽訂日期：2024年1月1日
    """

    print("="*80)
    print("測試合同信息提取")
    print("="*80)

    try:
        result = extract_contract_info(test_contract)

        print("\n【提取結果】")
        print("-"*80)
        print(f"合同類型: {result.contract_type}")
        print(f"合同標題: {result.contract_title}")
        print(f"\n甲方: {result.party_a}")
        print(f"甲方類型: {result.party_a_type}")
        print(f"甲方詳情: {result.party_a_details}")
        print(f"\n乙方: {result.party_b}")
        print(f"乙方類型: {result.party_b_type}")
        print(f"乙方詳情: {result.party_b_details}")
        print(f"\n合同金額: {result.total_amount}")
        print(f"金額大寫: {result.amount_in_words}")
        print(f"幣種: {result.currency}")
        print(f"\n生效日期: {result.effective_date}")
        print(f"到期日期: {result.expiry_date}")
        print(f"履行期限: {result.duration}")
        print(f"簽訂日期: {result.signing_date}")
        print(f"\n關鍵條款: {result.key_terms}")
        print(f"特殊條款: {result.special_clauses}")

        print("\n" + "="*80)
        print("✅ 測試成功！")
        print("="*80)

    except Exception as e:
        print(f"\n❌ 測試失敗: {e}")
        import traceback
        traceback.print_exc()
