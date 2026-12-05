"""앱이 네이버지도로 넘기는 가게 검색어를 네이버 지역검색으로 하나씩 확인해서 data/naver_q.json 에 저장.
- 검색어(앱이 만드는 것과 똑같이)로 찾았을 때 결과 이름에 가게 이름이 있으면 통과
- 안 나오면 '이름+시/구', '이름+도로명', '이름만', '지점명 뺀 이름+지역' 순으로 바꿔 보고 처음 나온 검색어를 기록
- 다 안 나오면 None(앱은 원래 검색어 그대로). 한 번 확인한 건 30일 동안 다시 안 봄.
키는 저장소 비밀값(NAVER_CLIENT_ID/SECRET)."""
import json, os, re, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9)); today = datetime.now(KST).strftime("%Y-%m-%d")
H = {"X-NCP-APIGW-API-KEY-ID": os.environ["NAVER_CLIENT_ID"], "X-NCP-APIGW-API-KEY": os.environ["NAVER_CLIENT_SECRET"]}
URL = "https://naverapihub.apigw.ntruss.com/search/v1/local"
LIMIT = int(os.environ.get("CHECK_LIMIT", "6000"))
calls = 0
def search(q):
    global calls
    if calls >= LIMIT: return None
    for i in range(3):
        try:
            calls += 1
            u = URL + "?" + urllib.parse.urlencode({"query": q, "display": 5})
            r = json.load(urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=20)).get("items", [])
            time.sleep(0.1); return r
        except urllib.error.HTTPError as e:
            print("HTTP", e.code, q)
            if e.code in (401, 403): raise SystemExit("auth error")
            time.sleep(2)
        except Exception as e:
            print("retry", q, e); time.sleep(3)
    return None

clean = lambda s: re.sub(r"<[^>]+>", "", s or "").replace("&amp;", "&")
norm = lambda s: re.sub(r"[\s\W_]", "", clean(s)).lower()
def base(n):  # 지점명 뗀 이름: '명동교자 분점' → '명동교자', '진옥화할매원조닭한마리 본점' → '진옥화할매원조닭한마리'
    t = n.split()
    return " ".join(t[:-1]) if len(t) > 1 and re.search(r"(점|본관|별관|직영|지점)$", t[-1]) else n
def hit(items, n):
    k = norm(base(n))
    return any(k and (k in norm(it.get("title")) or norm(it.get("title")) in k and len(norm(it.get("title"))) >= 3) for it in items or [])

# 앱 addrArea 와 같게
def addr_area(a):
    t = (a or "").split()
    if len(t) < 2: return ""
    em = next((x for x in t[2:4] if re.search(r"[읍면]$", x)), None)
    if re.search(r"[시군]$", t[1]): return t[1] + (" " + em if em else "")
    return re.sub(r"특별시|광역시|특별자치시|특별자치도|도$", "", t[0]) + " " + t[1]
def road(a):
    return next((x for x in (a or "").split() if re.search(r"(로|길)$", x) and not re.search(r"[시군구]$", x)), "")
def city(a):
    t = (a or "").split()
    return t[1] if len(t) > 1 else ""

jl = lambda f: json.load(open(f, encoding="utf-8"))
todo = {}  # 앱 검색어 → (이름, 대체 검색어 후보들)
def add(q, n, alts):
    q = q.strip()
    if q and q not in todo: todo[q] = (n, [x.strip() for x in alts if x and x.strip()])

eat = jl("data/eat.json")["d"]
for v in eat.values():
    kk = v.get("kakao") or {}
    for i in kk.get("food", []) + kk.get("cafe", []) + v.get("items", []):
        a = i.get("a", ""); n = i["n"]
        add(f"{n} {addr_area(a)}", n, [f"{n} {city(a)}", f"{n} {road(a)}", n, f"{base(n)} {city(a)}"])
short = lambda area: area.replace("서울 ", "")
for area, lst in jl("data/teat.json")["d"].items():
    for h in lst:
        add(f"{h['n']} {short(area)}", h["n"], [f"{h['n']} {road(h.get('a',''))}", f"{h['n']} {city(h.get('a',''))}", h["n"]])
for area, lst in jl("data/neweat.json")["d"].items():
    for h in lst:
        add(f"{h['n']} {short(area)}", h["n"], [f"{h['n']} {road(h.get('a',''))}", h["n"], f"{base(h['n'])} {short(area)}"])
try: nn = jl("data/naver_near.json")["d"]
except Exception: nn = {}
for area, cells in jl("data/near.json")["d"].items():
    for mi, rows in cells.items():
        if nn.get(area, {}).get(mi): continue  # 네이버 결과가 있는 칸은 카카오 목록을 안 씀
        for r in rows[:3]:
            add(f"{r[0]} {short(area)}", r[0], [f"{r[0]} {r[3]}", r[0], f"{base(r[0])} {short(area)}"])
for area, cells in nn.items():
    for rows in cells.values():
        for r in rows[:3]:
            add(f"{r[0]} {short(area)}", r[0], [f"{r[0]} {r[2]}", r[0]])
src = open("index.html", encoding="utf-8").read()
for m in re.finditer(r"\{n:'([^']+)',(?:q:'([^']+)',)?", src[src.find("const HOT=["):src.find("const hotUrl")]):
    add(m.group(2) or m.group(1), m.group(1), [m.group(1)])

try: old = jl("data/naver_q.json")
except Exception: old = {"d": {}, "checked": {}}
out, checked = old.get("d", {}), old.get("checked", {})
cut = (datetime.now(KST) - timedelta(days=30)).strftime("%Y-%m-%d")
stat = {"ok": 0, "fixed": 0, "miss": 0, "skip": 0}
for q, (n, alts) in todo.items():
    if checked.get(q, "") >= cut: stat["skip"] += 1; continue
    r = search(q)
    if r is None: break
    if hit(r, n):
        out.pop(q, None); stat["ok"] += 1
    else:
        best = None
        for a in dict.fromkeys(alts):
            if a == q: continue
            r2 = search(a)
            if r2 is None: break
            if hit(r2, n): best = a; break
        out[q] = best; stat["fixed" if best else "miss"] += 1
    checked[q] = today
checked = {k: v for k, v in checked.items() if k in todo}
out = {k: v for k, v in out.items() if k in todo}
print("naver_check:", len(todo), "queries", stat, "calls", calls)
print("miss sample:", [k for k, v in out.items() if v is None][:30])
json.dump({"date": today, "d": out, "checked": checked}, open("data/naver_q.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
