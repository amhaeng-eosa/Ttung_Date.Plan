# GitHub Actions(dp-data.yml)에서 저장소 루트를 작업 폴더로 실행. 키는 비밀값(DATA_GO_KR_KEY·KAKAO_REST_KEY)에서만 읽음.
"""코스별 근처 음식점(한국관광공사 TourAPI 음식점 정보)을 모아 eat.json 으로 저장.
사용: python3 eat_build.py  (키는 비밀값, 출력 data/eat.json)
- 해외(abr)·지도에서 고르는 활동(g:1)은 건너뜀
- 코스 대표 장소(q 목록)를 키워드 검색해 이름이 맞는 것만 기준점으로 씀
- 기준점 반경 1km(못 찾으면 2km) 안의 음식점을 가까운 순으로 최대 3곳, 메뉴·휴무는 detailIntro2 값만"""
import json, re, time, urllib.parse, urllib.request, pathlib
import os
here = pathlib.Path(".")
KEY = os.environ["DATA_GO_KR_KEY"].strip()
B = "https://apis.data.go.kr/B551011/KorService2/"
log = []

def call(op, **kw):
    q = {"serviceKey": KEY, "MobileOS": "ETC", "MobileApp": "DatePlan", "_type": "json", **kw}
    url = B + op + "?" + urllib.parse.urlencode(q)
    for i in range(4):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                d = json.loads(r.read().decode("utf-8"))
            it = d["response"]["body"]["items"]
            time.sleep(0.25)
            if not it: return []
            it = it["item"]
            return it if isinstance(it, list) else [it]
        except Exception as e:
            time.sleep(2 + i * 2)
    return None

norm = lambda s: re.sub(r"[\s·()\[\]\-]", "", s)
def anchor(q):
    for kw in q[:3]:
        res = call("searchKeyword2", keyword=kw, numOfRows=10) or []
        for x in res:
            t = norm(x["title"]); k = norm(kw)
            if x.get("mapx") and (t in k or k in t or (len(k) >= 3 and k[:3] in t)) and x["contenttypeid"] != "39":
                return kw, x
    return None, None

src = (here / "index.html").read_text(encoding="utf-8") + "\n" + (here / "data" / "courses.js").read_text(encoding="utf-8")  # 코스는 12/16부터 data/courses.js
courses = []
for m in re.finditer(r"\{c:'(act|dom)',t:'([^']*)',(.*?)q:\[([^\]]*)\]", src):
    body = m.group(3)
    if re.search(r"(^|,)g:1,", body): continue
    q = re.findall(r"'([^']*)'", m.group(4))
    courses.append((m.group(2), q))

KKEY = os.environ.get("KAKAO_REST_KEY", "").strip()
def kakao(path, **kw):
    url = "https://dapi.kakao.com/v2/local/search/" + path + ".json?" + urllib.parse.urlencode(kw)
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={"Authorization": "KakaoAK " + KKEY})
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read().decode("utf-8")).get("documents", [])
        except Exception:
            time.sleep(2)
    return []

NOTDATE = re.compile(r"> 간식|> 패스트푸드|뷔페|해장국|순대|국밥|설렁탕|곰탕|감자탕|기사식당|구내식당|도시락|애슐리|쿠우쿠우")

def kakao_picks(q):
    """카카오맵: 대표 장소 좌표 → 주변 음식점(FD6) 3곳 + 카페(CE7) 2곳, 카카오 정확도(관련도) 순"""
    if not KKEY: return None
    a = None
    for kw in q[:2]:
        docs = kakao("keyword", query=kw, size=1)
        if docs: a = docs[0]; break
    if not a: return None
    res = {"near": a["place_name"], "food": [], "cafe": []}
    for code, key, n in (("FD6", "food", 3), ("CE7", "cafe", 2)):
        for rad in (800, 2000):
            docs = kakao("category", category_group_code=code, x=a["x"], y=a["y"], radius=rad, sort="accuracy", size=15)
            # 데이트와 거리가 먼 키즈·보드게임·만화·스터디 카페, 휴게소 등은 뺌
            docs = [d for d in docs if not re.search(r"키즈|보드|만화|스터디|룸카페|PC방|휴게소", d["category_name"] + d["place_name"]) and not re.search(r"놀숲|벌툰|레드버튼|홈즈앤루팡", d["place_name"])]
            # 음식점은 데이트 식사에 안 맞는 해장국·국밥류, 뷔페, 패스트푸드, 빵·간식집도 뺌 (앱 index.html NOTDATE와 같은 기준)
            if code == "FD6":
                docs = [d for d in docs if not NOTDATE.search(d["category_name"])]
            docs = docs[:n]
            if docs: break
        res[key] = [{"n": d["place_name"], "cat": d["category_name"].split(" > ")[-1], "d": int(d["distance"] or 0),
                     "u": d["place_url"].replace("http://", "https://"), "a": d["road_address_name"] or d["address_name"]} for d in docs]
    return res

out = {}
import os
# ADD_MISSING=1: 기존 eat.json은 그대로 두고, 아직 없는 코스만 새로 찾음
OLD = json.load(open("data/eat.json"))["d"] if os.path.exists("data/eat.json") else None
if os.environ.get("ADD_MISSING") and OLD is not None:
    out = dict(OLD)
    courses = [c for c in courses if c[0] not in out]
    print("missing:", [c[0] for c in courses])
prev = OLD if os.environ.get("KAKAO_ONLY") and OLD is not None else None
for title, q in courses:
    kp = kakao_picks(q)
    if kp and (kp["food"] or kp["cafe"]):
        out.setdefault(title, {"near": "", "items": []})["kakao"] = kp
        log.append(f"KAKAO {title}: 기준 {kp['near']} → " + ", ".join(i["n"] for i in kp["food"] + kp["cafe"]))
    if prev is not None:
        if prev.get(title, {}).get("items"):
            out.setdefault(title, {}).update({"near": prev[title].get("near", ""), "items": prev[title]["items"]})
        continue
    kw, a = anchor(q)
    if not a:
        log.append(f"기준점 없음: {title} {q}"); continue
    picks = []
    for rad in (1000, 2000):
        res = call("locationBasedList2", mapX=a["mapx"], mapY=a["mapy"], radius=rad, contentTypeId=39, numOfRows=10, arrange="E") or []
        picks = res[:3]
        if picks: break
    if not picks:
        log.append(f"음식점 없음: {title} (기준 {a['title']})"); continue
    lst = []
    for x in picks:
        intro = (call("detailIntro2", contentId=x["contentid"], contentTypeId=39) or [{}])[0]
        clean = lambda v: re.sub(r"<br\s*/?>", " ", (v or "")).strip()[:60]
        lst.append({"n": x["title"], "a": x["addr1"], "d": int(float(x.get("dist") or 0)),
                    "menu": clean(intro.get("firstmenu")) or clean(intro.get("treatmenu")),
                    "rest": clean(intro.get("restdatefood")), "id": x["contentid"],
                    "m": x["modifiedtime"][:8]})
    out.setdefault(title, {})
    out[title].update({"near": a["title"], "items": lst})
    log.append(f"OK {title}: 기준 {a['title']} → " + ", ".join(i["n"] for i in lst))

pathlib.Path("/tmp/eat_log.txt").write_text("\n".join(log), encoding="utf-8")
print(len(out), "courses with restaurants /", len(courses))

# 결과는 data/eat.json 으로 (앱이 따로 불러옴, index.html은 안 고침)
import json as _j,time as _t,os as _o
_j.dump({'date':_t.strftime('%Y-%m-%d',_t.gmtime(_t.time()+9*3600)),'d':out},open('data/eat.json','w'),ensure_ascii=False,separators=(',',':'))
print('saved data/eat.json')
