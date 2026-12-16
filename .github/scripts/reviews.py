"""코스별 네이버 블로그 후기 후보(제목·요약문·링크)를 모아 data/reviews.json 에 저장. 좋았던 점·아쉬운 점 한 줄은 아침 작업이 이 후보를 읽고 요약(원문 링크 포함)해 앱 데이터 review_sum.json 에 씀.
- 앱 index.html 의 코스 목록(P)과 근거 장소 이름(VER/SRC)으로 '<장소> 후기'를 검색(NAVER API HUB 블로그 검색, 관련도순 50개)
- 협찬·체험단 글은 빼고 최근 1년 글만, 장소 이름이 제목에 있고 좋았다/아쉬웠다 단서가 있는 글을 앞에 둠(코스당 12개) 키는 저장소 비밀값(NAVER_CLIENT_ID/SECRET)."""
import json, os, re, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
now = datetime.now(KST)
H = {"X-NCP-APIGW-API-KEY-ID": os.environ["NAVER_CLIENT_ID"], "X-NCP-APIGW-API-KEY": os.environ["NAVER_CLIENT_SECRET"]}
BASE = "https://naverapihub.apigw.ntruss.com"
calls = 0

def blog(q, sort="sim"):
    global calls
    url = BASE + "/search/v1/blog?" + urllib.parse.urlencode({"query": q, "display": 50, "sort": sort})
    for i in range(3):
        try:
            calls += 1
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=30))
        except urllib.error.HTTPError as e:
            print("HTTP", e.code, q, e.read()[:200].decode("utf-8", "replace")); time.sleep(2)
            if e.code in (401, 403): raise SystemExit("auth error")
        except Exception as e:
            print("retry", q, e); time.sleep(3)
    return None

def clean(s):
    s = re.sub(r"<[^>]+>", "", s or "")
    for a, b in (("&quot;", '"'), ("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&apos;", "'"), ("&#39;", "'")):
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s).strip()

AD = re.compile(r"협찬|체험단|원고료|소정의|제공받|지원받|광고|업체로부터|무상으로|파트너스|쿠팡")
POS = re.compile(r"좋았|좋아요|좋더라|좋네요|좋은 곳|예뻤|예뻐|예쁘|이뻐|이쁘|재밌|재미있|즐거|추천|만족|최고|감동|행복|맛있|깨끗|친절|넓어서|넓고|힐링|가성비|분위기가 좋|색다른|신기")
NEG = re.compile(r"아쉬|웨이팅|대기가|대기 시간|비싸|사람이 많|사람 많|사람이 너무|붐비|복잡|불편|별로|실망|좁아|좁은|춥|추웠|시끄|주차가 어렵|주차 힘들|주차가 힘|오래 기다|줄이 길|매진|비추|짧아|짧았|작아서|생각보다 작")
JUNK = re.compile(r"안녕하세요|포스팅|이웃님|블로그|오늘은|소개해|알아보|정리해|총정리|정보|가격표|위치|주소|운영시간|영업시간|예약 방법|\?")

def sentences(text):
    for s in re.split(r"(?<=[.!?~])\s+|(?<=[요다죠네])\.?\s+(?=[가-힣A-Z0-9])|\s*[ㅎㅋㅠㅜ]{2,}\s*|\s{2,}|\.\.\.+|…", text):
        s = s.strip(" .,-~·")
        if 10 <= len(s) <= 70 and not JUNK.search(s):
            yield s

html = (open("index.html", encoding="utf-8").read() + "\n" + open("data/courses.js", encoding="utf-8").read())  # 코스 데이터는 12/16부터 data/courses.js
ver = {}
m = re.search(r"^const VER=(\{.*\});", html, re.M)
if m:
    ver = {k: v[0] for k, v in json.loads(m.group(1)).items()}
sm = re.search(r"const SRC=\{(.*?)\n\};", html, re.S)
src = dict(re.findall(r"(\w+):\['([^']*)'", sm.group(1))) if sm else {}
body = html[html.index("const P=["):html.index("\n];", html.index("const P=["))]

def place(line):
    """후기 검색에 쓸 장소 이름: 근거 페이지 라벨의 ':' 뒤(관광공사·지자체 장소명) > 지도 검색어 첫 번째"""
    v = re.search(r"\bv:'(\w+)'", line)
    if v and v.group(1) in ver and ver[v.group(1)].startswith(("한국관광공사", "서울시")) and ":" in ver[v.group(1)]:
        n = ver[v.group(1)].split(":", 1)[1].strip()
        if 2 <= len(n) <= 20:
            return n
    q = re.search(r"q:\['([^']+)'", line)
    return q.group(1) if q else None

try:  # 전시·행사처럼 장소보다 행사 이름으로 찾아야 하는 코스: {코스이름: 검색어}
    OVR = json.load(open("data/review_query.json", encoding="utf-8")).get("q", {})
except Exception:
    OVR = {}

courses = []
for line in body.split("\n"):
    if not line.startswith("{") or re.search(r"\bg:1", line):  # 지도에서 고르는 일반 활동(방탈출 등)은 특정 장소가 아니라 제외
        continue
    t = re.search(r"t:'((?:[^'\\]|\\.)*)'", line).group(1)
    p = OVR.get(t) or place(line)
    if p:
        p = re.sub(r"\(.*?\)", "", p).strip()
        courses.append((t, p))

old = {}
try:
    old = json.load(open("data/reviews.json", encoding="utf-8")).get("d", {})
except Exception:
    pass

LIMIT = int(os.environ.get("REVIEW_LIMIT", "200"))
since = (now - timedelta(days=365)).strftime("%Y%m%d")
out = {}
for t, p in courses[:LIMIT]:
    key = p.split()[0] if len(p.split()[0]) >= 2 else p
    j = blog(p if p.endswith("후기") else f"{p} 후기")
    if not j:
        if t in old: out[t] = old[t]
        continue
    posts, n = [], 0
    for it in j.get("items", []):
        d = it.get("postdate", "")
        ti, de = clean(it.get("title")), clean(it.get("description"))
        if d < since or AD.search(ti + de) or key not in ti + de:
            continue
        n += 1
        de = re.sub(r"#\S+", "", de).strip()
        posts.append([ti, de, it.get("link"), f"{d[:4]}-{d[4:6]}-{d[6:]}", int(key in ti) + int(bool(POS.search(de) or NEG.search(de)))])
    posts.sort(key=lambda x: (x[4], x[3]), reverse=True)
    if posts:
        out[t] = {"q": p if p.endswith("후기") else f"{p} 후기", "n": n, "c": [x[:4] for x in posts[:12]]}
    time.sleep(0.15)

res = {"source": "네이버 블로그 검색(NAVER API HUB) 후기 후보", "date": now.strftime("%Y-%m-%d"), "calls": calls, "d": out}
os.makedirs("data", exist_ok=True)
json.dump(res, open("data/reviews.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("reviews saved:", len(out), "of", len(courses), "courses, calls", calls)
