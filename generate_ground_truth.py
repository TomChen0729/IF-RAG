import json
import random
import requests
import os
from tqdm import tqdm

def generate_synthetic_queries(json_path="cve_dataset.json", output_path="automated_ground_truth.json", batch_size=50):
    print(f"啟動動態擴充模式：準備從 {json_path} 抽取 {batch_size} 筆全新樣本...")
    
    # 1. 讀取原始所有漏洞資料
    try:
        with open(json_path, "r", encoding="utf-8") as f:
            all_data = json.load(f)
    except FileNotFoundError:
        print(f"❌ 找不到 {json_path}，請確保檔案存在。")
        return

    # 2. 讀取既有的 Ground Truth (若存在)
    ground_truth = {}
    existing_cves = set()
    if os.path.exists(output_path):
        try:
            with open(output_path, "r", encoding="utf-8") as f:
                ground_truth = json.load(f)
                # 收集已經在題庫中的 CVE ID，避免重複出題
                for cve_list in ground_truth.values():
                    existing_cves.update(cve_list)
            print(f"📚 發現既有題庫，目前已收錄 {len(existing_cves)} 個漏洞的查詢詞。")
        except Exception as e:
            print(f"讀取既有題庫失敗，將建立全新題庫。({e})")

    # 3. 過濾出尚未生成過查詢詞的「全新漏洞」
    unprocessed_data = [item for item in all_data if item["cve_id"] not in existing_cves]
    
    if not unprocessed_data:
        print("🎉 太棒了！資料庫中所有的漏洞都已經生成過標準答案集了！")
        return

    print(f"🔍 發現 {len(unprocessed_data)} 筆尚未處理的漏洞。")
    
    # 4. 抽取本次要處理的批次樣本
    sampled_data = random.sample(unprocessed_data, min(batch_size, len(unprocessed_data)))
    
    # 5. 開始呼叫 LLM 進行 Doc2Query
    new_queries_count = 0
    for item in tqdm(sampled_data, desc="Qwen2.5 正在擴充標準答案集"):
        cve_id = item["cve_id"]
        description = item["description"]
        
        prompt = f"""你是一個資安工程師，正在使用搜尋引擎尋找特定的漏洞。
請閱讀以下漏洞描述，並給出「一句」簡短的英文搜尋查詢詞 (Search Query)，長度約 3 到 6 個英文單字，不要包含 CVE 編號。
漏洞描述：
{description}
請只輸出該句搜尋查詢詞，不要有任何其他對話或解釋："""

        try:
            response = requests.post(
                "http://localhost:11434/api/generate",
                json={
                    "model": "qwen2.5:7b",
                    "prompt": prompt,
                    "stream": False,
                    "options": {"temperature": 0.3} # 稍微提高一點溫度，讓生成的詞彙更多樣化
                }
            )
            
            if response.status_code == 200:
                synthetic_query = response.json()["response"].strip().lower()
                
                # 過濾異常輸出 (長度太長或包含贅字)
                if len(synthetic_query.split()) <= 10 and "search query" not in synthetic_query:
                    if synthetic_query not in ground_truth:
                        ground_truth[synthetic_query] = []
                    
                    # 確保同一個查詢詞下，CVE ID 不會重複
                    if cve_id not in ground_truth[synthetic_query]:
                        ground_truth[synthetic_query].append(cve_id)
                        new_queries_count += 1
                        
        except Exception as e:
            continue

    # 6. 將融合後的新舊 Ground Truth 寫回檔案
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(ground_truth, f, indent=4, ensure_ascii=False)
        
    print(f"\n✅ 擴充完成！本次成功新增 {new_queries_count} 筆關聯。題庫總容量已達 {len(ground_truth)} 種查詢情境。")

if __name__ == "__main__":
    # 每次執行都會自動抓取 50 筆「還沒處理過」的資料進行擴充
    generate_synthetic_queries(batch_size=50)