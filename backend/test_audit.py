import requests
import json
import os

# 設定要測試的檔案 (請確保此檔案存在於 backend 目錄下，或改為絕對路徑)
# 您可以把那個 5a5b...pdf 複製一份改名為 test.pdf 放在這裡
FILE_PATH = "test.pdf" 

# 如果沒有 test.pdf，我們試著找 uploads 資料夾裡最新的 pdf
if not os.path.exists(FILE_PATH):
    upload_dir = "./uploads"
    if os.path.exists(upload_dir):
        files = [f for f in os.listdir(upload_dir) if f.endswith(".pdf")]
        if files:
            files.sort(key=lambda x: os.path.getmtime(os.path.join(upload_dir, x)))
            FILE_PATH = os.path.join(upload_dir, files[-1])
            print(f"⚠️ 找不到 test.pdf，自動使用 uploads 中最新的檔案: {FILE_PATH}")

url_upload = "http://localhost:8000/api/contract/overview"
url_audit = "http://localhost:8000/api/contract/audit"

def run_test():
    if not os.path.exists(FILE_PATH):
        print(f"❌ 錯誤: 找不到測試檔案 {FILE_PATH}")
        return

    print(f"🚀 1. 上傳檔案: {FILE_PATH} ...")
    with open(FILE_PATH, "rb") as f:
        files = {"file": f}
        # 這裡的 timeout 設長一點，因為要跑 AI
        res = requests.post(url_upload, files=files, timeout=300)
    
    if res.status_code != 200:
        print(f"❌ 上傳失敗: {res.text}")
        return
    
    data = res.json()
    contract_id = data["data"]["contract_id"]
    print(f"✅ 上傳成功! Contract ID: {contract_id}")
    print(f"📊 初步評分: {data['data']['overall_score']}")
    
    print("-" * 30)
    print(f"🚀 2. 呼叫 Audit 接口 (模擬按鈕點擊)...")
    
    # 模擬前端發送 JSON Body
    payload = {"contract_id": contract_id}
    res_audit = requests.post(url_audit, json=payload)
    
    if res_audit.status_code == 200:
        audit_data = res_audit.json()
        print("✅ Audit 接口成功回應!")
        print("📝 完整報告內容:")
        print(json.dumps(audit_data, indent=2, ensure_ascii=False))
        
        risks = audit_data.get("data", {}).get("risks", [])
        if risks:
            print(f"\n⚠️ 偵測到 {len(risks)} 個風險項目！")
            print(f"🔴 第一個風險: {risks[0]['description']}")
        else:
            print("\n🟢 依然沒有偵測到風險 (AI 認為安全)")
    else:
        print(f"❌ Audit 接口失敗: {res_audit.text}")

if __name__ == "__main__":
    run_test()