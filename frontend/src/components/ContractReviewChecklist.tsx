import { ArrowLeft, CheckCircle } from 'lucide-react';
import { useState } from 'react';

interface ChecklistItem {
  id: number;
  text: string;
  checked: boolean;
}

interface ContractReviewChecklistProps {
  onBack: () => void;
}

export function ContractReviewChecklist({ onBack }: ContractReviewChecklistProps) {
  const [checklist, setChecklist] = useState<ChecklistItem[]>([
    // 一、文字規範性稽核
    { id: 1, text: '1.1 錯別字與形近字檢查（形近字、同音字、筆誤、多字、漏字）', checked: true },
    { id: 2, text: '1.2 標點符號規範性（句號、逗號、頓號、分號、冒號、括號引號配對）', checked: true },
    { id: 3, text: '1.3 語法結構檢查（主謂賓搭配、成分完整性、避免歧義性表述）', checked: true },

    // 二、合同專業性稽核 (核心)
    { id: 4, text: '2.1 法律術語規範性（"違約金"非"罰款"、"解除合同"非"取消合同"）', checked: true },
    { id: 5, text: '2.2 權利義務對等性（甲乙方權利義務明確、對等，避免顯失公平）', checked: true },
    { id: 6, text: '2.3 金額與數字準確性（大寫小寫一致、重要金額必須大寫+小寫）', checked: true },
    { id: 7, text: '2.4 時間條款明確性（合同期限明確、避免"儘快"、"及時"等模糊詞）', checked: true },

    // 三、邏輯一致性稽核
    { id: 8, text: '3.1 條款前後一致性（同一概念表述一致、數字金額一致、甲乙方名稱一致）', checked: true },
    { id: 9, text: '3.2 條款間邏輯矛盾（不同條款是否矛盾、違約金與賠償損失關係明確）', checked: true },
    { id: 10, text: '3.3 引用條款準確性（條款編號引用準確、附件編號存在、法律法規引用準確）', checked: true },

    // 四、合規性與風險稽核 (P0級)
    { id: 11, text: '4.1 法律合規性（是否違反法律強制性規定、是否存在無效條款）', checked: true },
    { id: 12, text: '4.2 敏感詞彙檢查（避免歧視性語言、避免絕對化承諾）', checked: true },
    { id: 13, text: '4.3 必備條款完整性（主體資訊、標的物、價款、履行期限、違約責任、爭議解決）', checked: true },

    // 五、表述清晰度稽核
    { id: 14, text: '5.1 歧義性表述（多義詞導致歧義、"和"/"或"/"及"/"與"連線詞準確性）', checked: true },
    { id: 15, text: '5.2 冗餘與重複（不必要的重複、冗餘修飾語、過長條款）', checked: true },
  ]);

  const [selectAll, setSelectAll] = useState(true);

  const handleSelectAll = (checked: boolean) => {
    setSelectAll(checked);
    setChecklist(checklist.map(item => ({ ...item, checked })));
  };

  const handleItemCheck = (id: number) => {
    const newChecklist = checklist.map(item =>
      item.id === id ? { ...item, checked: !item.checked } : item
    );
    setChecklist(newChecklist);
    setSelectAll(newChecklist.every(item => item.checked));
  };

  const checkedCount = checklist.filter(item => item.checked).length;

  return (
    <div className="h-full flex flex-col glass-effect">
      {/* 頭部 */}
      <div className="p-6 border-b border-white/30 glass-effect-dark">
        <button
          onClick={onBack}
          className="flex items-center gap-2 text-gray-600 hover:text-gray-900 mb-4 transition-all duration-300 hover:scale-105 hover:gap-3"
        >
          <ArrowLeft className="w-4 h-4" />
          返回
        </button>
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-xl gradient-text mb-1">審查清單</h2>
            <p className="text-sm text-gray-500">智慧生成</p>
          </div>
          <button className="px-6 py-2.5 bg-gradient-to-r from-blue-500 via-purple-500 to-pink-500 text-white rounded-xl hover:from-blue-600 hover:via-purple-600 hover:to-pink-600 transition-all duration-300 shadow-lg hover:shadow-xl hover:scale-105 flex items-center gap-2">
            <CheckCircle className="w-4 h-4" />
            重新發起審查
          </button>
        </div>
      </div>

      {/* 全選和計數 */}
      <div className="px-6 py-4 border-b border-white/30 flex items-center justify-between bg-gradient-to-r from-blue-50/50 to-purple-50/50">
        <div className="flex items-center gap-3">
          <label className="flex items-center gap-2 cursor-pointer group">
            <input
              type="checkbox"
              checked={selectAll}
              onChange={(e) => handleSelectAll(e.target.checked)}
              className="w-4 h-4 rounded border-gray-300 text-blue-600 focus:ring-blue-500 cursor-pointer"
            />
            <span className="text-sm font-medium text-gray-700 group-hover:text-blue-600 transition-colors">
              全部規則 ({checklist.length})
            </span>
          </label>
        </div>
        <div className="text-sm text-gray-600">
          已選擇 <span className="font-semibold text-blue-600">{checkedCount}</span> 項
        </div>
      </div>

      {/* 審查清單 */}
      <div className="flex-1 overflow-auto p-6">
        <div className="space-y-2">
          {checklist.map((item) => (
            <div
              key={item.id}
              onClick={() => handleItemCheck(item.id)}
              className={`flex items-start gap-3 p-4 rounded-xl border cursor-pointer transition-all duration-300 ${
                item.checked
                  ? 'bg-blue-50 border-blue-200 hover:bg-blue-100 hover:shadow-md'
                  : 'bg-white border-gray-200 hover:bg-gray-50 hover:shadow-sm'
              }`}
            >
              <input
                type="checkbox"
                checked={item.checked}
                onChange={() => {}}
                className="w-4 h-4 mt-0.5 rounded border-gray-300 text-blue-600 focus:ring-blue-500 cursor-pointer"
              />
              <div className="flex-1">
                <span className={`text-sm ${item.checked ? 'text-gray-900' : 'text-gray-500'}`}>
                  {item.id}. {item.text}
                </span>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* 底部儲存按鈕 */}
      <div className="p-6 border-t border-white/30 glass-effect-dark flex items-center justify-between">
        <div className="flex items-center gap-2 text-sm text-gray-600">
          <span className="inline-flex items-center gap-1 px-3 py-1.5 bg-blue-100 text-blue-700 rounded-lg font-medium">
            <span className="text-xs">PRO</span>
          </span>
          自定義審查規則
        </div>
        <button className="px-8 py-3 bg-blue-600 text-white rounded-xl hover:bg-blue-700 transition-all duration-300 shadow-lg hover:shadow-xl hover:scale-105 font-medium">
          儲存至新清單
        </button>
      </div>
    </div>
  );
}
