import { ArrowLeft, CheckCircle, AlertCircle, XCircle, Download, FileText, Info } from 'lucide-react';
import { useState } from 'react';
import { ValidationReport, AgentReport, ValidationResult } from '../services/api';

interface ReviewResultsProps {
  onBack: () => void;
  activeMenu: string;
  validationReport: ValidationReport | null;
}

export function ReviewResults({ onBack, activeMenu, validationReport }: ReviewResultsProps) {
  const [selectedRow, setSelectedRow] = useState<number | null>(null);
  const [filterStatus, setFilterStatus] = useState<string>('全部');

  if (!validationReport) {
    return (
      <div className="h-full flex items-center justify-center glass-effect">
        <div className="text-center">
          <div className="text-gray-400 mb-4">暫無審查結果</div>
          <button
            onClick={onBack}
            className="px-6 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-all"
          >
            返回
          </button>
        </div>
      </div>
    );
  }

  // 將後端資料轉換為顯示格式
  const reviewItems = validationReport.agent_reports.map((agent: AgentReport) => {
    const hasErrors = agent.results.some((r: ValidationResult) => r.level === 'error');
    const hasWarnings = agent.results.some((r: ValidationResult) => r.level === 'warning');
    // 只有沒有錯誤和警告才算透過（info 級別的提示也算透過）
    const isPassed = !hasErrors && !hasWarnings;

    let statusType: 'success' | 'warning' | 'error';
    let status: string;
    let inventoryText: string;

    if (hasErrors) {
      statusType = 'error';
      status = '需要審查';
      inventoryText = `發現 ${agent.results.filter(r => r.level === 'error').length} 個錯誤`;
    } else if (hasWarnings) {
      statusType = 'warning';
      status = `${Math.round((1 - agent.results.filter(r => r.level === 'warning').length / 10) * 100)}% 合格`;
      inventoryText = `發現 ${agent.results.filter(r => r.level === 'warning').length} 個警告`;
    } else {
      statusType = 'success';
      status = '100% 合格';
      inventoryText = agent.results.length > 0 ? `${agent.results.length} 個提示` : '透過所有檢查';
    }

    // 提取關鍵資訊
    const firstResult = agent.results[0];
    const allNotes = agent.results.map((r: ValidationResult) => r.message).join('; ');

    return {
      name: agent.agent_name,
      quantity: agent.results.length,
      status: status,
      statusType: statusType,
      model: firstResult?.field || '-',
      price: '-',
      inventory: inventoryText,
      action: agent.results.length > 0 ? '檢視詳情' : '',
      note: allNotes.substring(0, 50) + (allNotes.length > 50 ? '...' : ''),
      details: agent.results,
      executionTime: agent.execution_time
    };
  });

  const getStatusBadge = (statusType: string, status: string) => {
    if (statusType === 'success') {
      return (
        <div className="inline-flex items-center gap-1 px-2 py-1 bg-green-50 text-green-700 rounded text-xs">
          <CheckCircle className="w-3 h-3" />
          {status}
        </div>
      );
    } else if (statusType === 'warning') {
      return (
        <div className="inline-flex items-center gap-1 px-2 py-1 bg-yellow-50 text-yellow-700 rounded text-xs">
          <AlertCircle className="w-3 h-3" />
          {status}
        </div>
      );
    } else {
      return (
        <div className="inline-flex items-center gap-1 px-2 py-1 bg-red-50 text-red-700 rounded text-xs">
          <XCircle className="w-3 h-3" />
          {status}
        </div>
      );
    }
  };

  const filteredItems = filterStatus === '全部'
    ? reviewItems
    : reviewItems.filter(item => {
        if (filterStatus === '合格') return item.statusType === 'success';
        if (filterStatus === '警告') return item.statusType === 'warning';
        if (filterStatus === '需審查') return item.statusType === 'error';
        return true;
      });

  const stats = {
    total: reviewItems.length,
    success: reviewItems.filter(item => item.statusType === 'success').length,
    warning: reviewItems.filter(item => item.statusType === 'warning').length,
    error: reviewItems.filter(item => item.statusType === 'error').length,
  };

  return (
    <div className="h-full flex flex-col glass-effect">
      <div className="p-6 border-b border-white/30 glass-effect-dark">
        <button
          onClick={onBack}
          className="flex items-center gap-2 text-gray-600 hover:text-gray-900 mb-4 transition-all duration-300 hover:scale-105 hover:gap-3"
        >
          <ArrowLeft className="w-4 h-4" />
          返回
        </button>
        <div className="flex items-center justify-between">
          <h2 className="text-xl gradient-text">審查結果 - {activeMenu}</h2>
          <div className="flex gap-2">
            <button className="flex items-center gap-2 px-4 py-2 glass-effect border border-white/30 rounded-xl hover:bg-white/90 transition-all duration-300 hover:scale-105 shadow-md hover:shadow-lg">
              <Download className="w-4 h-4" />
              匯出報告
            </button>
            <button className="flex items-center gap-2 px-4 py-2 bg-gradient-to-r from-blue-500 to-purple-500 text-white rounded-xl hover:from-blue-600 hover:to-purple-600 transition-all duration-300 hover:scale-105 shadow-lg hover:shadow-xl">
              <FileText className="w-4 h-4" />
              生成PDF
            </button>
          </div>
        </div>
      </div>

      {/* 統計卡片 */}
      <div className="p-6 border-b border-white/30 bg-gradient-to-r from-blue-50/50 to-purple-50/50">
        <div className="grid grid-cols-4 gap-4">
          <div className="glass-effect-dark p-4 rounded-xl border border-white/30 hover:scale-105 transition-all duration-300 shadow-md hover:shadow-lg">
            <div className="text-2xl mb-1 gradient-text">{stats.total}</div>
            <div className="text-sm text-gray-500">總計審查項</div>
          </div>
          <div className="glass-effect-dark p-4 rounded-xl border border-green-200 hover:scale-105 transition-all duration-300 shadow-md hover:shadow-lg bg-gradient-to-br from-green-50 to-emerald-50">
            <div className="text-2xl text-green-600 mb-1">{stats.success}</div>
            <div className="text-sm text-gray-500">合格項</div>
          </div>
          <div className="glass-effect-dark p-4 rounded-xl border border-yellow-200 hover:scale-105 transition-all duration-300 shadow-md hover:shadow-lg bg-gradient-to-br from-yellow-50 to-amber-50">
            <div className="text-2xl text-yellow-600 mb-1">{stats.warning}</div>
            <div className="text-sm text-gray-500">警告項</div>
          </div>
          <div className="glass-effect-dark p-4 rounded-xl border border-red-200 hover:scale-105 transition-all duration-300 shadow-md hover:shadow-lg bg-gradient-to-br from-red-50 to-pink-50">
            <div className="text-2xl text-red-600 mb-1">{stats.error}</div>
            <div className="text-sm text-gray-500">需審查項</div>
          </div>
        </div>
      </div>

      {/* 篩選器 */}
      <div className="px-6 py-3 border-b border-white/30 flex items-center gap-2 glass-effect">
        <span className="text-sm text-gray-600">篩選:</span>
        {['全部', '合格', '警告', '需審查'].map(filter => (
          <button
            key={filter}
            onClick={() => setFilterStatus(filter)}
            className={`px-3 py-1.5 text-sm rounded-lg transition-all duration-300 hover:scale-105 ${
              filterStatus === filter
                ? 'bg-gradient-to-r from-blue-500 to-purple-500 text-white shadow-md'
                : 'glass-effect text-gray-700 hover:bg-white/90'
            }`}
          >
            {filter}
          </button>
        ))}
      </div>

      <div className="flex-1 overflow-auto p-6">
        <div className="glass-effect-dark rounded-xl border border-white/30 overflow-hidden shadow-premium-lg">
          <table className="w-full">
            <thead className="bg-gradient-to-r from-blue-50/50 to-purple-50/50 border-b border-white/30">
              <tr>
                <th className="px-4 py-3 text-left text-xs text-gray-500">代理名稱</th>
                <th className="px-4 py-3 text-left text-xs text-gray-500">審查狀態</th>
                <th className="px-4 py-3 text-left text-xs text-gray-500">問題數量</th>
                <th className="px-4 py-3 text-left text-xs text-gray-500">執行時間</th>
                <th className="px-4 py-3 text-left text-xs text-gray-500">備註</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/30">
              {filteredItems.map((item, index) => (
                <>
                  <tr
                    key={index}
                    onClick={() => setSelectedRow(selectedRow === index ? null : index)}
                    className={`cursor-pointer transition-all duration-300 ${
                      item.statusType === 'error' ? 'bg-gradient-to-r from-red-50 to-pink-50' :
                      item.statusType === 'success' ? 'bg-gradient-to-r from-green-50 to-emerald-50' :
                      selectedRow === index ? 'bg-gradient-to-r from-blue-50 to-purple-50 scale-[1.02]' : 'hover:bg-white/40'
                    }`}
                  >
                    <td className="px-4 py-4">
                      <div className={`text-sm font-medium ${
                        item.statusType === 'error' ? 'text-red-700' :
                        item.statusType === 'success' ? 'text-green-700' :
                        'text-gray-700'
                      }`}>
                        {item.name}
                      </div>
                    </td>
                    <td className="px-4 py-4">
                      {getStatusBadge(item.statusType, item.status)}
                    </td>
                    <td className="px-4 py-4">
                      {item.statusType === 'error' ? (
                        <div className="flex items-center gap-1 text-red-600 text-sm font-medium">
                          <XCircle className="w-4 h-4" />
                          {item.inventory}
                        </div>
                      ) : item.statusType === 'warning' ? (
                        <div className="flex items-center gap-1 text-yellow-600 text-sm font-medium">
                          <AlertCircle className="w-4 h-4" />
                          {item.inventory}
                        </div>
                      ) : (
                        <div className="flex items-center gap-1 text-green-600 text-sm font-medium">
                          <CheckCircle className="w-4 h-4" />
                          {item.inventory}
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-4">
                      <div className={`text-sm ${
                        item.statusType === 'error' ? 'text-red-600' :
                        item.statusType === 'success' ? 'text-green-600' :
                        'text-gray-600'
                      }`}>
                        {item.executionTime?.toFixed(2)}s
                      </div>
                    </td>
                    <td className="px-4 py-4">
                      {item.note ? (
                        <div className={`text-xs ${
                          item.statusType === 'error' ? 'text-red-600 font-medium' :
                          item.statusType === 'warning' ? 'text-yellow-600' :
                          'text-gray-500'
                        }`}>
                          {item.note}
                        </div>
                      ) : (
                        <div className="text-xs text-gray-400">-</div>
                      )}
                    </td>
                  </tr>

                  {/* 展開的詳細資訊 */}
                  {selectedRow === index && item.details && item.details.length > 0 && (
                    <tr>
                      <td colSpan={5} className="px-4 py-4 bg-gray-50/50">
                        <div className="space-y-3">
                          <div className="font-semibold text-gray-800 mb-3 flex items-center gap-2">
                            <Info className="w-4 h-4 text-blue-500" />
                            問題詳情:
                          </div>
                          {item.details.map((result: ValidationResult, resultIndex: number) => {
                            // 判斷是否為透過的檢查項（根據 level 和訊息中的否定詞）
                            const hasNegation = result.message.includes('不正確') ||
                                               result.message.includes('不符合') ||
                                               result.message.includes('不透過') ||
                                               result.message.includes('不匹配') ||
                                               result.message.includes('不一致') ||
                                               result.message.includes('錯誤') ||
                                               result.message.includes('失敗') ||
                                               result.message.includes('缺失') ||
                                               result.message.includes('無效');

                            const isPassedCheck = result.level === 'info' && !hasNegation;

                            // 根據 level 和透過/失敗設定顏色
                            const bgColor = isPassedCheck ? 'bg-green-50' :
                                          result.level === 'error' ? 'bg-red-50' : 'bg-yellow-50';
                            const borderColor = isPassedCheck ? 'border-green-500' :
                                              result.level === 'error' ? 'border-red-500' : 'border-yellow-500';
                            const textColor = isPassedCheck ? 'text-green-700' :
                                            result.level === 'error' ? 'text-red-700' : 'text-yellow-700';
                            const iconColor = isPassedCheck ? 'text-green-600' :
                                            result.level === 'error' ? 'text-red-600' : 'text-yellow-600';

                            return (
                              <div
                                key={resultIndex}
                                className={`p-4 rounded-lg border-l-4 ${bgColor} ${borderColor}`}
                              >
                                <div className="flex items-start gap-3">
                                  <div className="flex-1">
                                    <div className="flex items-center gap-2 mb-2">
                                      {isPassedCheck ? (
                                        <CheckCircle className={`w-4 h-4 ${iconColor}`} />
                                      ) : result.level === 'error' ? (
                                        <XCircle className={`w-4 h-4 ${iconColor}`} />
                                      ) : (
                                        <AlertCircle className={`w-4 h-4 ${iconColor}`} />
                                      )}
                                      <span className={`text-sm font-semibold ${textColor}`}>
                                        {result.category}
                                      </span>
                                    </div>
                                    <div className={`text-sm mb-2 font-medium ${textColor}`}>{result.message}</div>
                                    {result.field && (
                                      <div className="text-xs text-gray-600 mb-1">
                                        欄位: <span className="font-mono bg-white px-2 py-0.5 rounded">{result.field}</span>
                                      </div>
                                    )}
                                    {result.expected !== undefined && result.expected !== null && (
                                      <div className="text-xs text-gray-600 mb-1">
                                        期望值: <span className="font-mono bg-white px-2 py-0.5 rounded">{JSON.stringify(result.expected)}</span>
                                      </div>
                                    )}
                                    {result.actual !== undefined && result.actual !== null && (
                                      <div className="text-xs text-gray-600 mb-1">
                                        實際值: <span className="font-mono bg-white px-2 py-0.5 rounded">{JSON.stringify(result.actual)}</span>
                                      </div>
                                    )}
                                    {result.suggestion && (
                                      <div className="text-xs text-blue-700 mt-2 bg-blue-100 px-3 py-2 rounded">
                                        💡 建議: {result.suggestion}
                                      </div>
                                    )}
                                  </div>
                                </div>
                              </div>
                            );
                          })}
                          <div className="text-xs text-gray-500 mt-3">
                            執行時間: {item.executionTime?.toFixed(2)}s
                          </div>
                        </div>
                      </td>
                    </tr>
                  )}
                </>
              ))}
            </tbody>
          </table>
        </div>

        {/* 審查說明 */}
        <div className="mt-6 glass-effect-dark rounded-xl p-6 border border-white/30 shadow-md">
          <div className="flex items-start gap-3">
            <Info className="w-5 h-5 text-blue-500 flex-shrink-0 mt-0.5" />
            <div>
              <div className="font-semibold text-gray-800 mb-2">審查說明</div>
              <div className="text-sm text-gray-600 space-y-1">
                <p>• 審查狀態: <span className="font-semibold">{validationReport.overall_status}</span></p>
                <p>• {validationReport.summary}</p>
                <p>• 審查時間: {new Date(validationReport.validation_time).toLocaleString('zh-CN')}</p>
                <p>• 發票ID: {validationReport.invoice_id}</p>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
