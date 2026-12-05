"""뭐 먹지: 동네×메뉴마다 네이버 지역검색(NAVER API HUB) 리뷰 많은 순 상위 5곳을 data/naver_near.json 에 저장.
메뉴 목록(MENUS)·동네 좌표(AREA_XY)는 앱 index.html 에서 읽어서 앱과 순서가 같음.
동네 중심에서 5km 넘는 곳은 버림. 하루 약 550회 호출(한도 25,000). 키는 저장소 비밀값(NAVER_CLIENT_ID/SECRET)."""
import json, math, os, re, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
H = {"X-NCP-APIGW-API-KEY-ID": os.environ["NAVER_CLIENT_ID"], "X-NCP-APIGW-API-KEY": os.environ["NAVER_CLIENT_SECRET"]}
URL = "https://naverapihub.apigw.ntruss.com/search/v1/local"
src = open("index.html", encoding="utf-8").read()
MENUS = re.findall(r"\['[^']+','([^']+)'\]", re.search(r"const MENUS=\[(.*?)\];", src, re.S).group(1))
AREA_XY = {a: (float(y), float(x)) for a, y, x in re.findall(r"'([^']+)':\[([\d.]+),([\d.]+)\]", re.search(r"const AREA_XY=\{(.*?)\};", src, re.S).group(1))}
QK = dict(re.findall(r"'([^']+)':'([^']+)'", re.search(r"const QK=\{(.*?)\};", src, re.S).group(1)))
assert len(MENUS) > 30 and len(AREA_XY) >= 10, (len(MENUS), len(AREA_XY))
clean = lambda s: re.sub(r"<[^>]+>", "", s or "").replace("&amp;", "&").replace("&quot;", '"').replace("&#39;", "'").strip()

def km(a, b):
    r = math.pi / 180; dl = (b[0] - a[0]) * r; dg = (b[1] - a[1]) * r
    h = math.sin(dl / 2) ** 2 + math.cos(a[0] * r) * math.cos(b[0] * r) * math.sin(dg / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))

def coord(v):
    v = float(v)
    return v / 1e7 if v > 1000 else v

calls = 0
def search(q):
    global calls
    for i in range(3):
        try:
            calls += 1
            u = URL + "?" + urllib.parse.urlencode({"query": q, "display": 5, "sort": "comment"})
            return json.load(urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=20)).get("items", [])
        except urllib.error.HTTPError as e:
            print("HTTP", e.code, q, e.read()[:200].decode("utf-8", "replace"))
            if e.code in (401, 403): raise SystemExit("auth error")
            time.sleep(2)
        except Exception as e:
            print("retry", q, e); time.sleep(3)
    return None

out, empty = {}, 0
for area, c in AREA_XY.items():
    aq = area.replace("서울 ", "")
    out[area] = {}
    for i, m in enumerate(MENUS):
        kw = QK.get(m, m.split("·")[0])
        items = search(f"{aq} {kw}")
        rows = []
        for it in items or []:
            try: y, x = coord(it["mapy"]), coord(it["mapx"])
            except Exception: continue
            d = km(c, (y, x))
            if d > 5: continue
            addr = it.get("roadAddress") or it.get("address") or ""
            addr = re.sub(r"^\S+(특별시|광역시|도|특별자치시|특별자치도)\s+\S+[시군구]\s+(\S+구\s+)?", "", addr)
            rows.append([clean(it.get("title")), (it.get("category") or "").split(">")[-1], addr, round(y, 6), round(x, 6), round(d * 1000)])
        if rows: out[area][str(i)] = rows
        else: empty += 1
        time.sleep(0.12)

n = sum(len(v) for v in out.values())
print("naver_near: cells", n, "empty", empty, "calls", calls)
if n < len(AREA_XY) * len(MENUS) * 0.3:
    raise SystemExit("too few results, keeping old file")
os.makedirs("data", exist_ok=True)
json.dump({"date": datetime.now(KST).strftime("%Y-%m-%d"), "src": "네이버 지역검색(리뷰 많은 순)", "d": out},
          open("data/naver_near.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
