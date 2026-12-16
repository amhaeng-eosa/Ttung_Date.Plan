"""앱에 나오는 가게마다 네이버 블로그 후기 글 수를 세서 data/shop_blog.json 에 저장 (판단용 정보).
키는 앱이 쓰는 것과 같은 '가게 이름 + 지역' 문자열. 값 [어림 전체 글 수, 최근 30일 글 수, 최근 글 날짜, 확인일].
- 검색어: 키 그대로 (블로그 검색 API, 최신순 100개)
- 최근 100개 중 제목·요약에 가게 이름(지점명 뺀 것)이 들어간 글만 셈 → 30일 글 수
- 전체 글 수는 API total × (100개 중 이름이 들어간 비율)로 어림
한 번 센 가게는 7일 뒤에 다시 셈(0건은 다음 날 다시). 체인점은 이름이 같아서 전체 지점 글이 합쳐질 수 있음. 하루 최대 MAX_CALLS(기본 3000)회. 키는 저장소 비밀값(NAVER_CLIENT_ID/SECRET)."""
import json, os, re, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9)); now = datetime.now(KST); today = now.strftime("%Y-%m-%d")
H = {"X-NCP-APIGW-API-KEY-ID": os.environ["NAVER_CLIENT_ID"], "X-NCP-APIGW-API-KEY": os.environ["NAVER_CLIENT_SECRET"]}
URL = "https://naverapihub.apigw.ntruss.com/search/v1/blog"
MAX = int(os.environ.get("MAX_CALLS", "3000"))
calls = 0
def search(q):
    global calls
    for i in range(3):
        try:
            calls += 1
            u = URL + "?" + urllib.parse.urlencode({"query": q, "display": 100, "sort": "date"})
            r = json.load(urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=20)); time.sleep(0.08); return r
        except urllib.error.HTTPError as e:
            print("HTTP", e.code, q)
            if e.code in (401, 403): raise SystemExit("auth error")
            if e.code == 429: time.sleep(5)
            else: time.sleep(2)
        except Exception as e:
            print("retry", q, e); time.sleep(3)
    return None

clean = lambda s: re.sub(r"<[^>]+>", "", s or "").replace("&amp;", "&")
norm = lambda s: re.sub(r"[\s\W_]", "", clean(s)).lower()
def base(n):
    t = n.split()
    return " ".join(t[:-1]) if len(t) > 1 and re.search(r"(점|본관|별관|직영|지점)$", t[-1]) else n
def addr_area(a):  # 앱 addrArea 와 같게
    t = (a or "").split()
    if len(t) < 2: return ""
    em = next((x for x in t[2:4] if re.search(r"[읍면]$", x)), None)
    if re.search(r"[시군]$", t[1]): return t[1] + (" " + em if em else "")
    return re.sub(r"특별시|광역시|특별자치시|특별자치도|도$", "", t[0]) + " " + t[1]
key = lambda *p: re.sub(r"\s+", " ", " ".join(p)).strip()
short = lambda area: area.replace("서울 ", "")
jl = lambda f: json.load(open(f, encoding="utf-8"))

shops = {}  # 키 → 가게 이름
for v in jl("data/eat.json")["d"].values():
    kk = v.get("kakao") or {}
    for i in kk.get("food", []) + kk.get("cafe", []) + v.get("items", []):
        shops[key(i["n"], addr_area(i.get("a", "")))] = i["n"]
for area, cells in jl("data/near.json")["d"].items():
    for rows in cells.values():
        for r in rows[:3]: shops[key(r[0], short(area))] = r[0]
for area, lst in jl("data/teat.json")["d"].items():
    for h in lst: shops[key(h["n"], short(area))] = h["n"]
for area, lst in jl("data/neweat.json")["d"].items():
    for h in lst: shops[key(h["n"], short(area))] = h["n"]
src = (open("index.html", encoding="utf-8").read() + "\n" + open("data/courses.js", encoding="utf-8").read())  # HOT은 12/16부터 data/courses.js
for m in re.finditer(r"\{n:'([^']+)',(?:q:'([^']+)',)?", src[src.find("const HOT=["):src.find("}];", src.find("const HOT=[")) + 3]):
    shops[key(m.group(2) or m.group(1))] = m.group(1)

try: old = jl("data/shop_blog.json")["d"]
except Exception: old = {}
out = {k: v for k, v in old.items() if k in shops}
due = sorted(shops, key=lambda k: out.get(k, [0, 0, "", ""])[3])  # 안 센 것·오래된 것부터
cut = (now - timedelta(days=7)).strftime("%Y-%m-%d"); d30 = (now - timedelta(days=30)).strftime("%Y%m%d")
done = 0
for k in due:
    if k in out and out[k][3] >= cut: continue
    if calls >= MAX: break
    nk = norm(base(shops[k]))
    # 검색어가 너무 자세하면(예: '성미식당 화성시 양감면') 글이 안 잡혀서, 0건이면 '이름 + 앞 지역 한 단어'로 한 번 더
    qs = [k] + ([f"{shops[k]} {k[len(shops[k]):].split()[0]}"] if len(k[len(shops[k]):].split()) > 1 else [])
    for q in qs:
        j = search(q)
        if j is None: break
        items = j.get("items", [])
        hit = [it for it in items if nk and nk in norm(it.get("title", "") + it.get("description", ""))]
        if hit: break
    if j is None: continue
    ratio = len(hit) / len(items) if items else 0
    total = round(j.get("total", 0) * ratio) if len(items) >= 100 else len(hit)
    # 0건은 확인일을 비워 두어 다음 실행 때 다시 셈
    out[k] = [total, sum(it.get("postdate", "") >= d30 for it in hit), max((it.get("postdate", "") for it in hit), default=""), today if total else ""]
    done += 1
print("shop_blog:", len(shops), "shops,", done, "counted,", calls, "calls,", sum(1 for k in shops if k in out), "have data")
json.dump({"date": today, "d": out}, open("data/shop_blog.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
