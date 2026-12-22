"""한국문화정보원 한눈에보는문화정보(공연·전시) + 문화시설(미술관·박물관)을 받아
data/culture-events.json, data/culture-places.json 으로 저장 (12/22 쩡밍 요청: 민간 전시 누락 보완).
키는 저장소 비밀값 CULTURE_API_KEY(일반 인증키 Decoding)에서만 읽고, 파일·로그에 남기지 않음.
응답 형식이 문서로 확정되지 않아 XML 항목의 모든 필드를 그대로 보관하고, 필드 이름 목록(fields)도 같이 저장."""
import json, os, re, sys, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timedelta, timezone

KEY = os.environ.get("CULTURE_API_KEY", "").strip()
if not KEY:
    sys.exit("CULTURE_API_KEY 비밀값이 없어요")
KST = timezone(timedelta(hours=9))
now = datetime.now(KST)
BASE = "https://apis.data.go.kr/B553457"
METRO = re.compile(r"서울|경기|인천")
DEADLINE = time.time() + 12 * 60  # API가 느려도 전체 12분 안에 끝냄


def clean(s):
    return (s or "").replace(KEY, "***").replace(urllib.parse.quote(KEY, safe=""), "***")


def call(path, params):
    q = urllib.parse.urlencode(params)
    url = f"{BASE}/{path}?serviceKey={urllib.parse.quote(KEY, safe='')}&{q}"
    last = ""
    for i in range(3):
        if time.time() > DEADLINE:
            return 0, "시간 초과(12분)로 중단"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "DatePlan/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return e.code, clean(e.read().decode("utf-8", "replace"))[:500]
        except OSError as e:
            last = clean(str(e))
            time.sleep((i + 1) * 10)
    return 0, last


def parse(text):
    """(resultCode, resultMsg, totalCount, items[dict]) — 모양을 모르니 item 태그를 찾고 자식 태그를 전부 담음."""
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        return "PARSE", clean(text)[:300], None, []
    def find(tag):
        for el in root.iter():
            if el.tag.split('}')[-1].lower() == tag.lower():
                return (el.text or "").strip()
        return None
    code = find("resultCode") or find("returnReasonCode")
    msg = find("resultMsg") or find("returnAuthMsg") or find("errMsg")
    total = find("totalCount")
    items = []
    for el in root.iter():
        t = el.tag.split('}')[-1].lower()
        if t in ("item", "perforlist", "perfor") and len(el):
            items.append({c.tag.split('}')[-1]: (c.text or "").strip() for c in el})
    return code, clean(msg or ""), total, items


def fetch_all(path, base_params, page_keys=("PageNo", "numOfrows"), max_pages=40, rows=100):
    pk, rk = page_keys
    out, diag = [], {}
    for p in range(1, max_pages + 1):
        st, text = call(path, dict(base_params, **{pk: p, rk: rows}))
        code, msg, total, items = parse(text) if st == 200 else (str(st), clean(text)[:300], None, [])
        if p == 1:
            diag = {"http": st, "resultCode": code, "resultMsg": msg, "totalCount": total,
                    "sample_raw": clean(text)[:600] if not items else ""}
        if not items:
            break
        out += items
        if total and len(out) >= int(total):
            break
        time.sleep(0.3)
    diag["got"] = len(out)
    return out, diag


def fields_of(items):
    c = Counter()
    for it in items:
        c.update(k for k, v in it.items() if v)
    return dict(c.most_common())


def metro(it):
    try:  # 문화시설 목록엔 주소가 없어 좌표로 수도권 판정 (위도 36.9~38.3, 경도 126.3~127.9)
        x, y = float(it.get("gpsX") or 0), float(it.get("gpsY") or 0)
        if not it.get("area") and 126.3 <= x <= 127.9 and 36.9 <= y <= 38.3:
            return True
    except ValueError:
        pass
    return any(METRO.search(v or "") for k, v in it.items() if k.lower() in ("area", "sido", "place", "placeaddr", "addr", "address", "sigungu"))


# 1) 공연·전시: 오늘부터 60일 안에 열리는 것(진행 중 포함으로 기대)
frm, to = now.strftime("%Y%m%d"), (now + timedelta(days=60)).strftime("%Y%m%d")
ev, ediag = fetch_all("cultureinfo/period2", {"from": frm, "to": to})
keep = [e for e in ev if metro(e)]
realm_key = next((k for k in ("realmName", "realmname", "realm") if any(k in e for e in ev)), None)
area_key = next((k for k in ("area", "sido") if any(k in e for e in ev)), None)
stats = {"realm": dict(Counter(e.get(realm_key, "") for e in ev).most_common()) if realm_key else {},
         "area": dict(Counter(e.get(area_key, "") for e in ev).most_common()) if area_key else {}}
os.makedirs("data", exist_ok=True)
def old_json(f):
    try:
        return json.load(open(f, encoding="utf-8"))
    except (OSError, ValueError):
        return {}
if not ev and old_json("data/culture-events.json").get("events"):
    print(f"events: 응답 없음({ediag.get('resultMsg')}), 기존 파일 유지")
    ev = None
if ev is not None:
  json.dump({"source": "한국문화정보원 한눈에보는문화정보조회서비스 (apis.data.go.kr/B553457/cultureinfo/period2)",
           "source_url": "https://www.data.go.kr/data/15138937/openapi.do",
           "fetched": now.strftime("%Y-%m-%d %H:%M KST"), "period": [frm, to], "diag": ediag,
           "total_got": len(ev), "count": len(keep), "fields": fields_of(ev), "stats": stats, "events": keep},
          open("data/culture-events.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
  print(f"events: http={ediag.get('http')} code={ediag.get('resultCode')} msg={ediag.get('resultMsg')} got={len(ev)} metro={len(keep)}")

# 2) 문화시설: 미술관·박물관 (파라미터 이름이 문서로 확인 안 돼 두 가지 방식 시도)
prev = old_json("data/culture-places.json")
places, pdiag = {}, {}
for kind in ("artgallery", "museum"):
    best = ([], {})
    for keys in (("PageNo", "numOfrows"), ("pageNo", "numOfRows")):
        items, d = fetch_all(f"nopenapi/rest/cultureartspaces/{kind}", {}, page_keys=keys, max_pages=30)
        d["page_keys"] = list(keys)
        if len(items) > len(best[0]):
            best = (items, d)
        if items or d.get("http") == 0:
            break
        best = best if best[0] else ([], d)
    if not best[0] and prev.get("places", {}).get(kind):  # 응답 없으면 기존 목록 유지
        places[kind], pdiag[kind] = prev["places"][kind], prev.get("diag", {}).get(kind, {})
        print(f"{kind}: 응답 없음({best[1].get('resultMsg')}), 기존 목록 유지")
        continue
    places[kind] = [p for p in best[0] if metro(p)]
    pdiag[kind] = dict(best[1], total_got=len(best[0]), metro=len(places[kind]), fields=fields_of(best[0]))
    print(f"{kind}: http={best[1].get('http')} code={best[1].get('resultCode')} got={len(best[0])} metro={len(places[kind])}")
if not any(places.values()):
    print("문화시설 응답 없음, 파일 안 씀(다음 예약 실행 때 다시)")
else:
  json.dump({"source": "한국문화정보원 문화시설조회서비스 (apis.data.go.kr/B553457/nopenapi/rest/cultureartspaces)",
           "fetched": now.strftime("%Y-%m-%d %H:%M KST"), "diag": pdiag, "places": places},
          open("data/culture-places.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
