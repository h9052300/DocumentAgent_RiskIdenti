import { useState } from 'react';
import { Sidebar } from './components/Sidebar';
import { DocumentUpload } from './components/DocumentUpload';
import { DocumentPreview } from './components/DocumentPreview';
import { OCRResults } from './components/OCRResults';
import { ReviewResults } from './components/ReviewResults';
import { ContractReviewChecklist } from './components/ContractReviewChecklist';
import { ContractReviewResults } from './components/ContractReviewResults';
import { HistoryPanel } from './components/HistoryPanel';
import {
  uploadInvoice,
  validateInvoice,
  uploadContract,
  auditContract,
  InvoiceData,
  ValidationReport,
  ContractOverview,
  ContractAuditResult
} from './services/api';

export default function App() {
  const [activeMenu, setActiveMenu] = useState('票據審查');
  const [uploadedDocument, setUploadedDocument] = useState<string | null>(null);
  const [ocrData, setOcrData] = useState<InvoiceData | null>(null);
  const [contractData, setContractData] = useState<ContractOverview | null>(null);
  const [invoiceId, setInvoiceId] = useState<string | null>(null);
  const [validationReport, setValidationReport] = useState<ValidationReport | null>(null);
  const [contractAuditResult, setContractAuditResult] = useState<ContractAuditResult | null>(null);
  const [showReviewResults, setShowReviewResults] = useState(false);
  const [isProcessing, setIsProcessing] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleDocumentUpload = async (file: File) => {
    setIsProcessing(true);
    setSidebarCollapsed(true);
    setError(null);

    try {
      // 建立預覽URL
      const reader = new FileReader();
      reader.onload = (e) => {
        setUploadedDocument(e.target?.result as string);
      };
      reader.readAsDataURL(file);

      // 根據當前選單呼叫不同的API
      if (activeMenu === '合同審查') {
        // 合同審查
        const response = await uploadContract(file);
        console.log('Contract Response:', response);

        if (response.success && response.data) {
          console.log('Contract Data:', response.data);
          setContractData(response.data);
          setOcrData(null); // 清空發票資料
          setInvoiceId(null);
        } else {
          throw new Error(response.message || '合同資訊提取失敗');
        }
      } else {
        // 票據審查（預設）
        const response = await uploadInvoice(file);
        console.log('OCR Response:', response);

        if (response.success && response.data) {
          console.log('OCR Data:', response.data);
          setOcrData(response.data);
          setContractData(null); // 清空合同資料
          setInvoiceId(response.invoice_id || null);
        } else {
          throw new Error(response.message || 'OCR識別失敗');
        }
      }
    } catch (err) {
      console.error('上傳失敗:', err);
      setError(err instanceof Error ? err.message : '上傳失敗');
      // 如果失敗,重置狀態
      setUploadedDocument(null);
      setSidebarCollapsed(false);
    } finally {
      setIsProcessing(false);
    }
  };

  const handleStartReview = async () => {
    // 合同審查：不需要額外操作,審查清單已經在OCRResults中顯示
    if (activeMenu === '合同審查') {
      // 合同審查清單已經自動顯示,這裡什麼都不做
      return;
    }

    // 票據審查：呼叫API
    if (!ocrData || !invoiceId) {
      setError('請先上傳並識別發票');
      return;
    }

    setIsProcessing(true);
    setError(null);

    try {
      // 呼叫後端API進行審查
      const response = await validateInvoice(invoiceId, ocrData);

      if (response.success && response.report) {
        setValidationReport(response.report);
        setShowReviewResults(true);
      } else {
        throw new Error(response.message || '審查失敗');
      }
    } catch (err) {
      console.error('審查失敗:', err);
      setError(err instanceof Error ? err.message : '審查失敗');
    } finally {
      setIsProcessing(false);
    }
  };

  const handleStartContractReview = async () => {
    // 合同審查：呼叫後端API進行真實審查
    if (!contractData || !contractData.contract_id) {
      setError('請先上傳並識別合同');
      return;
    }

    setIsProcessing(true);
    setError(null);

    try {
      // 呼叫後端API進行審查
      const response = await auditContract(contractData.contract_id);

      if (response.success && response.data) {
        setContractAuditResult(response.data);
        setShowReviewResults(true);
      } else {
        throw new Error(response.message || '審查失敗');
      }
    } catch (err) {
      console.error('審查失敗:', err);
      setError(err instanceof Error ? err.message : '審查失敗');
    } finally {
      setIsProcessing(false);
    }
  };

  const handleReset = () => {
    setUploadedDocument(null);
    setOcrData(null);
    setContractData(null);
    setInvoiceId(null);
    setValidationReport(null);
    setContractAuditResult(null);
    setShowReviewResults(false);
    setIsProcessing(false);
    setError(null);
    setSidebarCollapsed(false);
  };

  return (
    <div className="flex h-screen bg-gradient-to-br from-slate-50 via-blue-50 to-purple-50 dynamic-bg">
      <Sidebar 
        activeMenu={activeMenu} 
        onMenuChange={setActiveMenu}
        collapsed={sidebarCollapsed}
        onToggleCollapse={() => setSidebarCollapsed(!sidebarCollapsed)}
      />
      
      <div className="flex-1 flex flex-col overflow-hidden">
        {/* 頭部 */}
        <div className="glass-effect-dark border-b border-white/50 px-6 py-4 flex items-center justify-between shadow-premium">
          <div className="flex items-center gap-2">
            <button 
              onClick={() => setShowHistory(true)}
              className="flex items-center gap-2 px-3 py-1.5 hover:bg-white/60 rounded-lg transition-all duration-300 text-gray-700 hover:shadow-md"
            >
              <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
              </svg>
              <span className="text-sm">歷史記錄</span>
            </button>
          </div>
          <button className="px-4 py-2 bg-gradient-to-r from-blue-500 via-purple-500 to-pink-500 text-white rounded-lg hover:from-blue-600 hover:via-purple-600 hover:to-pink-600 transition-all duration-300 shadow-lg hover:shadow-xl hover:scale-105 animate-gradient text-sm">
            ✨ MMXtion
          </button>
        </div>

        {/* 主內容區 */}
        <div className="flex-1 overflow-auto">
          {/* 錯誤提示 */}
          {error && (
            <div className="absolute top-20 left-1/2 transform -translate-x-1/2 z-50 max-w-md">
              <div className="glass-effect-dark border border-red-300 bg-red-50 px-6 py-4 rounded-xl shadow-premium-lg flex items-center gap-3">
                <div className="text-red-500">
                  <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                  </svg>
                </div>
                <div className="flex-1">
                  <div className="text-red-800 font-medium">錯誤</div>
                  <div className="text-red-700 text-sm">{error}</div>
                </div>
                <button
                  onClick={() => setError(null)}
                  className="text-red-500 hover:text-red-700 transition-colors"
                >
                  <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                  </svg>
                </button>
              </div>
            </div>
          )}

          {!uploadedDocument && !showReviewResults ? (
            <DocumentUpload onUpload={handleDocumentUpload} activeMenu={activeMenu} />
          ) : showReviewResults ? (
            activeMenu === '合同審查' ? (
              <ContractReviewResults onBack={handleReset} auditResult={contractAuditResult} documentUrl={uploadedDocument} />
            ) : (
              <ReviewResults
                onBack={handleReset}
                activeMenu={activeMenu}
                validationReport={validationReport}
              />
            )
          ) : (
            <div className="flex h-full">
              <DocumentPreview
                imageUrl={uploadedDocument!}
                onStartReview={handleStartReview}
                isProcessing={isProcessing}
              />
              <OCRResults
                data={ocrData}
                contractData={contractData}
                activeMenu={activeMenu}
                isProcessing={isProcessing}
                onStartContractReview={handleStartContractReview}
              />
            </div>
          )}
        </div>
      </div>

      {/* 歷史記錄面板 */}
      {showHistory && <HistoryPanel onClose={() => setShowHistory(false)} />}
    </div>
  );
}