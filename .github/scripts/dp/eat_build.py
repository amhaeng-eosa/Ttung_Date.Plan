# GitHub Actions(dp-data.yml)에서 저장소 루트를 작업 폴더로 실행. 키는 비밀값(DATA_GO_KR_KEY·KAKAO_REST_KEY)에서만 읽음.
"""코스별 근처 음식점(한국관광공사 TourAPI 음식점 정보)을 모아 eat.json 으로 저장.
사용: python3 eat_build.py  (키는 비밀값, 출력 data/eat.json)
- 해외(abr)·지도에서 고르는 활동(g:1)은 건너뜀
- 코스 대표 장소(q 목록)를 키워드 검색해 이름이 맞는 것만 기준점으로 씀
- 기준점 반경 1km(못 찾으면 2km) 안의 음식점을 가까운 순으로 최대 3곳, 메뉴·휴무는 detailIntro2 값만
- API가 실패한 코스는 기존 값을 두고 retry:1 을 달아 다음 eat_add 때 다시 찾음(keep.py)"""
import json, re, time, urllib.parse, pathlib
import os
from keep import Api, load, save
here = pathlib.Path(".")
KEY = os.environ["DATA_GO_KR_KEY"].strip()
B = "https://apis.data.go.kr/B551011/KorService2/"
log = []

T = Api("관광공사", timeout=30)
def call(op, **kw):  # 목록, 결과 없으면 [], 실패하면 None
    q = {"serviceKey": KEY, "MobileOS": "ETC", "MobileApp": "DatePlan", "_type": "json", **kw}
    url = B + op + "?" + urllib.parse.urlencode(q)
    it = T.get(url, lambda d: (d["response"]["body"]["items"] or {}).get("item") or [])
    if not T.down: time.sleep(0.25)
    return [it] if isinstance(it, dict) else it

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
KA = Api("카카오", wait=2)
def kakao(path, **kw):  # 실패하면 None
    url = "https://dapi.kakao.com/v2/local/search/" + path + ".json?" + urllib.parse.urlencode(kw)
    return KA.get(url, lambda d: d["documents"], {"Authorization": "KakaoAK " + KKEY})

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
            docs = kakao("category", category_group_code=code, x=a["x"], y=a["y"], radius=rad, sort="accuracy", size=15) or []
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
OLD = load("data/eat.json")["d"] or None
if os.environ.get("ADD_MISSING") and OLD is not None:
    out = dict(OLD)
    courses = [c for c in courses if c[0] not in out or out[c[0]].get("retry")]
    print("missing:", [c[0] for c in courses])
prev = OLD if os.environ.get("KAKAO_ONLY") and OLD is not None else None
def keep_old(title, kf, tf):
    """이번 코스에서 카카오(kf)·관광공사(tf) 호출이 실패했으면 그 칸은 기존 값으로 채우고 다시 받을 표시를 남김"""
    was = (OLD or {}).get(title, {})
    if not (kf or tf):
        if title in out: out[title].pop("retry", None)
        return
    e = out.setdefault(title, {"near": "", "items": []})
    if kf and was.get("kakao"): e["kakao"] = was["kakao"]
    if tf and was.get("items"): e.update({"near": was.get("near", ""), "items": was["items"]})
    e["retry"] = 1

for title, q in courses:
    k0, t0 = KA.fails, T.fails
    kp = kakao_picks(q)
    if kp and (kp["food"] or kp["cafe"]):
        out.setdefault(title, {"near": "", "items": []})["kakao"] = kp
        log.append(f"KAKAO {title}: 기준 {kp['near']} → " + ", ".join(i["n"] for i in kp["food"] + kp["cafe"]))
    if prev is not None:
        if prev.get(title, {}).get("items"):
            out.setdefault(title, {}).update({"near": prev[title].get("near", ""), "items": prev[title]["items"]})
        keep_old(title, KA.fails > k0, bool(prev.get(title, {}).get("retry")))
        continue
    kw, a = anchor(q)
    if not a:
        keep_old(title, KA.fails > k0, T.fails > t0)
        log.append(f"기준점 없음: {title} {q}"); continue
    picks = []
    for rad in (1000, 2000):
        res = call("locationBasedList2", mapX=a["mapx"], mapY=a["mapy"], radius=rad, contentTypeId=39, numOfRows=10, arrange="E") or []
        picks = res[:3]
        if picks: break
    if not picks:
        keep_old(title, KA.fails > k0, T.fails > t0)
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
    keep_old(title, KA.fails > k0, T.fails > t0)
    log.append(f"OK {title}: 기준 {a['title']} → " + ", ".join(i["n"] for i in lst))

pathlib.Path("/tmp/eat_log.txt").write_text("\n".join(log), encoding="utf-8")
print(len(out), "courses with restaurants /", len(courses), "· 실패 호출 관광공사", T.fails, "카카오", KA.fails, "· 다시 받을 코스", [t for t, e in out.items() if e.get("retry")])

# 결과는 data/eat.json 으로 (앱이 따로 불러옴, index.html은 안 고침)
save("data/eat.json", out)
