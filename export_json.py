import pandas as pd
import json
from pathlib import Path

INPUT_XLSX = "data.xlsx"
OUT_DIR = Path("web")
OUT_PATH = OUT_DIR / "data.json"

OUT_DIR.mkdir(exist_ok=True)

xls = pd.ExcelFile(INPUT_XLSX)
all_rows = []

for server in xls.sheet_names:
    df = pd.read_excel(INPUT_XLSX, sheet_name=server)
    df = df.dropna(how="all")
    df.columns = [str(c).strip() for c in df.columns]
    df["서버"] = server

    for _, r in df.iterrows():
        all_rows.append({
            "서버": str(r.get("서버", "")),
            "접수일": str(r.get("접수일", "")),
            "아이디": str(r.get("아이디", "")),
            "캐릭터명": str(r.get("캐릭터명", "")),
            "문의 내용": str(r.get("문의 내용", "")),
            "회신 내용": str(r.get("회신 내용", "")),
            "처리일": str(r.get("처리일", "")),
        })

with open(OUT_PATH, "w", encoding="utf-8") as f:
    json.dump(all_rows, f, ensure_ascii=False)

print("OK rows:", len(all_rows))
print("Saved:", OUT_PATH)