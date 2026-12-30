"""네이버 검색(NAVER API HUB)으로 화제 후보를 모아 data/naver.json 에 저장.
- news: 외식 1호점·국내 첫 매장·새 매장 기사와, naver_watch.json 에서 지켜보는 가게 이름이 나온 기사(w:1) (원문 주소 포함)
- discover: 최근 블로그에 많이 나오는 서울 데이트·맛집 글 제목
- watch: 앱의 '요즘 핫한 곳'(HOT) + data/naver_watch.json 이름별 최근 14·30일 블로그 글 수
- trend: 같은 이름들의 최근 8주 검색량 추이(데이터랩, 최대값=100 기준 상대값)
후보일 뿐이라 앱에 넣기 전 기사 원문을 열어 확인함. 키는 저장소 비밀값(NAVER_CLIENT_ID/SECRET)."""
import json, os, re, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

KST = timezone(timedelta(hours=9))
now = datetime.now(KST)
H = {"X-NCP-APIGW-API-KEY-ID": os.environ["NAVER_CLIENT_ID"], "X-NCP-APIGW-API-KEY": os.environ["NAVER_CLIENT_SECRET"]}
BASE = "https://naverapihub.apigw.ntruss.com"
calls = 0

def call(path, params=None, body=None):
    global calls
    url = BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
    data = json.dumps(body).encode() if body else None
    hdr = dict(H, **({"Content-Type": "application/json"} if body else {}))
    for i in range(3):
        try:
            calls += 1
            return json.load(urllib.request.urlopen(urllib.request.Request(url, data=data, headers=hdr), timeout=30))
        except urllib.error.HTTPError as e:
            print("HTTP", e.code, path, e.read()[:200].decode("utf-8", "replace")); time.sleep(2)
            if e.code in (401, 403): raise SystemExit("auth error")
        except Exception as e:
            print("retry", path, e); time.sleep(3)
    return None

clean = lambda s: re.sub(r"<[^>]+>", "", s or "").replace("&quot;", '"').replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&apos;", "'").strip()

# 1) 뉴스
NEWS_Q = ['한국 1호점 오픈', '국내 1호점 오픈', '국내 첫 매장 오픈', '국내 상륙 1호점', '오픈런 맛집', '팝업 레스토랑 성수',
          '강남역 1호점', '신논현 1호점', '성수 1호점', '더현대 서울 1호점', '신세계 강남 1호점', '미쉐린 셰프 레스토랑 오픈',
          '수원 1호점 오픈', '동탄 맛집 오픈', '천안 맛집 오픈', '평택 맛집 오픈']
# 12/30: '1호점' 기사만으로는 새 가게가 거의 안 잡혀서 더함 (플래그십·새 브랜드·셰프 식당·맛집 소개 기사, 집 근처)
NEWS_Q += ['플래그십 매장 오픈 카페', '베이커리 카페 오픈', '새 외식 브랜드 론칭 매장', '흑백요리사 셰프 레스토랑 오픈', '흑백요리사 식당', '미쉐린 가이드 서울 새 레스토랑',
           '요즘 디저트 맛집', '성수 레스토랑 오픈', '한남동 레스토랑 오픈', '용산 맛집 오픈', '백화점 맛집 입점', '타임빌라스 수원 맛집', '스타필드 수원 맛집',
           '광교 맛집 오픈', '판교 1호점 오픈', '분당 1호점 오픈', '오산 맛집 오픈']
# 블로그 글만 있어서 보류 중인 가게는 이름으로 직접 기사를 찾음 (기사가 나와야 앱에 넣을 수 있음)
try: WATCH = [n.strip() for n in json.load(open("data/naver_watch.json", encoding="utf-8")).get("names", []) if n.strip()]
except Exception: WATCH = []
FOOD = re.compile(r'버거|피자|카페|커피|레스토랑|식당|맛집|디저트|베이커리|도넛|치킨|라멘|스시|타코|브런치|외식|다이닝|셰프|베이글|훠궈|마라|오니기리|국밥|냉면|빵|아이스크림|푸드|라이트밀|샐러드')
news = {}
for q in NEWS_Q + WATCH:
    j = call("/search/v1/news", {"query": q, "display": 100, "sort": "date"})
    for it in (j or {}).get("items", []):
        t = clean(it.get("title"))
        try: d = parsedate_to_datetime(it["pubDate"]).astimezone(KST)
        except Exception: continue
        named = q in WATCH and all(w in t + clean(it.get("description")) for w in q.split()[:1])
        if d < now - timedelta(days=30) or not (named or (q not in WATCH and FOOD.search(t))): continue
        k = re.sub(r"\W", "", t)[:40]
        if k not in news:
            news[k] = {"t": t, "u": it.get("originallink") or it.get("link"), "d": d.strftime("%Y-%m-%d"), "q": q}
        if named: news[k]["w"] = 1
    time.sleep(0.2)

# 1b) 데이트 코스 후보 뉴스: 브랜드·기업 전시, 쇼핑몰 전시, 새 명소(맛집 외)
SPOT_Q = ['브랜드 전시 개막 서울', '자동차 전시 무료 관람', '디자인 전시 개막 성수', '팝업스토어 오픈 성수', '팝업스토어 더현대 서울',
          '스타필드 전시', '스타필드 팝업', '롯데월드몰 팝업', '코엑스 전시 개막', '신세계 팝업 전시', '쇼룸 오픈 전시',
          '미디어아트 전시 개막', '전망대 새단장', '서울 새 명소 개장', '한강 새 명소', '경기도 새 명소 개장', '수원 전시 개막', '천안 전시 개막',
          f'무료 전시 서울 {now.month}월', '체험 전시 오픈']
# 민간·대형 전시장 기획전(12/22 쩡밍 요청: 그라운드시소 룩백전 같은 유료 기획전이 서울시 문화행사 데이터엔 안 올라와 빠졌음)
SPOT_Q += ['그라운드시소 전시', '마이아트뮤지엄 전시', '더현대 서울 ALT.1 전시', '디뮤지엄 전시', '피크닉 전시 개막', '뮤지엄한미 전시',
           '퐁피두센터 한화 전시', '예술의전당 한가람미술관 전시', '세종미술관 전시', '롯데뮤지엄 전시', '아모레퍼시픽미술관 전시',
           '국립현대미술관 전시 개막', '국립중앙박물관 특별전', 'DDP 전시 개막', '리움미술관 전시', '대림미술관 전시', '아트선재센터 전시',
           '사진전 개막 서울', '애니메이션 전시 서울', '원화전 개막', '특별전 개막 서울', '전시 얼리버드 티켓']
# 목록 밖 전시장도 걸리게 하는 일반 검색어(12/22 쩡밍 '검색어 더해줘'). 잡음이 많아서 제목·요약에 수도권 지명과 기간 표현이 둘 다 있는 기사만 남김.
GEN_Q = ['전시 개막', '팝업 전시', '팝업 전시 성수', '체험형 전시 개막', '캐릭터 전시 개막', '일러스트 전시 개막',
         '사진전 개막', '특별전 개막', '원화전', '회고전 개막', '전시 개막 경기', '전시 개막 인천', '몰입형 전시']
SPOT_Q += GEN_Q
REGION = re.compile(r'서울|성수|홍대|연남|강남|용산|여의도|잠실|송파|종로|을지로|한남|이태원|압구정|청담|삼청|인사동|북촌|서촌|광화문|동대문|DDP|코엑스|마곡|건대|경기|인천|수원|하남|판교|분당|성남|일산|고양|용인|화성|평택|안양|광명|과천|부천|천안')
NOISE = re.compile(r'게임|던파|던전|로스트아크|넥슨|스마일게이트|엔씨|AGF|신작|방산|가전|TV|노트북|와인|향수|판매|출시|설명회|성료|폐막|의회|민주당|국민의힘|정당|세븐일레븐|편의점|매출|답례|6G|ARPG|오픈월드')  # 일반 검색어 잡음(게임 행사·물건 파는 팝업·정치·산업 전시)
PERIOD = re.compile(r'\d{1,2}월\s*\d{1,2}일|\d{1,2}\.\s?\d{1,2}|까지|개막|오픈|부터')
SPOT = re.compile(r'전시|展|전\b|특별전|사진전|원화전|회고전|개인전|팝업|개막|개장|오픈|쇼룸|미디어아트|전망대|체험|명소|페스티벌|축제')
spots = {}
for q in SPOT_Q:
    j = call("/search/v1/news", {"query": q, "display": 50, "sort": "date"})
    for it in (j or {}).get("items", []):
        t = clean(it.get("title"))
        try: d = parsedate_to_datetime(it["pubDate"]).astimezone(KST)
        except Exception: continue
        if d < now - timedelta(days=21) or not SPOT.search(t) or FOOD.search(t): continue
        if q in GEN_Q:
            body = t + " " + clean(it.get("description"))
            if NOISE.search(t) or not (REGION.search(body) and PERIOD.search(body)): continue
        k = re.sub(r"\W", "", t)[:40]
        if k not in spots:
            spots[k] = {"t": t, "u": it.get("originallink") or it.get("link"), "d": d.strftime("%Y-%m-%d"), "q": q}
            if q in GEN_Q:
                spots[k]["g"] = 1  # 일반 검색어로 잡힘(목록 밖 전시장 후보)
    time.sleep(0.2)

# 2) 블로그 화제 글
DISC_Q = ['서울 데이트 핫플', '성수 팝업 데이트', '서울 전시 데이트 추천', '웨이팅 맛집 오픈', '1호점 오픈런 후기', '강남역 신상 맛집', '수원 데이트 신상', '천안 데이트 신상', '경기 데이트 전시 추천', '하남 스타필드 데이트', '서울 새로 생긴 데이트 코스']
disc = []
for q in DISC_Q:
    j = call("/search/v1/blog", {"query": q, "display": 50, "sort": "date"})
    for it in (j or {}).get("items", []):
        d = it.get("postdate", "")
        if d >= (now - timedelta(days=14)).strftime("%Y%m%d"):
            disc.append({"t": clean(it.get("title")), "u": it.get("link"), "d": f"{d[:4]}-{d[4:6]}-{d[6:]}", "q": q})
    time.sleep(0.2)

# 3) 이름별 블로그 글 수
names = re.findall(r"\{n:'([^']+)'", (open("index.html", encoding="utf-8").read() + "\n" + open("data/courses.js", encoding="utf-8").read()))
try: names += json.load(open("data/naver_watch.json", encoding="utf-8")).get("names", [])
except Exception: pass
names = list(dict.fromkeys(n.strip() for n in names if n.strip()))[:60]
d14, d30 = (now - timedelta(days=14)).strftime("%Y%m%d"), (now - timedelta(days=30)).strftime("%Y%m%d")
watch = {}
for n in names:
    j = call("/search/v1/blog", {"query": n, "display": 100, "sort": "date"})
    if not j: continue
    ds = [it.get("postdate", "") for it in j.get("items", []) if all(w in clean(it.get("title")) + clean(it.get("description")) for w in n.split()[:1])]
    watch[n] = {"n14": sum(d >= d14 for d in ds), "n30": sum(d >= d30 for d in ds), "total": j.get("total", 0), "latest": max(ds) if ds else ""}
    time.sleep(0.2)

# 4) 데이터랩 검색량 추이 (주 단위 8주, 이름 5개씩)
trend = {}
for i in range(0, len(names), 5):
    grp = names[i:i + 5]
    j = call("/search-trend/v1/search", body={"startDate": (now - timedelta(weeks=8)).strftime("%Y-%m-%d"), "endDate": now.strftime("%Y-%m-%d"),
             "timeUnit": "week", "keywordGroups": [{"groupName": n, "keywords": [n]} for n in grp]})
    for r in (j or {}).get("results", []):
        trend[r["title"]] = [round(x["ratio"], 1) for x in r.get("data", [])]
    time.sleep(0.2)

out = {"source": "NAVER API HUB (검색·데이터랩)", "fetched": now.strftime("%Y-%m-%d %H:%M KST"), "calls": calls,
       "news": sorted(news.values(), key=lambda x: x["d"], reverse=True)[:300],
       "spots": sorted(spots.values(), key=lambda x: x["d"], reverse=True)[:800],  # 12/22: 150개 제한 때문에 21일 중 최근 3일치만 남던 것 고침
       "discover": sorted(disc, key=lambda x: x["d"], reverse=True)[:150],
       "watch": dict(sorted(watch.items(), key=lambda kv: -kv[1]["n14"])), "trend": trend}
os.makedirs("data", exist_ok=True)
json.dump(out, open("data/naver.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print("naver saved: news", len(out["news"]), "spots", len(out["spots"]), "discover", len(out["discover"]), "watch", len(watch), "trend", len(trend), "calls", calls)
