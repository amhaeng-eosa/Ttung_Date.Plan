"""뭐 먹지: 동네×메뉴마다 네이버 지역검색(NAVER API HUB) 리뷰 많은 순 상위 5곳을 data/naver_near.json 에 저장.
메뉴 목록(MENUS)·동네 좌표(AREA_XY)는 앱 index.html 에서 읽어서 앱과 순서가 같음.
동네 중심에서 5km 넘는 곳은 버림. 하루 약 550~1,100회 호출(한도 25,000). 키는 저장소 비밀값(NAVER_CLIENT_ID/SECRET)."""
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
# 메뉴와 맞는 가게만 남기려고 이름·분류에서 찾을 말(없으면 메뉴 이름을 · 로 나눈 말)
SYN = {'된장·김치찌개 백반': '찌개|백반|된장|김치찜', '국밥': '국밥|순대|해장국|곰탕|설렁탕|순댓국', '비빔밥·쌈밥': '비빔밥|쌈밥|보리밥', '보쌈·족발': '보쌈|족발',
       '감자탕': '감자탕|뼈해장국', '닭볶음탕·찜닭': '닭볶음탕|찜닭|닭도리탕', '삼겹살': '삼겹살|돼지고기구이|오겹살', '소갈비·돼지갈비': '갈비', '닭갈비': '닭갈비',
       '곱창·막창': '곱창|막창|대창', '양꼬치': '양꼬치|양고기', '오리고기': '오리', '초밥': '초밥|스시|회전초밥', '돈카츠': '돈카츠|돈까스|돈가스|카츠', '라멘': '라멘|라면',
       '규동·덮밥': '덮밥|규동|돈부리', '우동·소바': '우동|소바|메밀', '이자카야': '이자카야|선술집|일본식주점', '칼국수': '칼국수|수제비', '냉면': '냉면', '막국수': '막국수|메밀',
       '짬뽕': '짬뽕|중식|중국', '떡볶이': '떡볶이|분식', '김밥·라볶이': '김밥|분식|라볶이', '파스타': '파스타|이탈리아|양식', '피자': '피자', '수제버거': '버거|햄버거',
       '스테이크': '스테이크|양식', '브런치': '브런치|베이글|샌드위치', '짜장·탕수육': '중식|중국|짜장', '마라탕·마라샹궈': '마라', '딤섬': '딤섬|만두|중식',
       '쌀국수': '쌀국수|베트남', '팟타이·태국요리': '태국|팟타이', '인도 커리': '인도|커리|카레', '멕시칸·타코': '멕시|타코|부리또|부리토', '회': '횟집|생선회|회센터|사시미|활어|물회|일식당',
       '조개구이': '조개', '해물찜·아구찜': '아구|아귀|해물찜', '대게·킹크랩': '대게|킹크랩|게요리', '샤브샤브': '샤브', '부대찌개': '부대찌개', '훠궈': '훠궈|샤브',
       '치킨': '치킨|닭강정|통닭', '전·막걸리': '전집|파전|막걸리|빈대떡|주점', '포차 안주': '포차|포장마차|주점|요리주점|술집'}
clean = lambda s: re.sub(r"<[^>]+>", "", s or "").replace("&amp;", "&").replace("&quot;", '"').replace("&#39;", "'").strip()

def km(a, b):
    r = math.pi / 180; dl = (b[0] - a[0]) * r; dg = (b[1] - a[1]) * r
    h = math.sin(dl / 2) ** 2 + math.cos(a[0] * r) * math.cos(b[0] * r) * math.sin(dg / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))

def coord(v):
    v = float(v)
    return v / 1e7 if v > 1000 else v

calls = 0
def search(q, sort):
    global calls
    for i in range(3):
        try:
            calls += 1
            u = URL + "?" + urllib.parse.urlencode({"query": q, "display": 5, "sort": sort})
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
        pat = re.compile(SYN.get(m) or "|".join(map(re.escape, re.split(r"[·\s]+", m))))
        # 리뷰 많은 순을 먼저, 모자라면 정확도 순으로 채움. 이름·분류에 메뉴 말이 있는 곳만
        items, seen = [], set()
        for sort in ("comment", "random"):
            for it in search(f"{aq} {kw}", sort) or []:
                t = clean(it.get("title"))
                if t in seen or not pat.search(t + " " + (it.get("category") or "")): continue
                seen.add(t); items.append(it)
            if len(items) >= 3: break
            time.sleep(0.12)
        rows = []
        for it in items:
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
