from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor

# 建立簡報物件
prs = Presentation()

# 設定投影片母版版面 (0: 標題, 1: 標題與內容)
title_slide_layout = prs.slide_layouts[0]
bullet_slide_layout = prs.slide_layouts[1]

def add_slide(title, bullet_points):
    slide = prs.slides.add_slide(bullet_slide_layout)
    shapes = slide.shapes
    title_shape = shapes.title
    body_shape = shapes.placeholders[1]
    
    title_shape.text = title
    tf = body_shape.text_frame
    tf.text = bullet_points[0]
    
    for point in bullet_points[1:]:
        p = tf.add_paragraph()
        p.text = point
        p.level = 0

# --- Slide 1: 封面 ---
slide = prs.slides.add_slide(title_slide_layout)
title = slide.shapes.title
subtitle = slide.placeholders[1]
title.text = "智慧型資安漏洞檢索與趨勢分析系統"
subtitle.text = "資訊檢索期末專題報告\n報告人：資訊管理系 陳柏聰"

# --- Slide 2: 研究動機與系統目標 ---
add_slide("研究動機與系統目標", [
    "傳統資安情報痛點：漏洞文獻(CVE)多為專業英文，存在嚴重「詞彙不匹配」問題，檢索效率低。",
    "分析門檻高：單純的關鍵字檢索無法呈現漏洞間的關聯性與歷史趨勢。",
    "系統目標：構建一套結合 Elasticsearch 倒排索引、AI 語意嵌入與 LLM (大型語言模型) 的威脅情報平台。",
    "核心價值：從「被動搜尋」升級為「主動擴展、圖譜關聯、RAG 專家諮詢」的完整情報生命週期。"
])

# --- Slide 3: 一、大規模資料蒐集與前處理 ---
add_slide("一、大規模資料蒐集與前處理", [
    "資料來源：合法介接美國國家標準暨技術研究院 (NVD) 開放之 REST API。",
    "資料規模：蒐集並清洗逾 35,000 筆高風險 CVE 漏洞紀錄。",
    "前處理與結構化：",
    "  - 進行文本清理與去重。",
    "  - 萃取核心欄位：CVE ID、CVSS 風險分數、發布日期、受害框架 (Framework)。",
    "高效能索引建立：",
    "  - 透過 sentence-transformers (all-MiniLM-L6-v2) 將漏洞描述轉換為 384 維度之 Dense Vector。",
    "  - 寫入 Elasticsearch，同時建立 BM25 關鍵字索引與 KNN 向量索引。"
])

# --- Slide 4: 二、關鍵字查詢與語意擴展 ---
add_slide("二、關鍵字查詢與語意擴展", [
    "痛點解決：使用者常使用口語化詞彙（如 bypass login），導致傳統精確比對無法命中資料。",
    "語意擴充機制 (Query Expansion)：",
    "  - 系統內建高頻「資安專業詞庫」。",
    "  - 透過 AI 計算使用者輸入與詞庫之餘弦相似度 (Cosine Similarity)。",
    "實務成效：",
    "  - 系統動態推薦高度關聯之專有名詞（如 Authentication Bypass）。",
    "  - 解決詞不匹配問題，大幅提升檢索之查全率 (Recall)。"
])

# --- Slide 5: 三、結構化資訊抽取與統計分析 ---
add_slide("三、結構化資訊抽取與統計分析", [
    "結構化欄位抽取：精準分離出 CVSS 分數、受害框架 (PHP, WordPress, Laravel 等)。",
    "多維度聚合分析 (Aggregations)：",
    "  - 利用 Elasticsearch 聚合功能，實作動態 Faceted Search。",
    "  - 支援使用者依據「最低 CVSS 門檻」與「特定框架」進行複合條件過濾。",
    "趨勢與分佈探勘：",
    "  - 類別分佈：即時統計特定情境下，各技術框架的受害佔比。",
    "  - 時間趨勢：追蹤關聯漏洞之歷史發布年度趨勢，協助研判攻擊熱度。"
])

# --- Slide 6: 四、檢索效能評估 (IR Evaluation) ---
add_slide("四、檢索效能評估 (IR Evaluation)", [
    "科學量化指標：系統內建演算法，根據人工建立之「標準答案集 (Ground Truth)」進行效能驗證。",
    "比較基準：傳統 BM25 (純關鍵字) vs. AI 語意 KNN (向量檢索)。",
    "評估指標實作：",
    "  - Precision (查準率)：檢索結果中，真正符合目標漏洞的比例。",
    "  - Recall (查全率)：標準答案中，被系統成功找出的比例。",
    "  - F1-score：查準與查全的調和平均數。",
    "  - MAP (平均準確率)：評估系統是否將正確答案排序於最前端。",
    "實驗結論：AI 檢索在 Recall 與 MAP 指標上具備顯著優勢，能有效發掘字面不同但語意相符之情報。"
])

# --- Slide 7: 五、視覺化圖表呈現 ---
add_slide("五、視覺化圖表呈現", [
    "統計數據視覺化 (Chart.js)：",
    "  - 動態圓餅圖：直觀呈現相關漏洞之受害框架分佈。",
    "  - 趨勢折線圖：反映歷史漏洞發布的時間軸變化。",
    "  - IR 效能對照圖：柱狀圖清晰呈現 BM25 與 KNN 在各項評估指標之差距。",
    "關聯知識圖譜 (Vis.js)：",
    "  - 將檢索結果轉化為網狀拓樸圖。",
    "  - 視覺化呈現「查詢字詞 -> 漏洞 CVE -> 受害框架」之共現關係 (Co-occurrence)。"
])

# --- Slide 8: 六、AI 加值模組 (RAG 與沙盤推演) ---
add_slide("六、AI 加值模組 (RAG 與沙盤推演)", [
    "模組一：多輪對話式 RAG 智慧問答",
    "  - 整合本地端 Qwen2.5 大型語言模型與 Elasticsearch 知識庫。",
    "  - 實作視覺化階段指示器（知識檢索 -> 上下文注入 -> 專家推理）。",
    "  - 透過系統提示詞工程，確保輸出繁體中文之結構化報告（成因、攻擊手法、修補建議），達成零幻覺生成。",
    "模組二：動態攻防沙盤推演",
    "  - 將靜態漏洞特徵，轉化為視覺化的三階段攻擊路徑演進圖，輔助資安決策。"
])

# --- Slide 9: 七、合法性與倫理反思 ---
add_slide("七、合法性與倫理反思", [
    "爬蟲合規性 (Compliance)：",
    "  - 鎖定美國政府開放領域 (Public Domain) 之 NVD 資料庫。",
    "  - 嚴格遵守 REST API 規範與速率限制 (Rate Limiting)，避免造成拒絕服務 (DoS)。",
    "資料著作權與隱私：",
    "  - 鑒於「商業資料庫爬蟲侵權」之司法案例，本系統堅持使用開源且允許自動化存取之情報來源。",
    "  - 資料內容僅涉及軟體弱點，無涉及任何個人隱私資料 (PII)。",
    "機敏資料保護：",
    "  - LLM 採用本地端部署 (Local Deployment)，確保企業在查詢機敏系統漏洞時，對話紀錄不外流至公有雲。"
])

# --- Slide 10: 結論與實務應用價值 ---
add_slide("結論與實務應用價值", [
    "系統貢獻：成功結合現代 IR 理論 (Hybrid Search) 與 Generative AI (RAG)，解決傳統資安檢索之痛點。",
    "實務落地價值：",
    "  - 具備自動化 PDF 安全性報告匯出功能。",
    "  - 將複雜的非結構化漏洞數據，轉化為主管與決策者可直接閱讀之威脅情報分析報告。",
    "未來展望：計畫進階整合 MITRE ATT&CK 戰術框架，並串接即時入侵偵測系統 (IDS) 達成主動防禦。"
])

# 儲存簡報
prs.save("期末簡報_陳柏璁.pptx")
print("✅ 成功生成簡報！請在目前資料夾查看 '期末簡報_陳柏璁.pptx'")