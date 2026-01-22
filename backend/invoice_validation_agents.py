"""
基於真實數據的發票智能校驗系統
使用 LangChain 實現多 Agent 協作的發票校驗流程

適用於中國增值稅專用發票和普通發票
參考真實發票數據 (發票代碼: 3100153130, 發票號碼: 14641426)

校驗維度:
1. 完整性校驗 - 驗證必填字段是否完整
2. 格式校驗 - 驗證發票代碼、號碼、稅號等格式
3. 計算校驗 - 驗證金額、稅額計算是否正確
4. 業務規則校驗 - 驗證稅率、日期等業務邏輯
"""

import os
import json
import re
from typing import List, Dict, Any, Optional
from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI


# ==================== 數據模型 ====================

class ValidationLevel(str, Enum):
    """校驗級別"""
    ERROR = "error"      # 錯誤 - 必須修正
    WARNING = "warning"  # 警告 - 建議關注
    INFO = "info"        # 信息 - 僅供參考


class ValidationResult(BaseModel):
    """單個校驗結果"""
    agent_name: str = Field(..., description="執行校驗的 Agent 名稱")
    level: ValidationLevel = Field(..., description="校驗級別")
    category: str = Field(..., description="校驗類別")
    message: str = Field(..., description="校驗消息")
    field: Optional[str] = Field(None, description="相關字段")
    expected: Optional[Any] = Field(None, description="期望值")
    actual: Optional[Any] = Field(None, description="實際值")
    suggestion: Optional[str] = Field(None, description="修正建議")


class AgentValidationReport(BaseModel):
    """Agent 校驗報告"""
    agent_name: str = Field(..., description="Agent 名稱")
    execution_time: float = Field(..., description="執行時間(秒)")
    results: List[ValidationResult] = Field(default_factory=list, description="校驗結果列表")

    @property
    def error_count(self) -> int:
        return len([r for r in self.results if r.level == ValidationLevel.ERROR])

    @property
    def warning_count(self) -> int:
        return len([r for r in self.results if r.level == ValidationLevel.WARNING])

    @property
    def info_count(self) -> int:
        return len([r for r in self.results if r.level == ValidationLevel.INFO])


class FinalValidationReport(BaseModel):
    """最終校驗報告"""
    invoice_id: str = Field(..., description="發票標識")
    validation_time: str = Field(..., description="校驗時間")
    agent_reports: List[AgentValidationReport] = Field(default_factory=list, description="各 Agent 報告")
    overall_status: str = Field(..., description="總體狀態: PASSED/FAILED/WARNING")
    summary: str = Field(..., description="總結")

    @property
    def total_errors(self) -> int:
        return sum(r.error_count for r in self.agent_reports)

    @property
    def total_warnings(self) -> int:
        return sum(r.warning_count for r in self.agent_reports)

    @property
    def total_info(self) -> int:
        return sum(r.info_count for r in self.agent_reports)


# ==================== 校驗規則配置 ====================

# 中國增值稅專用發票必填字段 (13個核心字段)
REQUIRED_FIELDS_SPECIAL = {
    'invoice_type': '發票類型',
    'invoice_code': '發票代碼',
    'invoice_number': '發票號碼',
    'issue_date': '開票日期',
    'purchaser_name': '購買方名稱',
    'purchaser_tax_id': '購買方納稅人識別號',
    'seller_name': '銷售方名稱',
    'seller_tax_id': '銷售方納稅人識別號',
    'total_amount': '合計金額',
    'total_tax': '合計稅額',
    'total_amount_with_tax': '價稅合計',
    'payee': '收款人',
    'drawer': '開票人'
}

# 普通發票必填字段 (可選校驗碼)
REQUIRED_FIELDS_NORMAL = {
    **REQUIRED_FIELDS_SPECIAL,
    'check_code': '校驗碼'
}

# 建議字段
RECOMMENDED_FIELDS = {
    'purchaser_address': '購買方地址電話',
    'purchaser_bank': '購買方開戶行及賬號',
    'seller_address': '銷售方地址電話',
    'seller_bank': '銷售方開戶行及賬號',
    'line_items': '商品明細',
    'checker': '復核人'
}

# 中國增值稅標準稅率
VALID_TAX_RATES = [0.00, 0.01, 0.03, 0.05, 0.06, 0.09, 0.13]


# ==================== 工具函數 ====================

def validate_tax_id(tax_id: str) -> bool:
    """
    驗證納稅人識別號格式

    規則:
    - 企業: 15/18/20位數字或字母
    - 統一社會信用代碼: 18位
    """
    if not tax_id:
        return False

    # 去除空格和特殊字符
    tax_id = tax_id.strip()

    # 允許15/18/20位的數字或字母組合
    if len(tax_id) in [15, 18, 20]:
        return bool(re.match(r'^[A-Z0-9]+$', tax_id))

    return False


def validate_invoice_code(code: str) -> bool:
    """驗證發票代碼格式 (10位數字)"""
    if not code:
        return False
    return bool(re.match(r'^\d{10}$', code))


def validate_invoice_number(number: str) -> bool:
    """驗證發票號碼格式 (8位數字)"""
    if not number:
        return False
    return bool(re.match(r'^\d{8}$', number))


# ==================== 校驗 Agent ====================

class CompletenessValidationAgent:
    """完整性校驗 Agent - 驗證必填字段是否完整"""

    def __init__(self):
        self.name = "完整性校驗Agent"

    def validate(self, invoice_data: dict) -> AgentValidationReport:
        """驗證數據完整性"""
        import time

        start_time = time.time()
        results = []

        # 判斷發票類型
        invoice_type = invoice_data.get('invoice_type', '')
        is_special = '專用' in invoice_type

        # 選擇對應的必填字段
        required_fields = REQUIRED_FIELDS_SPECIAL if is_special else REQUIRED_FIELDS_NORMAL

        # 檢查必填字段
        missing_required = []
        for field, field_name in required_fields.items():
            value = invoice_data.get(field)

            # 特殊處理: 金額字段允許為0
            if field in ['total_amount', 'total_tax', 'total_amount_with_tax']:
                if value is None or value == '':
                    missing_required.append(field_name)
                    results.append(ValidationResult(
                        agent_name=self.name,
                        level=ValidationLevel.ERROR,
                        category="完整性校驗",
                        message=f"必填字段 [{field_name}] 缺失",
                        field=field,
                        suggestion=f"請補充{field_name}信息"
                    ))
            else:
                if not value or value == '':
                    missing_required.append(field_name)
                    results.append(ValidationResult(
                        agent_name=self.name,
                        level=ValidationLevel.ERROR,
                        category="完整性校驗",
                        message=f"必填字段 [{field_name}] 缺失",
                        field=field,
                        suggestion=f"請補充{field_name}信息"
                    ))

        # 檢查建議字段
        missing_recommended = []
        for field, field_name in RECOMMENDED_FIELDS.items():
            value = invoice_data.get(field)
            if not value or (isinstance(value, list) and len(value) == 0):
                missing_recommended.append(field_name)
                results.append(ValidationResult(
                    agent_name=self.name,
                    level=ValidationLevel.WARNING,
                    category="完整性校驗",
                    message=f"建議字段 [{field_name}] 缺失",
                    field=field,
                    suggestion=f"建議補充{field_name}以提高發票完整性"
                ))

        # 如果所有必填字段都存在
        if not missing_required:
            results.append(ValidationResult(
                agent_name=self.name,
                level=ValidationLevel.INFO,
                category="完整性校驗",
                message=f"所有 {len(required_fields)} 個必填字段完整",
                suggestion=f"{'專用發票' if is_special else '普通發票'}核心信息齊全"
            ))

        execution_time = time.time() - start_time
        return AgentValidationReport(
            agent_name=self.name,
            execution_time=execution_time,
            results=results
        )


class FormatValidationAgent:
    """格式校驗 Agent - 驗證發票格式是否正確"""

    def __init__(self):
        self.name = "格式校驗Agent"

    def validate(self, invoice_data: dict) -> AgentValidationReport:
        """驗證發票格式"""
        import time

        start_time = time.time()
        results = []

        # 1. 發票代碼格式校驗 (10位數字)
        invoice_code = invoice_data.get('invoice_code')
        if invoice_code:
            if validate_invoice_code(invoice_code):
                results.append(ValidationResult(
                    agent_name=self.name,
                    level=ValidationLevel.INFO,
                    category="格式校驗",
                    message="發票代碼格式正確",
                    field="invoice_code",
                    actual=invoice_code
                ))
            else:
                results.append(ValidationResult(
                    agent_name=self.name,
                    level=ValidationLevel.ERROR,
                    category="格式校驗",
                    message="發票代碼格式不正確",
                    field="invoice_code",
                    expected="10位數字 (如: 3100153130)",
                    actual=invoice_code,
                    suggestion="發票代碼應為10位純數字"
                ))

        # 2. 發票號碼格式校驗 (8位數字)
        invoice_number = invoice_data.get('invoice_number')
        if invoice_number:
            if validate_invoice_number(invoice_number):
                results.append(ValidationResult(
                    agent_name=self.name,
                    level=ValidationLevel.INFO,
                    category="格式校驗",
                    message="發票號碼格式正確",
                    field="invoice_number",
                    actual=invoice_number
                ))
            else:
                results.append(ValidationResult(
                    agent_name=self.name,
                    level=ValidationLevel.ERROR,
                    category="格式校驗",
                    message="發票號碼格式不正確",
                    field="invoice_number",
                    expected="8位數字 (如: 14641426)",
                    actual=invoice_number,
                    suggestion="發票號碼應為8位純數字"
                ))

        # 3. 購買方納稅人識別號校驗
        purchaser_tax_id = invoice_data.get('purchaser_tax_id')
        if purchaser_tax_id:
            if validate_tax_id(purchaser_tax_id):
                results.append(ValidationResult(
                    agent_name=self.name,
                    level=ValidationLevel.INFO,
                    category="格式校驗",
                    message="購買方納稅人識別號格式正確",
                    field="purchaser_tax_id"
                ))
            else:
                results.append(ValidationResult(
                    agent_name=self.name,
                    level=ValidationLevel.ERROR,
                    category="格式校驗",
                    message="購買方納稅人識別號格式不正確",
                    field="purchaser_tax_id",
                    expected="15/18/20位數字或字母",
                    actual=purchaser_tax_id,
                    suggestion="納稅人識別號應為15/18/20位的數字或字母組合"
                ))

        # 4. 銷售方納稅人識別號校驗
        seller_tax_id = invoice_data.get('seller_tax_id')
        if seller_tax_id:
            if validate_tax_id(seller_tax_id):
                results.append(ValidationResult(
                    agent_name=self.name,
                    level=ValidationLevel.INFO,
                    category="格式校驗",
                    message="銷售方納稅人識別號格式正確",
                    field="seller_tax_id"
                ))
            else:
                results.append(ValidationResult(
                    agent_name=self.name,
                    level=ValidationLevel.ERROR,
                    category="格式校驗",
                    message="銷售方納稅人識別號格式不正確",
                    field="seller_tax_id",
                    expected="15/18/20位數字或字母",
                    actual=seller_tax_id,
                    suggestion="納稅人識別號應為15/18/20位的數字或字母組合"
                ))

        # 5. 日期格式校驗 (應該已經被標準化為 YYYY-MM-DD)
        issue_date = invoice_data.get('issue_date')
        if issue_date:
            try:
                date_obj = datetime.strptime(issue_date, '%Y-%m-%d')

                # 檢查是否未來日期
                if date_obj > datetime.now():
                    results.append(ValidationResult(
                        agent_name=self.name,
                        level=ValidationLevel.WARNING,
                        category="格式校驗",
                        message="開票日期為未來日期",
                        field="issue_date",
                        actual=issue_date,
                        suggestion="請確認開票日期是否正確"
                    ))
                else:
                    results.append(ValidationResult(
                        agent_name=self.name,
                        level=ValidationLevel.INFO,
                        category="格式校驗",
                        message="開票日期格式正確",
                        field="issue_date"
                    ))
            except ValueError:
                results.append(ValidationResult(
                    agent_name=self.name,
                    level=ValidationLevel.ERROR,
                    category="格式校驗",
                    message="開票日期格式不正確",
                    field="issue_date",
                    expected="YYYY-MM-DD (如: 2016-06-02)",
                    actual=issue_date,
                    suggestion="日期應為標準格式: YYYY-MM-DD"
                ))

        execution_time = time.time() - start_time
        return AgentValidationReport(
            agent_name=self.name,
            execution_time=execution_time,
            results=results
        )


class CalculationValidationAgent:
    """計算校驗 Agent - 驗證金額、稅額計算是否正確"""

    def __init__(self):
        self.name = "計算校驗Agent"

    def validate(self, invoice_data: dict) -> AgentValidationReport:
        """驗證計算邏輯"""
        import time

        start_time = time.time()
        results = []

        total_amount = float(invoice_data.get('total_amount', 0))
        total_tax = float(invoice_data.get('total_tax', 0))
        total_with_tax = float(invoice_data.get('total_amount_with_tax', 0))

        # 1. 價稅合計驗證: 合計金額 + 合計稅額 = 價稅合計
        calculated_total = round(total_amount + total_tax, 2)
        diff = abs(calculated_total - total_with_tax)

        if diff > 0.02:  # 允許2分錢誤差
            results.append(ValidationResult(
                agent_name=self.name,
                level=ValidationLevel.ERROR,
                category="計算校驗",
                message="價稅合計計算不正確",
                field="total_amount_with_tax",
                expected=calculated_total,
                actual=total_with_tax,
                suggestion=f"合計金額 ({total_amount:.2f}) + 合計稅額 ({total_tax:.2f}) = {calculated_total:.2f}, 但價稅合計為 {total_with_tax:.2f}"
            ))
        else:
            results.append(ValidationResult(
                agent_name=self.name,
                level=ValidationLevel.INFO,
                category="計算校驗",
                message=f"價稅合計計算正確: {total_amount:.2f} + {total_tax:.2f} = {total_with_tax:.2f}",
                field="total_amount_with_tax"
            ))

        # 2. 行項目金額校驗
        line_items = invoice_data.get('line_items', [])
        if line_items and len(line_items) > 0:
            items_total_amount = sum(float(item.get('amount', 0)) for item in line_items)
            items_total_tax = sum(float(item.get('tax_amount', 0)) for item in line_items)

            # 金額合計校驗
            amount_diff = abs(round(items_total_amount, 2) - total_amount)
            if amount_diff > 0.02:
                results.append(ValidationResult(
                    agent_name=self.name,
                    level=ValidationLevel.WARNING,
                    category="計算校驗",
                    message="行項目金額合計與發票總金額不一致",
                    field="line_items",
                    expected=total_amount,
                    actual=round(items_total_amount, 2),
                    suggestion=f"行項目金額合計為 ¥{items_total_amount:.2f}, 但發票合計金額為 ¥{total_amount:.2f}"
                ))
            else:
                results.append(ValidationResult(
                    agent_name=self.name,
                    level=ValidationLevel.INFO,
                    category="計算校驗",
                    message=f"行項目金額合計正確: ¥{items_total_amount:.2f}",
                    field="line_items"
                ))

            # 稅額合計校驗
            tax_diff = abs(round(items_total_tax, 2) - total_tax)
            if tax_diff > 0.02:
                results.append(ValidationResult(
                    agent_name=self.name,
                    level=ValidationLevel.WARNING,
                    category="計算校驗",
                    message="行項目稅額合計與發票總稅額不一致",
                    field="line_items",
                    expected=total_tax,
                    actual=round(items_total_tax, 2),
                    suggestion=f"行項目稅額合計為 ¥{items_total_tax:.2f}, 但發票合計稅額為 ¥{total_tax:.2f}"
                ))
            else:
                results.append(ValidationResult(
                    agent_name=self.name,
                    level=ValidationLevel.INFO,
                    category="計算校驗",
                    message=f"行項目稅額合計正確: ¥{items_total_tax:.2f}",
                    field="line_items"
                ))

            # 3. 每個行項目的稅額計算校驗: 金額 × 稅率 = 稅額
            for idx, item in enumerate(line_items):
                amount = float(item.get('amount', 0))
                tax_rate = float(item.get('tax_rate', 0))
                tax_amount = float(item.get('tax_amount', 0))
                item_name = item.get('name', f'行項目{idx+1}')

                expected_tax = round(amount * tax_rate, 2)
                item_diff = abs(expected_tax - tax_amount)

                if tax_amount and item_diff > 0.02:
                    results.append(ValidationResult(
                        agent_name=self.name,
                        level=ValidationLevel.WARNING,
                        category="計算校驗",
                        message=f"【{item_name}】稅額計算可能有誤",
                        field=f"line_items[{idx}].tax_amount",
                        expected=expected_tax,
                        actual=tax_amount,
                        suggestion=f"金額 ({amount:.2f}) × 稅率 ({tax_rate*100:.0f}%) = {expected_tax:.2f}, 但實際稅額為 {tax_amount:.2f}"
                    ))

        execution_time = time.time() - start_time
        return AgentValidationReport(
            agent_name=self.name,
            execution_time=execution_time,
            results=results
        )


class BusinessRuleValidationAgent:
    """業務規則校驗 Agent - 驗證業務邏輯規則"""

    def __init__(self, llm: Optional[ChatOpenAI] = None):
        self.name = "業務規則校驗Agent"
        self.llm = llm

    def validate(self, invoice_data: dict) -> AgentValidationReport:
        """驗證業務規則"""
        import time

        start_time = time.time()
        results = []

        # 1. 稅率合規性校驗
        line_items = invoice_data.get('line_items', [])
        for idx, item in enumerate(line_items):
            tax_rate = float(item.get('tax_rate', 0))
            item_name = item.get('name', f'行項目{idx+1}')

            # 查找最接近的標準稅率
            closest_rate = min(VALID_TAX_RATES, key=lambda x: abs(x - tax_rate))
            rate_diff = abs(tax_rate - closest_rate)

            if rate_diff > 0.001:  # 允許0.1%的誤差
                results.append(ValidationResult(
                    agent_name=self.name,
                    level=ValidationLevel.WARNING,
                    category="業務規則校驗",
                    message=f"【{item_name}】稅率可能不符合規範",
                    field=f"line_items[{idx}].tax_rate",
                    expected=f"標準稅率: {', '.join(f'{r*100:.0f}%' for r in VALID_TAX_RATES)}",
                    actual=f"{tax_rate*100:.2f}%",
                    suggestion=f"中國增值稅標準稅率為: 0%, 1%, 3%, 5%, 6%, 9%, 13%"
                ))

        # 2. 發票類型與字段匹配校驗
        invoice_type = invoice_data.get('invoice_type', '')
        is_special = '專用' in invoice_type

        if is_special:
            # 專用發票必須有購買方稅號
            if not invoice_data.get('purchaser_tax_id'):
                results.append(ValidationResult(
                    agent_name=self.name,
                    level=ValidationLevel.ERROR,
                    category="業務規則校驗",
                    message="增值稅專用發票必須有購買方納稅人識別號",
                    field="purchaser_tax_id",
                    suggestion="專用發票要求購買方必須提供納稅人識別號"
                ))

            # 專用發票必須有三員(收款人、復核人、開票人)
            payee = invoice_data.get('payee')
            checker = invoice_data.get('checker')
            drawer = invoice_data.get('drawer')

            if not payee:
                results.append(ValidationResult(
                    agent_name=self.name,
                    level=ValidationLevel.ERROR,
                    category="業務規則校驗",
                    message="增值稅專用發票必須有收款人",
                    field="payee",
                    suggestion="請填寫收款人信息"
                ))

            if not drawer:
                results.append(ValidationResult(
                    agent_name=self.name,
                    level=ValidationLevel.ERROR,
                    category="業務規則校驗",
                    message="增值稅專用發票必須有開票人",
                    field="drawer",
                    suggestion="請填寫開票人信息"
                ))

        # 3. 金額合理性校驗
        total_with_tax = float(invoice_data.get('total_amount_with_tax', 0))

        if total_with_tax < 0:
            results.append(ValidationResult(
                agent_name=self.name,
                level=ValidationLevel.ERROR,
                category="業務規則校驗",
                message="發票金額不能為負數",
                field="total_amount_with_tax",
                actual=total_with_tax,
                suggestion="請檢查發票金額是否正確"
            ))
        elif total_with_tax > 10000000:  # 超過1000萬
            results.append(ValidationResult(
                agent_name=self.name,
                level=ValidationLevel.WARNING,
                category="業務規則校驗",
                message="發票金額異常大 (超過1000萬)",
                field="total_amount_with_tax",
                actual=f"¥{total_with_tax:,.2f}",
                suggestion="請確認大額發票是否正確"
            ))

        # 4. 如果有 LLM,使用 AI 進行深度業務規則校驗
        if self.llm:
            try:
                llm_results = self._validate_with_llm(invoice_data)
                results.extend(llm_results)
            except Exception as e:
                results.append(ValidationResult(
                    agent_name=self.name,
                    level=ValidationLevel.WARNING,
                    category="業務規則校驗",
                    message=f"AI 業務規則校驗執行出錯: {str(e)}",
                    suggestion="請手動檢查業務規則"
                ))

        # 如果沒有發現問題
        if not results:
            results.append(ValidationResult(
                agent_name=self.name,
                level=ValidationLevel.INFO,
                category="業務規則校驗",
                message="未發現明顯的業務邏輯問題"
            ))

        execution_time = time.time() - start_time
        return AgentValidationReport(
            agent_name=self.name,
            execution_time=execution_time,
            results=results
        )

    def _validate_with_llm(self, invoice_data: dict) -> List[ValidationResult]:
        """使用 LLM 進行智能業務規則校驗"""
        results = []

        prompt = f"""你是一個專業的中國增值稅發票審核專家。請分析以下發票數據,檢查是否存在業務邏輯問題:

發票數據:
{json.dumps(invoice_data, ensure_ascii=False, indent=2)}

請重點檢查:
1. 購買方和銷售方是否為同一主體(自己開票給自己)
2. 商品或服務描述是否清晰合理
3. 單價、數量、金額是否合理匹配
4. 是否存在明顯的數據異常

請以 JSON 格式返回校驗結果,格式如下:
{{
  "issues": [
    {{
      "level": "error|warning|info",
      "message": "問題描述",
      "field": "相關字段",
      "suggestion": "修正建議"
    }}
  ]
}}

如果沒有發現問題,返回空的 issues 數組。只返回 JSON,不要其他說明。
"""

        response = self.llm.invoke([
            SystemMessage(content="你是一個專業的發票審核專家,擅長髮現發票中的業務邏輯問題。"),
            HumanMessage(content=prompt)
        ])

        # 提取 JSON
        response_text = response.content
        json_match = re.search(r'\{.*\}', response_text, re.DOTALL)

        if json_match:
            llm_result = json.loads(json_match.group(0))
            issues = llm_result.get('issues', [])

            for issue in issues:
                level_str = issue.get('level', 'info').lower()
                level = ValidationLevel.ERROR if level_str == 'error' else \
                        ValidationLevel.WARNING if level_str == 'warning' else \
                        ValidationLevel.INFO

                results.append(ValidationResult(
                    agent_name=self.name,
                    level=level,
                    category="業務規則校驗",
                    message=issue.get('message', ''),
                    field=issue.get('field'),
                    suggestion=issue.get('suggestion')
                ))

        return results


# ==================== 協調 Agent ====================

class ValidationOrchestratorAgent:
    """校驗協調 Agent - 負責編排所有校驗流程"""

    def __init__(self, llm: Optional[ChatOpenAI] = None):
        self.llm = llm

        # 初始化所有校驗 Agent (按順序執行)
        self.agents = [
            CompletenessValidationAgent(),       # 1. 先檢查完整性
            FormatValidationAgent(),             # 2. 再檢查格式
            CalculationValidationAgent(),        # 3. 然後檢查計算
            BusinessRuleValidationAgent(llm),    # 4. 最後檢查業務規則
        ]

    def orchestrate(self, invoice_data: dict) -> FinalValidationReport:
        """編排執行所有校驗"""
        print("\n" + "="*60)
        print("開始發票校驗流程")
        print("="*60)

        agent_reports = []

        # 依次執行各個 Agent
        for agent in self.agents:
            print(f"\n>>> 執行 {agent.name}...")
            report = agent.validate(invoice_data)
            agent_reports.append(report)

            # 輸出簡要結果
            print(f"    ✓ 完成 (耗時: {report.execution_time:.2f}秒)")
            print(f"    - 錯誤: {report.error_count}, 警告: {report.warning_count}, 信息: {report.info_count}")

        # 生成最終報告
        total_errors = sum(r.error_count for r in agent_reports)
        total_warnings = sum(r.warning_count for r in agent_reports)

        # 確定總體狀態
        if total_errors > 0:
            overall_status = "FAILED"
            summary = f"發票校驗未通過: 發現 {total_errors} 個錯誤, {total_warnings} 個警告"
        elif total_warnings > 0:
            overall_status = "WARNING"
            summary = f"發票校驗通過但有警告: 發現 {total_warnings} 個警告"
        else:
            overall_status = "PASSED"
            summary = "發票校驗完全通過,未發現任何問題"

        # 生成發票ID
        invoice_code = invoice_data.get('invoice_code', 'N/A')
        invoice_number = invoice_data.get('invoice_number', 'N/A')
        invoice_id = f"{invoice_code}_{invoice_number}"

        final_report = FinalValidationReport(
            invoice_id=invoice_id,
            validation_time=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            agent_reports=agent_reports,
            overall_status=overall_status,
            summary=summary
        )

        return final_report


# ==================== 主系統 ====================

class InvoiceValidationSystem:
    """發票校驗系統 - 整合提取和校驗"""

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1",
        model_name: str = "qwen-plus",
        enable_llm_validation: bool = False
    ):
        """
        初始化校驗系統

        Args:
            api_key: API密鑰 (如果不提供,則不使用 LLM 進行業務規則校驗)
            base_url: API地址
            model_name: 模型名稱
            enable_llm_validation: 是否啟用 LLM 業務規則校驗
        """
        self.llm = None

        if enable_llm_validation and api_key:
            self.llm = ChatOpenAI(
                model=model_name,
                api_key=api_key,
                base_url=base_url,
                temperature=0.1,
            )

        self.orchestrator = ValidationOrchestratorAgent(self.llm)

    def validate_invoice(self, invoice_data: dict) -> FinalValidationReport:
        """執行完整的發票校驗"""
        return self.orchestrator.orchestrate(invoice_data)

    def print_report(self, report: FinalValidationReport):
        """打印校驗報告"""
        print("\n" + "="*60)
        print("發票校驗報告")
        print("="*60)
        print(f"發票ID: {report.invoice_id}")
        print(f"校驗時間: {report.validation_time}")
        print(f"總體狀態: {report.overall_status}")
        print(f"總結: {report.summary}")
        print(f"\n統計: 錯誤 {report.total_errors} | 警告 {report.total_warnings} | 信息 {report.total_info}")

        # 打印各 Agent 詳細結果
        for agent_report in report.agent_reports:
            if not agent_report.results:
                continue

            print(f"\n{'─'*60}")
            print(f"【{agent_report.agent_name}】 (耗時: {agent_report.execution_time:.2f}秒)")
            print(f"{'─'*60}")

            for result in agent_report.results:
                icon = "✗" if result.level == ValidationLevel.ERROR else \
                       "⚠" if result.level == ValidationLevel.WARNING else "✓"

                print(f"\n{icon} [{result.level.value.upper()}] {result.message}")
                if result.field:
                    print(f"   字段: {result.field}")
                if result.expected is not None:
                    print(f"   期望: {result.expected}")
                if result.actual is not None:
                    print(f"   實際: {result.actual}")
                if result.suggestion:
                    print(f"   建議: {result.suggestion}")

        print("\n" + "="*60)


# ==================== 使用示例 ====================

def main():
    """使用示例"""

    # 初始化系統 (不使用 LLM 業務規則校驗)
    system = InvoiceValidationSystem(
        enable_llm_validation=False  # 設置為 True 並提供 api_key 可啟用 LLM 校驗
    )

    # 讀取已提取的發票數據
    with open("invoice_extracted.json", "r", encoding="utf-8") as f:
        invoice_data = json.load(f)

    # 執行校驗
    report = system.validate_invoice(invoice_data)

    # 打印報告
    system.print_report(report)

    # 導出報告
    with open("validation_report.json", "w", encoding="utf-8") as f:
        f.write(report.model_dump_json(indent=2, exclude_none=False))

    print(f"\n✓ 校驗報告已導出到 validation_report.json")


if __name__ == "__main__":
    main()
