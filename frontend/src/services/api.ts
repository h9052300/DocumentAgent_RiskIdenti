/**
 * API 服務層
 * 處理所有與後端的通信
 */

// API 基礎URL
export const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://192.168.204.34:8000';

// API 響應類型
export interface APIResponse<T = any> {
  success: boolean;
  message: string;
  data?: T;
}

// 發票數據類型
export interface InvoiceData {
  invoice_type: string;
  province?: string;
  invoice_code: string;
  invoice_number: string;
  issue_date: string;
  check_code?: string;
  purchaser_name: string;
  purchaser_tax_id: string;
  purchaser_address?: string;
  purchaser_bank?: string;
  seller_name: string;
  seller_tax_id: string;
  seller_address?: string;
  seller_bank?: string;
  total_amount: number;
  total_tax: number;
  total_amount_with_tax: number;
  amount_in_words?: string;
  line_items: LineItem[];
  payee?: string;
  checker?: string;
  drawer?: string;
  remarks?: string;
}

export interface LineItem {
  row: string;
  name: string;
  specification?: string;
  unit?: string;
  quantity?: number;
  unit_price?: number;
  amount: number;
  tax_rate: number;
  tax_amount: number;
}

// OCR 上傳響應
export interface OCRResponse {
  success: boolean;
  message: string;
  data?: InvoiceData;
  invoice_id?: string;
}

// 審查結果類型
export interface ValidationResult {
  agent_name: string;
  level: 'error' | 'warning' | 'info';
  category: string;
  message: string;
  field?: string;
  expected?: any;
  actual?: any;
  suggestion?: string;
}

export interface AgentReport {
  agent_name: string;
  execution_time: number;
  results: ValidationResult[];
}

export interface ValidationReport {
  invoice_id: string;
  validation_time: string;
  overall_status: 'PASSED' | 'FAILED' | 'WARNING';
  summary: string;
  agent_reports: AgentReport[];
}

export interface ValidationResponse {
  success: boolean;
  message: string;
  report?: ValidationReport;
}

/**
 * 上傳發票圖片並進行OCR識別
 */
export async function uploadInvoice(file: File): Promise<OCRResponse> {
  const formData = new FormData();
  formData.append('file', file);

  const response = await fetch(`${API_BASE_URL}/api/invoice/upload`, {
    method: 'POST',
    body: formData,
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
    throw new Error(error.detail || `上傳失敗: ${response.statusText}`);
  }

  return response.json();
}

/**
 * 執行發票審查
 */
export async function validateInvoice(
  invoiceId: string,
  invoiceData: InvoiceData
): Promise<ValidationResponse> {
  const response = await fetch(`${API_BASE_URL}/api/invoice/validate`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      invoice_id: invoiceId,
      invoice_data: invoiceData,
    }),
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
    throw new Error(error.detail || `審查失敗: ${response.statusText}`);
  }

  return response.json();
}

/**
 * 健康檢查
 */
export async function healthCheck(): Promise<any> {
  const response = await fetch(`${API_BASE_URL}/api/health`);
  return response.json();
}

// ==================== 合同審查相關 ====================

/**
 * 合同概覽數據類型
 */
export interface ContractOverview {
  contract_id?: string;
  contract_type: string;
  contract_title: string;
  party_a: string;
  party_a_type: string;
  party_a_details: string;
  party_b: string;
  party_b_type: string;
  party_b_details: string;
  total_amount: string;
  amount_in_words: string;
  currency: string;
  effective_date: string;
  expiry_date: string;
  duration: string;
  signing_date: string;
  key_terms: string[];
  special_clauses: string;
}

/**
 * 合同概覽響應
 */
export interface ContractOverviewResponse {
  success: boolean;
  message: string;
  data?: ContractOverview;
}

/**
 * 上傳合同並提取概覽信息
 */
export async function uploadContract(file: File): Promise<ContractOverviewResponse> {
  const formData = new FormData();
  formData.append('file', file);

  const response = await fetch(`${API_BASE_URL}/api/contract/overview`, {
    method: 'POST',
    body: formData,
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
    throw new Error(error.detail || `合同上傳失敗: ${response.statusText}`);
  }

  return response.json();
}

/**
 * 合同審查問題
 */
export interface ContractAuditIssue {
  rule_category: string;
  issue_type: string;
  description: string;
  original: string;
  suggestion: string;
  severity: 'high' | 'medium' | 'low';
  legal_risk: string;
}

/**
 * 合同審查結果
 */
export interface ContractAuditResult {
  has_issues: boolean;
  issues: ContractAuditIssue[];
  summary: string;
  overall_risk_level: 'high' | 'medium' | 'low' | 'none';
  corrected_text: string;
}

/**
 * 合同審查響應
 */
export interface ContractAuditResponse {
  success: boolean;
  message: string;
  data?: ContractAuditResult;
}

/**
 * 審查合同
 */
export async function auditContract(contractId: string): Promise<ContractAuditResponse> {
  const formData = new FormData();
  formData.append('contract_id', contractId);

  const response = await fetch(`${API_BASE_URL}/api/contract/audit`, {
    method: 'POST',
    body: formData,
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
    throw new Error(error.detail || `合同審查失敗: ${response.statusText}`);
  }

  return response.json();
}
