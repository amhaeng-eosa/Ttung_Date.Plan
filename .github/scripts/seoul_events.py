"""서울시 문화행사 정보(서울 열린데이터광장)를 받아 data/seoul-events.json 으로 저장.
키는 저장소 비밀값 SEOUL_API_KEY 에서만 읽고, 파일에는 넣지 않음."""
import json, os, sys, time, urllib.request
from datetime import datetime, timedelta, timezone

KEY = os.environ.get("SEOUL_API_KEY", "").strip()
if not KEY:
    sys.exit("SEOUL_API_KEY 비밀값이 없어요")
KST = timezone(timedelta(hours=9))
today = datetime.now(KST).strftime("%Y-%m-%d")
KEEP = ["CODENAME", "GUNAME", "TITLE", "DATE", "PLACE", "ORG_NAME", "USE_TRGT",
        "USE_FEE", "IS_FREE", "STRTDATE", "END_DATE", "ORG_LINK", "HMPG_ADDR",
        "MAIN_IMG", "LAT", "LOT", "RGSTDATE"]

def page(a, b):
    url = f"http://openapi.seoul.go.kr:8088/{KEY}/json/culturalEventInfo/{a}/{b}/"
    for i in range(4):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                d = json.load(r)
            break
        except (OSError, ValueError) as e:
            if i == 3:
                sys.exit(f"API 응답을 못 받았어요 ({a}~{b}): {e}")
            print(f"API 응답 이상 ({a}~{b}), {(i + 1) * 20}초 뒤 다시 시도: {e}")
            time.sleep((i + 1) * 20)
    body = d.get("culturalEventInfo")
    if not body:
        sys.exit("API 오류: " + json.dumps(d.get("RESULT", d), ensure_ascii=False)[:300])
    return body

first = page(1, 1000)
total = int(first["list_total_count"])
rows = list(first["row"])
a = 1001
while a <= total and a <= 50000:
    rows += page(a, a + 999)["row"]
    a += 1000

events = []
for r in rows:
    end = (r.get("END_DATE") or "")[:10]
    if end and end < today:
        continue
    events.append({k: (r.get(k) or "").strip() if isinstance(r.get(k), str) else r.get(k) for k in KEEP})
events.sort(key=lambda e: (e["STRTDATE"] or "", e["TITLE"]))

os.makedirs("data", exist_ok=True)
out = {"source": "서울 열린데이터광장 서울시 문화행사 정보",
       "source_url": "https://data.seoul.go.kr/dataList/OA-15486/S/1/datasetView.do",
       "fetched": datetime.now(KST).strftime("%Y-%m-%d %H:%M KST"),
       "total_in_api": total, "count": len(events), "events": events}
with open("data/seoul-events.json", "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=0)
print(f"{len(events)} events (of {total}) saved")
