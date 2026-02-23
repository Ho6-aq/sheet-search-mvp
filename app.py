from fastapi import FastAPI
from fastapi.responses import HTMLResponse
import pandas as pd
import re

app = FastAPI()

def tokenize(text: str) -> list[str]:
    text = (text or "").lower()
    return re.findall(r"[0-9a-z가-힣]+", text)

# === 1) 서버 시작 시 한 번만 로드 (캐시) ===
DF_ALL = None
SERVERS = []

def load_xlsx_once():
    global DF_ALL, SERVERS
    xls = pd.ExcelFile("data.xlsx")
    SERVERS = xls.sheet_names[:]  # ["혈룡","청룡",...]

    frames = []
    for sname in SERVERS:
        df = pd.read_excel("data.xlsx", sheet_name=sname)
        df = df.dropna(how="all")
        df.columns = [str(c).strip() for c in df.columns]
        df["서버"] = sname
        frames.append(df)

    DF_ALL = pd.concat(frames, ignore_index=True)

@app.on_event("startup")
def on_startup():
    load_xlsx_once()

@app.get("/servers")
def get_servers():
    return {"servers": ["ALL"] + SERVERS}

HTML = """
<!doctype html>
<html lang="ko">
<head><meta charset="utf-8"/><title>시트 검색 MVP</title></head>
<body style="font-family:sans-serif; max-width:900px; margin:40px auto;">
  <h2>시트 검색 MVP (XLSX)</h2>
  <form id="f">
    <select id="server" style="padding:10px;">
      <option value="ALL">ALL</option>
    </select>
    <input id="q" style="width:60%; padding:10px;" placeholder="검색어 입력 (예: 오색복조리)"/>
    <button style="padding:10px;">검색</button>
  </form>
  <div id="out" style="margin-top:20px;"></div>

<script>
function esc(s){
  return (s ?? "").toString()
    .replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;");
}
function nl2br(s){
  return esc(s).replaceAll("\\n","<br>");
}

async function loadServers(){
  const r = await fetch('/servers');
  const data = await r.json();
  const sel = document.getElementById('server');
  sel.innerHTML = "";
  for(const s of data.servers){
    const opt = document.createElement('option');
    opt.value = s; opt.textContent = s;
    sel.appendChild(opt);
  }
}
loadServers();

document.getElementById('f').addEventListener('submit', async (e) => {
  e.preventDefault();
  const q = document.getElementById('q').value;
  const server = document.getElementById('server').value;
  const out = document.getElementById('out');
  out.innerHTML = "<div style='padding:12px;background:#f6f6f6;border-radius:10px;'>검색 중...</div>";

  try{
    const url = '/search?q=' + encodeURIComponent(q) + '&server=' + encodeURIComponent(server);
    const r = await fetch(url);
    const text = await r.text();
    if(!r.ok){
      out.innerHTML = "<div style='padding:12px;background:#fee;border:1px solid #f99;border-radius:10px;'>" +
        "HTTP " + r.status + "<br><pre style='white-space:pre-wrap;'>" + esc(text) + "</pre></div>";
      return;
    }
    const data = JSON.parse(text);
    const results = data.results || [];

    if(results.length === 0){
      out.innerHTML = "<div style='padding:12px;background:#f6f6f6;border-radius:10px;'>결과가 없습니다.</div>";
      return;
    }

    let html = "";
    for(const r of results){
      html += `
        <div style="border:1px solid #ddd;border-radius:12px;padding:14px;margin-bottom:12px;">
          <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;">
            <div style="font-weight:700;">#${r.rank}</div>
            <div style="padding:3px 8px;border-radius:999px;background:#f3f3f3;">${esc(r.server)}</div>
            <div style="color:#666;">${esc(r.date)}</div>
            <div style="color:#666;">캐릭터: <b>${esc(r.character)}</b></div>
            <div style="margin-left:auto;color:#666;">유사도: <b>${esc(r.similarity)}</b></div>
          </div>
          <hr style="border:none;border-top:1px solid #eee;margin:12px 0;">
          <div style="margin-bottom:10px;">
            <div style="font-weight:700;margin-bottom:6px;">문의 내용</div>
            <div style="white-space:normal;line-height:1.5;">${nl2br(r.question)}</div>
          </div>
          <div>
            <div style="font-weight:700;margin-bottom:6px;">회신 내용</div>
            <div style="white-space:normal;line-height:1.5;">${nl2br(r.answer)}</div>
          </div>
        </div>
      `;
    }
    out.innerHTML = html;
  }catch(err){
    out.innerHTML = "<div style='padding:12px;background:#fee;border:1px solid #f99;border-radius:10px;'>에러: " + esc(err) + "</div>";
  }
});
</script>
</body>
</html>
"""

@app.get("/", response_class=HTMLResponse)
def home():
    return HTML


@app.get("/search")
def search(q: str, top_k: int = 5, server: str = "ALL"):
    global DF_ALL
    if DF_ALL is None:
        return {"query": q, "server": server, "results": [], "note": "데이터 로딩 중입니다. 잠시 후 다시 시도해주세요."}

    col_server = "서버"
    col_date = "접수일"
    col_char = "캐릭터명"
    col_q = "문의 내용"
    col_a = "회신 내용"

    query_tokens = set(tokenize(q))
    if not query_tokens:
        return {"query": q, "server": server, "results": []}

    df = DF_ALL if server == "ALL" else DF_ALL[DF_ALL[col_server] == server]

    results = []
    for _, row in df.iterrows():
        doc = f"{row.get(col_q,'')} {row.get(col_a,'')}"
        doc_tokens = tokenize(doc)
        if not doc_tokens:
            continue
        overlap = sum(1 for t in query_tokens if t in doc_tokens)
        if overlap <= 0:
            continue
        score = overlap / max(len(query_tokens), 1)
        results.append({
            "rank": 0,
            "similarity": round(score, 4),
            "server": str(row.get(col_server, "")),
            "date": str(row.get(col_date, "")),
            "character": str(row.get(col_char, "")),
            "question": str(row.get(col_q, ""))[:300],
            "answer": str(row.get(col_a, ""))[:300],
        })

    results.sort(key=lambda x: x["similarity"], reverse=True)
    results = results[:top_k]
    for i, r in enumerate(results, start=1):
        r["rank"] = i
    return {"query": q, "server": server, "results": results}