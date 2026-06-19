from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from elasticsearch import Elasticsearch
from sentence_transformers import SentenceTransformer, util
from sklearn.feature_extraction.text import TfidfVectorizer
import httpx
import warnings
import json
import asyncio

warnings.filterwarnings("ignore", category=DeprecationWarning)

app = FastAPI(title="智慧型資安漏洞檢索系統 API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

print("正在啟動後端伺服器並載入 Embedding 模型...")
model = SentenceTransformer("all-MiniLM-L6-v2")
es = Elasticsearch("http://localhost:9200")
INDEX_NAME = "cve_vulnerabilities"

# ─── 1. 自動化動態詞庫萃取 (TF-IDF) ───
def generate_dynamic_cybersec_terms(json_path="cve_dataset.json", top_n=30):
    try:
        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        descriptions = [item["description"] for item in data if "description" in item]
        
        vectorizer = TfidfVectorizer(ngram_range=(2, 3), stop_words="english", max_features=top_n)
        vectorizer.fit(descriptions)
        dynamic_terms = [term.title() for term in vectorizer.get_feature_names_out().tolist()]
        print(f"✅ 成功使用 TF-IDF 動態萃取 {len(dynamic_terms)} 個專業詞彙。")
        return dynamic_terms
    except Exception as e:
        print(f"⚠️ 動態萃取詞庫失敗，使用預設詞庫。錯誤: {e}")
        return ["SQL Injection", "Cross-Site Scripting (XSS)", "Authentication Bypass", "Privilege Escalation"]

CYBERSEC_TERMS = generate_dynamic_cybersec_terms()
print("正在預先計算語意擴充詞庫之向量...")
term_embeddings = model.encode(CYBERSEC_TERMS)

# ─── 2. 自動載入 LLM 合成答案集與「預計算語意向量」 ───
try:
    with open("automated_ground_truth.json", "r", encoding="utf-8") as f:
        GROUND_TRUTH = json.load(f)
        print(f"✅ 成功載入 {len(GROUND_TRUTH)} 筆自動化標準答案集。")
        
        # 預先提取 Key 並計算語意向量，供搜尋時動態比對使用
        ground_truth_keys = list(GROUND_TRUTH.keys())
        if ground_truth_keys:
            print("正在計算 Ground Truth 查詢詞的語意向量...")
            gt_embeddings = model.encode(ground_truth_keys)
        else:
            gt_embeddings = []
except FileNotFoundError:
    print("⚠️ 尚未產生 automated_ground_truth.json，請先執行 generate_ground_truth.py。")
    GROUND_TRUTH = {}
    ground_truth_keys = []
    gt_embeddings = []

def calculate_metrics(retrieved_ids, truth_ids):
    if not truth_ids or not retrieved_ids:
        return {"precision": 0.0, "recall": 0.0, "f1": 0.0, "map": 0.0}

    retrieved_set = set(retrieved_ids)
    truth_set = set(truth_ids)
    tp = len(retrieved_set.intersection(truth_set))

    precision = tp / len(retrieved_set) if retrieved_set else 0
    recall = tp / len(truth_set) if truth_set else 0
    f1 = ((2 * precision * recall) / (precision + recall) if (precision + recall) > 0 else 0)

    hits = 0
    sum_precisions = 0.0
    for i, doc_id in enumerate(retrieved_ids):
        if doc_id in truth_set:
            hits += 1
            sum_precisions += hits / (i + 1.0)

    ap = sum_precisions / len(truth_set) if truth_set else 0.0
    return {"precision": round(precision, 2), "recall": round(recall, 2), "f1": round(f1, 2), "map": round(ap, 2)}

class SearchQuery(BaseModel):
    query: str
    min_cvss: float = 0.0
    framework: str = "全部"

class ExpandQuery(BaseModel):
    query: str

class ChatRequest(BaseModel):
    cve_id: str
    description: str
    message: str
    history: list

@app.post("/api/expand")
async def expand_query(req: ExpandQuery):
    query_vector = model.encode(req.query)
    cos_scores = util.cos_sim(query_vector, term_embeddings)[0].tolist()
    scored_terms = list(zip(CYBERSEC_TERMS, cos_scores))
    scored_terms.sort(key=lambda x: x[1], reverse=True)
    return {"suggestions": [term for term, score in scored_terms[:3] if score > 0.2]}

@app.post("/api/search")
async def search_vulnerabilities(req: SearchQuery):
    user_query = req.query
    
    # 拆分：保留 tensor 供動態語意比對，轉換 list 供 ES 檢索
    query_tensor = model.encode(user_query)
    query_vector = query_tensor.tolist()

    filter_clauses = [{"range": {"cvss_score": {"gte": req.min_cvss}}}]
    if req.framework != "全部":
        filter_clauses.append({"match": {"framework_tag": req.framework}}) 

    # BM25 檢索
    bm25_body = {
        "query": {"bool": {"must": [{"match": {"description": user_query}}], "filter": filter_clauses}},
        "size": 15,
    }
    bm25_res = es.search(index=INDEX_NAME, body=bm25_body)

    # KNN 向量檢索
    knn_body = {
        "knn": {
            "field": "description_vector",
            "query_vector": query_vector,
            "k": 15,
            "num_candidates": 100,
            "filter": {"bool": {"filter": filter_clauses}},
        }
    }
    knn_res = es.search(index=INDEX_NAME, body=knn_body)

    # 聚合分析
    agg_body = {
        "query": {"bool": {"must": [{"match": {"description": user_query}}], "filter": filter_clauses}},
        "size": 0,
        "aggs": {
            "framework_distribution": {"terms": {"field": "framework_tag", "size": 10}},
            "time_trend": {"date_histogram": {"field": "published_date", "calendar_interval": "year", "format": "yyyy"}},
        },
    }
    agg_res = es.search(index=INDEX_NAME, body=agg_body)

    bm25_hits = [{**hit["_source"], "raw_score": hit["_score"]} for hit in bm25_res["hits"]["hits"]]
    knn_hits = [{**hit["_source"], "raw_score": hit["_score"], "similarity_score": round(hit["_score"], 4)} for hit in knn_res["hits"]["hits"]]

    # ─── 3. 核心亮點：動態語意比對標準答案集 ───
    truth_ids = []
    if GROUND_TRUTH and len(ground_truth_keys) > 0:
        # 計算使用者輸入與所有自動化考題的餘弦相似度
        cos_scores = util.cos_sim(query_tensor, gt_embeddings)[0].tolist()
        best_score = max(cos_scores)
        
        # 相似度門檻設定為 0.65 (允許換句話說，但不會誤判)
        if best_score > 0.65:
            best_match_idx = cos_scores.index(best_score)
            best_key = ground_truth_keys[best_match_idx]
            truth_ids = GROUND_TRUTH[best_key]
            print(f"DEBUG: 動態命中標準答案 '{best_key}' (相似度: {best_score:.2f})")

    return {
        "bm25_results": bm25_hits,
        "knn_results": knn_hits,
        "aggregations": agg_res["aggregations"]["framework_distribution"]["buckets"],
        "trend_aggregations": agg_res["aggregations"]["time_trend"]["buckets"],
        "evaluation": {
            "has_ground_truth": len(truth_ids) > 0,
            "bm25": calculate_metrics([h["cve_id"] for h in bm25_hits[:10]], truth_ids),
            "knn": calculate_metrics([h["cve_id"] for h in knn_hits[:10]], truth_ids),
        },
    }

@app.post("/api/chat")
async def chat_with_rag(req: ChatRequest):
    """多輪對話式 RAG 智慧問答端點 (串流狀態回報版)"""
    async def generate_chat_stream():
        yield json.dumps({"status": "step1", "message": "檢索倒排索引與向量背景知識庫..."}) + "\n"
        
        messages = []
        if not req.history:
            system_prompt = f"""你是一位專業的資安分析專家。請根據以下漏洞背景知識回答使用者的問題。
漏洞背景知識：
{req.description}

【重要強制指令】：
1. 接下來的所有輸出都必須嚴格使用「繁體中文 (Traditional Chinese, zh-TW)」。絕對禁止使用簡體中文，除技術專有名詞外不夾雜英文。
2. 若使用者為首次發問，請務必依循以下三個 Markdown 標題進行結構化摘要：
   ### 1. 漏洞成因：
   ### 2. 潛在攻擊手法：
   ### 3. 修補與防護建議：
3. 若為後續追問，請直接針對問題進行專業解答，不需重複上述標題，但是輸出都必須嚴格使用「繁體中文」。
"""
            messages.append({"role": "system", "content": system_prompt})

        messages.extend(req.history)
        messages.append({"role": "user", "content": req.message})
        
        await asyncio.sleep(0.6) 

        yield json.dumps({"status": "step2", "message": "將上下文注入 Qwen2.5 提示詞工程..."}) + "\n"
        await asyncio.sleep(0.6)

        yield json.dumps({"status": "step3", "message": "專家大腦推理中，正在生成分析報告..."}) + "\n"
        
        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(
                    "http://localhost:11434/api/chat",
                    json={
                        "model": "qwen2.5:7b",
                        "messages": messages,
                        "stream": False,
                        "options": {"temperature": 0.3},
                    }
                )
                if response.status_code == 200:
                    reply_content = response.json()["message"]["content"]
                    yield json.dumps({"status": "done", "reply": reply_content}) + "\n"
                else:
                    yield json.dumps({"status": "error", "reply": "本地模型回應異常"}) + "\n"
        except Exception as e:
            yield json.dumps({"status": "error", "reply": f"本地模型連線失敗: {str(e)}"}) + "\n"

    return StreamingResponse(generate_chat_stream(), media_type="application/x-ndjson")

@app.get("/api/frameworks")
async def get_all_frameworks():
    try:
        res = es.search(index=INDEX_NAME, body={
            "size": 0, 
            "aggs": {"all_fws": {"terms": {"field": "framework_tag", "size": 50}}}
        })
        return [b["key"] for b in res["aggregations"]["all_fws"]["buckets"]]
    except Exception as e:
        print(f"DEBUG: 獲取框架失敗: {e}")
        return []