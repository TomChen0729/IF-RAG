import requests
import json
import time
from datetime import datetime, timedelta

# --- 檢索設定 ---
# 擴充關鍵字與降低分數門檻，以確保資料量能突破一萬筆門檻
KEYWORDS = ["PHP", "Laravel", "Node.js", "Vue.js", "Java", "Python", "WordPress", "Spring", "Apache", "MySQL"]
MIN_CVSS_SCORE = 4.0  # 降至中度風險以上 (4.0 ~ 10.0)

# NVD API 基礎設定
BASE_URL = "https://services.nvd.nist.gov/rest/json/cves/2.0"
RESULTS_PER_PAGE = 500

def generate_time_ranges():
    """
    建立 100 天為間隔的時間區間清單，符合 NVD API 最大跨度 120 天的限制。
    將起始年份推前至 2018 年，以增加資料量。
    """
    ranges = []
    current = datetime(2018, 1, 1) # 從 2018 年開始抓取
    end_time = datetime.now()
    
    while current < end_time:
        next_time = current + timedelta(days=100)
        if next_time > end_time:
            next_time = end_time
            
        # 轉換為 NVD 嚴格要求的 ISO 8601 時間格式
        start_str = current.strftime("%Y-%m-%dT%H:%M:%S.000")
        end_str = next_time.strftime("%Y-%m-%dT%H:%M:%S.000")
        ranges.append((start_str, end_str))
        
        current = next_time
    return ranges

def fetch_cve_data():
    all_cve_data = []
    time_ranges = generate_time_ranges()

    for keyword in KEYWORDS:
        print(f"\n=== 開始抓取關鍵字: {keyword} ===")
        
        for start_date, end_date in time_ranges:
            print(f"正在查詢時間區間: {start_date[:10]} 至 {end_date[:10]}")
            start_index = 0

            while True:
                params = {
                    "keywordSearch": keyword,
                    "resultsPerPage": RESULTS_PER_PAGE,
                    "startIndex": start_index,
                    "pubStartDate": start_date,  # 由 API 過濾開始時間
                    "pubEndDate": end_date       # 由 API 過濾結束時間
                }

                try:
                    response = requests.get(BASE_URL, params=params)
                    
                    # 處理 NVD API 偶發的連線拒絕或過載狀況
                    if response.status_code != 200:
                        print(f"  伺服器回應錯誤 (HTTP {response.status_code})，延遲 10 秒後重試...")
                        time.sleep(10)
                        continue

                    data = response.json()
                    vulnerabilities = data.get("vulnerabilities", [])
                    
                    if not vulnerabilities:
                        break # 該時間區間已無資料

                    # 過濾與抽取資料
                    for item in vulnerabilities:
                        cve = item.get("cve", {})
                        
                        # 取得 CVSS v3 分數，過濾 4.0 以上的中高風險漏洞
                        metrics = cve.get("metrics", {})
                        cvss_v3 = metrics.get("cvssMetricV31", []) or metrics.get("cvssMetricV30", [])
                        if not cvss_v3:
                            continue 

                        base_score = cvss_v3[0].get("cvssData", {}).get("baseScore", 0.0)
                        if base_score < MIN_CVSS_SCORE:
                            continue

                        extracted_data = {
                            "cve_id": cve.get("id"),
                            "published_date": cve.get("published", ""),
                            "description": cve.get("descriptions", [{}])[0].get("value", ""),
                            "cvss_score": base_score,
                            "severity": cvss_v3[0].get("cvssData", {}).get("baseSeverity", ""),
                            "framework_tag": keyword 
                        }
                        all_cve_data.append(extracted_data)

                    print(f"  -> 此區間找到 {len(vulnerabilities)} 筆，目前累計符合條件: {len(all_cve_data)} 筆")

                    # 檢查分頁是否結束
                    total_results = data.get("totalResults", 0)
                    start_index += RESULTS_PER_PAGE
                    if start_index >= total_results:
                        break

                except Exception as e:
                    print(f"抓取發生例外錯誤: {e}")
                    break

                # 合法性規範：每次請求間隔 6 秒
                time.sleep(6)
            
            # 切換時間區間時保持延遲
            time.sleep(6)

    # 匯出檔案
    with open("cve_dataset.json", "w", encoding="utf-8") as f:
        json.dump(all_cve_data, f, ensure_ascii=False, indent=4)
        
    print(f"\n抓取完成！共收集 {len(all_cve_data)} 筆中高風險漏洞，已儲存至 cve_dataset.json")

if __name__ == "__main__":
    fetch_cve_data()