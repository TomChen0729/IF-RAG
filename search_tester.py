from elasticsearch import Elasticsearch
from sentence_transformers import SentenceTransformer
import warnings

# 忽略套件版本過渡期的警告訊息，保持終端機畫面乾淨
warnings.filterwarnings("ignore", category=DeprecationWarning)

# 1. 載入模型與連線 ES
print("正在載入 Embedding 模型...")
model = SentenceTransformer('all-MiniLM-L6-v2')
es = Elasticsearch("http://localhost:9200")
INDEX_NAME = "cve_vulnerabilities"

def search_vulnerabilities(user_query):
    print(f"\n{'='*50}")
    print(f"🔍 使用者查詢: '{user_query}'")
    print(f"{'='*50}\n")

    # 將使用者的文字查詢轉為 AI 向量
    query_vector = model.encode(user_query).tolist()

    # --------------------------------------------------
    # 測試一：傳統關鍵字搜尋 (BM25)
    # --------------------------------------------------
    print("▶ 測試一：純關鍵字搜尋 (Traditional Keyword Search)")
    keyword_response = es.search(
        index=INDEX_NAME,
        body={
            "query": {
                "match": {
                    "description": user_query
                }
            },
            "size": 3,
            "_source": ["cve_id", "framework_tag", "cvss_score"]
        }
    )
    
    hits = keyword_response['hits']['hits']
    if not hits:
        print("  ❌ 找不到完全包含這些關鍵字的漏洞。")
    else:
        for hit in hits:
            source = hit['_source']
            print(f"  - [{source['framework_tag']}] {source['cve_id']} (分數: {source.get('cvss_score', 'N/A')})")

    # --------------------------------------------------
    # 測試二：AI 語意搜尋 (KNN Semantic Search)
    # --------------------------------------------------
    print("\n▶ 測試二：AI 語意搜尋 (Semantic Vector Search)")
    # 將 knn 參數放入 body 中，讓 7.x 客戶端能順利將指令傳給 8.x 伺服器
    knn_response = es.search(
        index=INDEX_NAME,
        body={
            "knn": {
                "field": "description_vector",
                "query_vector": query_vector,
                "k": 3,
                "num_candidates": 100
            },
            "_source": ["cve_id", "framework_tag", "cvss_score", "description"]
        }
    )
    
    for hit in knn_response['hits']['hits']:
        source = hit['_source']
        short_desc = source['description'][:80] + "..."
        print(f"  - [{source['framework_tag']}] {source['cve_id']} (相似度: {hit['_score']:.4f})")
        print(f"    摘要: {short_desc}")

    # --------------------------------------------------
    # 測試三：趨勢與結構化統計分析 (Aggregations)
    # --------------------------------------------------
    print("\n▶ 測試三：統計分析 (各框架在此查詢下的高風險漏洞數量分布)")
    agg_response = es.search(
        index=INDEX_NAME,
        body={
            "knn": {
                "field": "description_vector",
                "query_vector": query_vector,
                "k": 50,
                "num_candidates": 200
            },
            "size": 0, 
            "aggs": {
                "framework_distribution": {
                    "terms": {
                        "field": "framework_tag",
                        "size": 10
                    }
                }
            }
        }
    )
    
    buckets = agg_response['aggregations']['framework_distribution']['buckets']
    for bucket in buckets:
        print(f"  - {bucket['key']}: {bucket['doc_count']} 筆相關漏洞")

if __name__ == "__main__":
    test_query = "bypass authentication and login without password"
    search_vulnerabilities(test_query)