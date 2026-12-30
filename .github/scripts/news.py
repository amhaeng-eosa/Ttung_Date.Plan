"""구글 뉴스 RSS로 '해외 브랜드 국내 1호점·상륙·오픈런' 같은 외식 화제 기사 후보를 모아 data/news.json 에 저장.
후보일 뿐이라, 앱에 넣기 전 기사 원문을 열어 확인함. 키 필요 없음."""
import json, os, re, time, urllib.parse, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

KST = timezone(timedelta(hours=9))
now = datetime.now(KST)
QUERIES = [
    '"한국 1호점" 오픈', '"국내 1호점" 오픈', '국내 상륙 1호점 맛집', '"국내 첫 매장" 외식',
    '오픈런 맛집 웨이팅', '팝업 레스토랑 성수', '미쉐린 셰프 레스토랑 오픈',
    '강남역 1호점 오픈', '신논현 오픈 매장', '강남대로 1호점', '성수 1호점 오픈', '더현대 서울 1호점', '신세계 강남 1호점',
    '수원 맛집 오픈', '동탄 맛집 오픈', '천안 맛집 오픈', '평택 맛집 오픈',
    '플래그십 매장 오픈 카페', '새 외식 브랜드 론칭 매장', '흑백요리사 셰프 레스토랑', '베이커리 카페 오픈', '광교 맛집 오픈', '판교 분당 1호점 오픈',
]
FOOD = re.compile(r'버거|피자|카페|커피|레스토랑|식당|맛집|디저트|베이커리|도넛|치킨|라멘|스시|타코|브런치|외식|다이닝|셰프|베이글|훠궈|마라|오니기리|국밥|냉면|빵|아이스크림|푸드')
items = {}
for q in QUERIES:
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": q + " when:30d", "hl": "ko", "gl": "KR", "ceid": "KR:ko"})
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (DatePlan news check)"})
            root = ET.fromstring(urllib.request.urlopen(req, timeout=30).read())
            break
        except Exception as e:
            print("retry", q, e); time.sleep(3); root = None
    if root is None:
        continue
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        src = it.find("source")
        source = (src.text or "").strip() if src is not None else ""
        if source and title.endswith(" - " + source):
            title = title[: -len(source) - 3]
        try:
            d = parsedate_to_datetime(it.findtext("pubDate")).astimezone(KST)
        except Exception:
            continue
        if d < now - timedelta(days=30) or not FOOD.search(title):
            continue
        key = re.sub(r"\W", "", title)[:40]
        if key in items:
            continue
        items[key] = {"t": title, "src": source, "d": d.strftime("%Y-%m-%d"), "q": q, "u": it.findtext("link")}
    time.sleep(1)
out = {"source": "Google News RSS", "fetched": now.strftime("%Y-%m-%d %H:%M KST"),
       "items": sorted(items.values(), key=lambda x: x["d"], reverse=True)[:250]}
os.makedirs("data", exist_ok=True)
json.dump(out, open("data/news.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print("news saved", len(out["items"]))
