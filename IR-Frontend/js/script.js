let myPieChart = null,
  myEvalChart = null,
  myTrendChart = null,
  networkGraph = null;
let globalBm25 = [],
  globalKnn = [],
  chatHistories = {};
let pageState = { bm25: 1, knn: 1, pageSize: 5 };

window.addEventListener("DOMContentLoaded", async () => {
  try {
    const response = await fetch("http://127.0.0.1:8000/api/frameworks");
    const frameworks = await response.json();
    const select = document.getElementById("fwFilter");
    frameworks.forEach((fw) => {
      const option = document.createElement("option");
      option.value = fw;
      option.textContent = fw;
      select.appendChild(option);
    });
  } catch (e) {
    console.error("無法自動取得框架列表:", e);
  }
});

function switchTab(tabId, btnElement) {
  document
    .querySelectorAll(".tab-content")
    .forEach((t) => t.classList.remove("active"));
  document
    .querySelectorAll(".tab-btn")
    .forEach((b) => b.classList.remove("active"));
  document.getElementById(tabId).classList.add("active");
  btnElement.classList.add("active");

  if (tabId === "dashboardTab") {
    if (myPieChart) myPieChart.resize();
    if (myTrendChart) myTrendChart.resize();
    if (myEvalChart) myEvalChart.resize();
  } else if (tabId === "graphTab" && networkGraph) {
    networkGraph.fit();
  }
}

function toggleChip(chip) {
  chip.classList.toggle("active");
  chip.classList.toggle("inactive");
}

function toggleCard(header) {
  const body = header.nextElementSibling;
  const isExpanding = body.style.display !== "block";
  body.style.display = isExpanding ? "block" : "none";
  if (isExpanding) {
    const uid = body
      .querySelector(".sandbox-route")
      .getAttribute("id")
      .replace("path-", "");
    startSandboxSimulation(uid);
  }
}

function startSandboxSimulation(uid) {
  const nodes = [
    document.getElementById(`n1-${uid}`),
    document.getElementById(`n2-${uid}`),
    document.getElementById(`n3-${uid}`),
  ];
  let step = 0;
  nodes.forEach((n) => {
    if (n) n.classList.remove("active");
  });
  if (nodes[0]) nodes[0].classList.add("active");

  const interval = setInterval(() => {
    nodes.forEach((n) => {
      if (n) n.classList.remove("active");
    });
    step = (step + 1) % 3;
    if (nodes[step]) nodes[step].classList.add("active");
    else clearInterval(interval);
  }, 2000);

  const checkVisible = setInterval(() => {
    const panel = document.getElementById(`path-${uid}`);
    if (panel && panel.style.display === "none") {
      clearInterval(interval);
      clearInterval(checkVisible);
    }
  }, 1000);
}

async function getSuggestions() {
  const query = document.getElementById("searchInput").value;
  if (!query) return;
  const btn = document.getElementById("expandBtn");
  btn.innerText = "⏳ 比對中...";
  btn.disabled = true;
  try {
    const res = await fetch("http://127.0.0.1:8000/api/expand", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query }),
    });
    const data = await res.json();
    if (data.suggestions.length) {
      document.getElementById("suggestionList").innerHTML = data.suggestions
        .map(
          (t) =>
            `<div class="chip active" data-term="${t}" onclick="toggleChip(this)">+ ${t}</div>`,
        )
        .join("");
      document.getElementById("suggestionBox").style.display = "block";
    }
  } catch (e) {
    console.error(e);
  } finally {
    btn.innerText = "💡 AI 語意擴展";
    btn.disabled = false;
  }
}

function renderPaginatedList(type) {
  const dataList = type === "bm25" ? globalBm25 : globalKnn;
  const currentPage = pageState[type];
  const startIndex = (currentPage - 1) * pageState.pageSize;
  const slicedData = dataList.slice(
    startIndex,
    startIndex + pageState.pageSize,
  );

  const resultContainer = document.getElementById(`${type}Results`);
  const theme = type === "bm25" ? "bm25-theme" : "knn-theme";

  if (dataList.length === 0) {
    resultContainer.innerHTML = '<div class="empty-state">查無篩選結果</div>';
    document.getElementById(`${type}Pagination`).innerHTML = "";
    return;
  }

  resultContainer.innerHTML = renderHTML(slicedData, theme, type);
  buildPaginationUI(type, dataList.length);
}

function buildPaginationUI(type, totalItems) {
  const totalPages = Math.ceil(totalItems / pageState.pageSize);
  const container = document.getElementById(`${type}Pagination`);
  const curr = pageState[type];

  if (totalPages <= 1) {
    container.innerHTML = "";
    return;
  }

  let html = `<button class="page-btn" ${curr === 1 ? "disabled" : ""} onclick="changePage('${type}', ${curr - 1})">上一頁</button>`;
  for (let i = 1; i <= totalPages; i++) {
    html += `<button class="page-btn ${curr === i ? "active" : ""}" onclick="changePage('${type}', ${i})">${i}</button>`;
  }
  html += `<button class="page-btn" ${curr === totalPages ? "disabled" : ""} onclick="changePage('${type}', ${curr + 1})">下一頁</button>`;
  container.innerHTML = html;
}

function changePage(type, newPage) {
  pageState[type] = newPage;
  renderPaginatedList(type);
}

async function performSearch() {
  let baseQuery = document.getElementById("searchInput").value;
  if (!baseQuery) return;

  const chips = document.querySelectorAll(".chip.active");
  if (chips.length)
    baseQuery +=
      " " +
      Array.from(chips)
        .map((c) => c.getAttribute("data-term"))
        .join(" ");

  const minCvss = parseFloat(document.getElementById("cvssFilter").value);
  const framework = document.getElementById("fwFilter").value;
  const searchBtn = document.getElementById("searchBtn");
  searchBtn.innerText = "🔍 檢索中...";
  searchBtn.disabled = true;

  try {
    const res = await fetch("http://127.0.0.1:8000/api/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        query: baseQuery,
        min_cvss: minCvss,
        framework: framework,
      }),
    });
    const data = await res.json();
    globalBm25 = data.bm25_results;
    globalKnn = data.knn_results;

    pageState.bm25 = 1;
    pageState.knn = 1;
    renderPaginatedList("bm25");
    renderPaginatedList("knn");

    document.getElementById("bm25Count").innerText =
      `共找到 ${globalBm25.length} 筆`;
    document.getElementById("knnCount").innerText =
      `共找到 ${globalKnn.length} 筆`;

    updateHybrid();
    drawGraph(baseQuery, globalBm25, globalKnn);
    renderPieChart(data.aggregations);
    renderTrendChart(data.trend_aggregations);

    if (data.evaluation.has_ground_truth) {
      document.getElementById("evalChartContainer").style.display = "block";
      renderEvalChart(data.evaluation.bm25, data.evaluation.knn);
    } else {
      document.getElementById("evalChartContainer").style.display = "none";
    }
  } catch (e) {
    console.error(e);
  } finally {
    searchBtn.innerText = "開始檢索";
    searchBtn.disabled = false;
  }
}

function updateHybrid() {
  const alpha = parseFloat(document.getElementById("hybridSlider").value);
  document.getElementById("alphaValue").innerText = alpha.toFixed(1);

  const normalize = (list) => {
    if (!list.length) return {};
    const scores = list.map((i) => i.raw_score);
    const maxS = Math.max(...scores),
      minS = Math.min(...scores);
    let dict = {};
    list.forEach((i) => {
      dict[i.cve_id] = {
        ...i,
        norm: maxS === minS ? 1 : (i.raw_score - minS) / (maxS - minS),
      };
    });
    return dict;
  };

  const bm25Dict = normalize(globalBm25),
    knnDict = normalize(globalKnn);
  let merged = {};
  globalBm25.forEach((i) => (merged[i.cve_id] = i));
  globalKnn.forEach((i) => (merged[i.cve_id] = i));

  let hybridList = Object.values(merged).map((item) => {
    const bScore = bm25Dict[item.cve_id] ? bm25Dict[item.cve_id].norm : 0;
    const kScore = knnDict[item.cve_id] ? knnDict[item.cve_id].norm : 0;
    return {
      ...item,
      hybrid_score: ((1 - alpha) * bScore + alpha * kScore).toFixed(3),
    };
  });

  hybridList.sort((a, b) => b.hybrid_score - a.hybrid_score);
  document.getElementById("hybridResults").innerHTML = hybridList.length
    ? renderHTML(hybridList.slice(0, 10), "hybrid-theme", "hyb", true)
    : '<div class="empty-state">無可供重排之數據</div>';
}

function drawGraph(query, bm25, knn) {
  const container = document.getElementById("networkGraph");
  let nodes = new vis.DataSet([
    {
      id: "Q",
      label: "查詢核心項目",
      shape: "star",
      color: "#f59e0b",
      font: { size: 14, bold: true },
    },
  ]);
  let edges = new vis.DataSet();
  let added = new Set(),
    frameworks = new Set();

  [...bm25.slice(0, 4), ...knn.slice(0, 4)].forEach((item) => {
    if (!added.has(item.cve_id)) {
      nodes.add({
        id: item.cve_id,
        label: item.cve_id,
        shape: "box",
        color: "#f8fafc",
      });
      edges.add({ from: "Q", to: item.cve_id, color: "#cbd5e1" });
      frameworks.add(item.framework_tag);
      added.add(item.cve_id);
      edges.add({
        from: item.cve_id,
        to: "FW_" + item.framework_tag,
        color: "#93c5fd",
      });
    }
  });

  frameworks.forEach((fw) => {
    nodes.add({
      id: "FW_" + fw,
      label: fw,
      shape: "circle",
      color: "#2563eb",
      font: { color: "white" },
    });
  });
  if (networkGraph) networkGraph.destroy();
  networkGraph = new vis.Network(
    container,
    { nodes, edges },
    { physics: { stabilization: true } },
  );
}

function initChat(cve_id, safeDesc, btn, uid) {
  btn.style.display = "none";
  document.getElementById(`chat-${uid}`).style.display = "flex";
  chatHistories[uid] = [];
  sendChatMessage(
    uid,
    cve_id,
    decodeURIComponent(escape(atob(safeDesc))),
    "請依據範本分析此漏洞特徵與修補指南。",
  );
}

// ─── 完美串流版：支援伺服器真實推播 ───
async function sendChatMessage(uid, cve_id, desc, msg) {
  const historyBox = document.getElementById(`history-${uid}`);
  if (chatHistories[uid].length > 0) {
    historyBox.innerHTML += `<div class="chat-bubble bubble-user">${msg}</div>`;
    historyBox.scrollTop = historyBox.scrollHeight;
  }

  const loadingId = `load-${Date.now()}`;
  if (chatHistories[uid].length === 0) {
    historyBox.innerHTML += `
            <div id="${loadingId}" class="chat-bubble bubble-ai" style="width: 100%;">
                <div class="step-loader" style="font-size: 0.9rem; color: #475569; line-height: 2;">
                    <div id="step1-${loadingId}" class="step" style="color: #94a3b8;">⏳ [步驟 1/3] 等待伺服器排程...</div>
                    <div id="step2-${loadingId}" class="step" style="color: #94a3b8;">⏳ [步驟 2/3] 等待上下文注入...</div>
                    <div id="step3-${loadingId}" class="step" style="color: #94a3b8;">⏳ [步驟 3/3] 等待 LLM 推理...</div>
                </div>
            </div>`;
  } else {
    historyBox.innerHTML += `<div id="${loadingId}" class="chat-bubble bubble-ai">⏳ 正在與伺服器通訊...</div>`;
  }
  historyBox.scrollTop = historyBox.scrollHeight;

  try {
    const res = await fetch("http://127.0.0.1:8000/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        cve_id: cve_id,
        description: desc,
        message: msg,
        history: chatHistories[uid],
      }),
    });

    if (!res.ok) throw new Error("API 回應異常");
    const reader = res.body.getReader();
    const decoder = new TextDecoder("utf-8");

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      const chunk = decoder.decode(value, { stream: true });
      const lines = chunk.split("\n").filter((line) => line.trim() !== "");

      for (let line of lines) {
        const data = JSON.parse(line);
        if (chatHistories[uid].length === 0 && data.status.startsWith("step")) {
          const s1 = document.getElementById(`step1-${loadingId}`);
          const s2 = document.getElementById(`step2-${loadingId}`);
          const s3 = document.getElementById(`step3-${loadingId}`);
          if (data.status === "step1") {
            s1.innerHTML = "⏳ [步驟 1/3] " + data.message;
            s1.style.color = "#2563eb";
            s1.style.fontWeight = "bold";
            s1.style.animation = "pulse 1.5s infinite";
          } else if (data.status === "step2") {
            s1.innerHTML = "✅ [步驟 1/3] 背景知識庫檢索與向量比對完成";
            s1.style.color = "#10b981";
            s1.style.fontWeight = "normal";
            s1.style.animation = "none";
            s2.innerHTML = "⏳ [步驟 2/3] " + data.message;
            s2.style.color = "#2563eb";
            s2.style.fontWeight = "bold";
            s2.style.animation = "pulse 1.5s infinite";
          } else if (data.status === "step3") {
            s2.innerHTML = "✅ [步驟 2/3] 知識上下文成功注入 Qwen2.5";
            s2.style.color = "#10b981";
            s2.style.fontWeight = "normal";
            s2.style.animation = "none";
            s3.innerHTML = "✍️ [步驟 3/3] " + data.message;
            s3.style.color = "#2563eb";
            s3.style.fontWeight = "bold";
            s3.style.animation = "pulse 1.5s infinite";
          }
        } else if (chatHistories[uid].length > 0 && data.status === "step3") {
          document.getElementById(loadingId).innerHTML =
            "⏳ Qwen2.5 專家大腦推理中...";
        }

        if (data.status === "done") {
          chatHistories[uid].push({ role: "user", content: msg });
          chatHistories[uid].push({ role: "assistant", content: data.reply });
          document.getElementById(loadingId).remove();
          historyBox.innerHTML += `<div class="chat-bubble bubble-ai markdown-body">${marked.parse(data.reply)}</div>`;
          historyBox.scrollTop = historyBox.scrollHeight;
        } else if (data.status === "error") {
          document.getElementById(loadingId).innerHTML = `❌ ${data.reply}`;
        }
      }
    }
  } catch (e) {
    document.getElementById(loadingId).innerHTML =
      "❌ 本地語言模型端點連線逾時或通訊中斷。";
  }
}

function handleChatEnter(e, uid, cve, desc) {
  if (e.key === "Enter") {
    const input = document.getElementById(`input-${uid}`);
    if (!input.value.trim()) return;
    sendChatMessage(uid, cve, desc, input.value.trim());
    input.value = "";
  }
}

async function exportPDFReport() {
  const element = document.getElementById("pdfExportArea");
  const canvases = element.querySelectorAll("canvas");
  const tempImages = [];
  canvases.forEach((canvas) => {
    const img = document.createElement("img");
    img.src = canvas.toDataURL("image/png", 1.0);
    img.style.width = "100%";
    img.style.height = "300px";
    img.style.objectFit = "contain";
    tempImages.push({ parent: canvas.parentNode, canvas: canvas, img: img });
    canvas.style.display = "none";
    canvas.parentNode.appendChild(img);
  });

  const opt = {
    margin: 10,
    filename: "資安威脅情報分析報告.pdf",
    image: { type: "jpeg", quality: 1.0 },
    html2canvas: {
      scale: 2,
      useCORS: true,
      logging: false,
      onclone: (doc) => {
        doc.querySelectorAll("img").forEach((i) => (i.style.height = "300px"));
      },
    },
    jsPDF: { unit: "mm", format: "a4", orientation: "portrait" },
  };

  html2pdf()
    .set(opt)
    .from(element)
    .save()
    .then(() => {
      tempImages.forEach((item) => {
        item.img.remove();
        item.canvas.style.display = "block";
      });
    });
}

function renderHTML(list, theme, prefix, isHybrid = false) {
  return list
    .map((item) => {
      const safeDesc = btoa(unescape(encodeURIComponent(item.description)));
      const uid = `${prefix}-${item.cve_id}`;
      const label = isHybrid
        ? `融合分數: ${item.hybrid_score}`
        : item.similarity_score
          ? `相似度: ${item.similarity_score}`
          : `得分: ${item.raw_score.toFixed(2)}`;
      return `
        <div class="result-card ${theme}">
            <div class="card-header" onclick="toggleCard(this)">
                <div>
                    <h3>${item.cve_id} <span style="font-size:0.8rem; color:#64748b;">${label}</span></h3>
                    <div class="meta-group"><span class="tag">${item.framework_tag}</span><span class="tag tag-danger">CVSS: ${item.cvss_score}</span></div>
                </div>
                <div>▼</div>
            </div>
            <div class="card-body">
                <div class="sandbox-title">🧬 漏洞虛擬攻防沙盤推演：</div>
                <div class="sandbox-route" id="path-${uid}">
                    <div class="node" id="n1-${uid}">1. 外部惡意探測</div><span class="arrow">➔</span>
                    <div class="node" id="n2-${uid}">2. 繞過驗證點</div><span class="arrow">➔</span>
                    <div class="node" id="n3-${uid}">3. 提權脫庫/RCE</div>
                </div>
                <p class="desc-text"><strong>英文文獻描述：</strong>${item.description}</p>
                <button class="rag-trigger" onclick="initChat('${item.cve_id}', '${safeDesc}', this, '${uid}')">💬 與 AI 深度審查此漏洞</button>
                <div id="chat-${uid}" class="chat-panel">
                    <div id="history-${uid}" class="chat-history"></div>
                    <div class="chat-input-area">
                        <input type="text" id="input-${uid}" placeholder="向 Qwen2.5 追問防禦策略或弱點修補程式範例..." onkeypress="handleChatEnter(event, '${uid}', '${item.cve_id}', '${safeDesc}')">
                    </div>
                </div>
            </div>
        </div>`;
    })
    .join("");
}

function renderPieChart(data) {
  const ctx = document.getElementById("frameworkChart").getContext("2d");
  if (myPieChart) myPieChart.destroy();
  myPieChart = new Chart(ctx, {
    type: "doughnut",
    data: {
      labels: data.map((b) => b.key),
      datasets: [
        {
          data: data.map((b) => b.doc_count),
          backgroundColor: [
            "#3b82f6",
            "#ef4444",
            "#10b981",
            "#f59e0b",
            "#6366f1",
          ],
        },
      ],
    },
    options: {
      maintainAspectRatio: false,
      plugins: { legend: { position: "bottom" } },
    },
  });
}

function renderTrendChart(data) {
  const ctx = document.getElementById("trendChart").getContext("2d");
  if (myTrendChart) myTrendChart.destroy();
  const vd = data.filter((b) => b.doc_count > 0);
  myTrendChart = new Chart(ctx, {
    type: "line",
    data: {
      labels: vd.map((b) => b.key_as_string),
      datasets: [
        {
          data: vd.map((b) => b.doc_count),
          borderColor: "#8b5cf6",
          backgroundColor: "rgba(139,92,246,0.1)",
          fill: true,
          tension: 0.3,
        },
      ],
    },
    options: {
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
    },
  });
}

function renderEvalChart(bm25, knn) {
  const ctx = document.getElementById("evalChart").getContext("2d");
  if (myEvalChart) myEvalChart.destroy();
  myEvalChart = new Chart(ctx, {
    type: "bar",
    data: {
      labels: [
        "Precision (查準率)",
        "Recall (查全率)",
        "F1-Score",
        "MAP (平均準確率)",
      ],
      datasets: [
        {
          label: "傳統 BM25",
          data: [bm25.precision, bm25.recall, bm25.f1, bm25.map],
          backgroundColor: "#3b82f6",
        },
        {
          label: "AI 語意 KNN",
          data: [knn.precision, knn.recall, knn.f1, knn.map],
          backgroundColor: "#10b981",
        },
      ],
    },
    options: { maintainAspectRatio: false, scales: { y: { max: 1 } } },
  });
}
