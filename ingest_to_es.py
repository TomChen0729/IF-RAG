import json
from elasticsearch import Elasticsearch, helpers
from sentence_transformers import SentenceTransformer
from tqdm import tqdm  # 進度條套件

# 1. 載入輕量級語意模型 (初次執行會自動下載)
print("正在載入 Embedding 模型 (all-MiniLM-L6-v2)...")
model = SentenceTransformer('all-MiniLM-L6-v2')

# 2. 連線至本地端 Elasticsearch
es = Elasticsearch("http://localhost:9200", headers={"Content-Type": "application/json"})
INDEX_NAME = "cve_vulnerabilities"

# 3. 定義資料結構 (Index Mapping)
mapping = {
    "mappings": {
        "properties": {
            "cve_id": {"type": "keyword"},
            "published_date": {"type": "date"},
            "description": {"type": "text"},
            "cvss_score": {"type": "float"},
            "severity": {"type": "keyword"},
            "framework_tag": {"type": "keyword"},
            # AI 向量欄位，必須與模型的 384 維度一致
            "description_vector": {
                "type": "dense_vector",
                "dims": 384,
                "index": True,
                "similarity": "cosine" 
            }
        }
    }
}

def create_index():
    if es.indices.exists(index=INDEX_NAME):
        print(f"發現舊的 Index '{INDEX_NAME}'，正在刪除並重建...")
        es.indices.delete(index=INDEX_NAME)
    
    es.indices.create(index=INDEX_NAME, body=mapping)
    print(f"成功建立 Index: {INDEX_NAME}")

def vector_and_format_data(data_list):
    """
    這是一個產生器(Generator)，邊轉向量邊送給 ES，避免記憶體爆掉
    """
    for item in data_list:
        # 將英文漏洞描述轉換為向量
        vector = model.encode(item["description"]).tolist()
        
        yield {
            "_index": INDEX_NAME,
            "_source": {
                "cve_id": item["cve_id"],
                "published_date": item["published_date"],
                "description": item["description"],
                "cvss_score": item["cvss_score"],
                "severity": item["severity"],
                "framework_tag": item["framework_tag"],
                "description_vector": vector
            }
        }

def main():
    create_index()

    # 讀取你的三萬筆資料
    print("\n正在讀取 cve_dataset.json...")
    with open("cve_dataset.json", "r", encoding="utf-8") as f:
        cve_data = json.load(f)

    total_records = len(cve_data)
    print(f"準備轉換並匯入 {total_records} 筆資料...")
    print("這將花費幾分鐘進行 AI 向量計算，請耐心等候：")

    # 使用 tqdm 包裝我們的產生器來顯示進度條，並用 bulk 批次寫入
    generator_with_progress = tqdm(vector_and_format_data(cve_data), total=total_records, desc="向量化與寫入進度")
    
    try:
        success, _ = helpers.bulk(es, generator_with_progress, chunk_size=500)
        print(f"\n✅ 壯舉完成！成功將 {success} 筆包含語意向量的資料寫入 Elasticsearch。")
    except Exception as e:
        print(f"\n❌ 匯入過程中發生錯誤: {e}")

if __name__ == "__main__":
    main()