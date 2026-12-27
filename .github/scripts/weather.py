"""기상청 단기예보를 앱 지역별로 받아 data/weather.json 으로 저장 (오늘~3일 뒤 낮 시간 요약).
키는 저장소 비밀값 DATA_GO_KR_KEY 에서만 읽고, 파일에는 넣지 않음."""
import json, os, sys, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

# GitHub 실행 서버에서 apis.data.go.kr 에 아예 연결이 안 될 때가 있음(실패한 실행은 요청 전부가 timed out).
# 예전엔 요청마다 60초 x 3번을 기다려서 45분쯤 돌다 실패했음. 이제는 짧게 기다리고, 연결이 안 되면 바로 멈춤.
TIMEOUT = 20          # 요청 하나 최대 대기(초)
TRIES = 2             # 요청 하나 시도 횟수
DEADLINE = time.monotonic() + 8 * 60   # 받기 전체 시간 한도
KEEP_HOURS = 12       # 서버가 안 될 때, 저장된 날씨가 이보다 새것이면 실패로 치지 않음

KEY = os.environ.get("DATA_GO_KR_KEY", "").strip()
if not KEY:
    sys.exit("DATA_GO_KR_KEY 비밀값이 없어요")
KST = timezone(timedelta(hours=9))
now = datetime.now(KST)

# 앱의 지역 이름 -> (기준 도시, 격자 nx, ny)
REGIONS = {
    "서울": ("서울", 60, 127),
    "경기 남부": ("수원", 60, 121),
    "화성·오산·평택": ("화성", 57, 119),
    "천안·아산": ("천안", 63, 110),
    "충남 서해안": ("서산", 51, 110),
    "충청 내륙": ("대전", 67, 100),
    "강원": ("강릉", 92, 131),
    "경상": ("부산", 98, 76),
    "전라": ("전주", 63, 89),
    "제주": ("제주", 52, 38),
}

# 발표 시각(02,05,...,23시) 중 15분 이상 지난 가장 최근 것
t = now - timedelta(minutes=15)
hours = [h for h in (2, 5, 8, 11, 14, 17, 20, 23) if h <= t.hour]
if hours:
    base = t.replace(hour=hours[-1], minute=0)
else:
    base = (t - timedelta(days=1)).replace(hour=23, minute=0)
bd, bt = base.strftime("%Y%m%d"), base.strftime("%H00")

class Unreachable(Exception):
    pass

net_fail = 0   # 응답을 한 번도 못 받은 채 연속으로 연결 실패한 횟수
got_any = False

def get_json(url):
    """연결 실패가 이어지면(처음 두 번 연속, 또는 시간 한도 초과) Unreachable 을 던짐."""
    global net_fail, got_any
    err = "?"
    for i in range(TRIES):
        if time.monotonic() > DEADLINE:
            raise Unreachable("시간 한도 초과")
        try:
            with urllib.request.urlopen(url, timeout=TIMEOUT) as r:
                d = json.load(r)
            net_fail, got_any = 0, True
            return d
        except (OSError, ValueError) as e:   # 연결·시간초과(URLError, timeout)와 깨진 응답
            err = str(e)
            print("retry", i + 1, err)
            time.sleep(3)
    if not got_any:
        net_fail += 1
        if net_fail >= 2:
            raise Unreachable(err)
    raise RuntimeError(err)

def fetch(nx, ny):
    q = urllib.parse.urlencode({"serviceKey": KEY, "pageNo": 1, "numOfRows": 2000,
                                "dataType": "JSON", "base_date": bd, "base_time": bt, "nx": nx, "ny": ny})
    url = "https://apis.data.go.kr/1360000/VilageFcstInfoService_2.0/getVilageFcst?" + q
    for i in range(TRIES):
        d = get_json(url)
        if d["response"]["header"]["resultCode"] == "00":
            return d["response"]["body"]["items"]["item"]
        err = d["response"]["header"]["resultMsg"]
        time.sleep(3)
    raise RuntimeError(err)

def give_up(why):
    """서버에 연결이 안 될 때: 저장된 날씨가 아직 쓸 만하면 경고만 남기고 성공으로 끝냄(다음 예약 실행이 다시 받음)."""
    try:
        old = json.load(open("data/weather.json", encoding="utf-8"))
        t = datetime.strptime(old["fetched"][:16], "%Y-%m-%d %H:%M").replace(tzinfo=KST)
        age = (now - t).total_seconds() / 3600
    except Exception:
        age = None
    if age is not None and age < KEEP_HOURS:
        print(f"::warning::기상청 서버 연결 안 됨({why}). 저장된 날씨({age:.0f}시간 전)를 그대로 두고 다음 실행에서 다시 받음")
        sys.exit(0)
    sys.exit(f"기상청 서버 연결 안 됨({why}), 저장된 날씨도 {KEEP_HOURS}시간 넘게 지났어요")

PTYNAME = {1: "비", 2: "비·눈", 3: "눈", 4: "소나기"}
SKYNAME = {1: "맑음", 3: "구름많음", 4: "흐림"}

out = {"source": "기상청 단기예보 조회서비스", "base": f"{bd} {bt}",
       "fetched": now.strftime("%Y-%m-%d %H:%M KST"), "regions": {}}
for name, (city, nx, ny) in REGIONS.items():
    try:
        items = fetch(nx, ny)
    except Unreachable as e:
        give_up(e)
    except Exception as e:
        print("skip", name, e)
        continue
    by = {}
    for it in items:
        h = int(it["fcstTime"][:2])
        day = f'{it["fcstDate"][:4]}-{it["fcstDate"][4:6]}-{it["fcstDate"][6:]}'
        by.setdefault(day, {}).setdefault(h, {})[it["category"]] = it["fcstValue"]
    days = {}
    for day, hrs in sorted(by.items()):
        temps = [float(v["TMP"]) for v in hrs.values() if "TMP" in v]
        dayh = {h: v for h, v in hrs.items() if 9 <= h <= 21}
        if not dayh or not temps:
            continue
        pop = max(int(v.get("POP", 0)) for v in dayh.values())
        ptys = [int(v.get("PTY", 0)) for v in dayh.values() if int(v.get("PTY", 0)) > 0]
        skys = [int(v["SKY"]) for v in dayh.values() if "SKY" in v]
        if ptys:
            kinds = {PTYNAME.get(p, "비") for p in ptys}
            text = "비·눈" if ("눈" in kinds and len(kinds) > 1) else sorted(kinds)[0]
        else:
            text = SKYNAME.get(max(set(skys), key=skys.count), "") if skys else ""
        days[day] = {"text": text, "pop": pop, "wet": bool(ptys) or pop >= 60,
                     "tmin": round(min(temps)), "tmax": round(max(temps))}
    out["regions"][name] = {"city": city, "days": days}
    time.sleep(0.5)

# 미세먼지 예보 (에어코리아, 같은 키): 오늘·내일·모레 권역별 등급. PM10·PM2.5 중 나쁜 쪽
DUSTAREA = {"서울": "서울", "경기 남부": "경기남부", "화성·오산·평택": "경기남부", "천안·아산": "충남", "충남 서해안": "충남",
            "충청 내륙": "대전", "강원": "강원영서", "경상": "부산", "전라": "전북", "제주": "제주"}
RANK = {"좋음": 1, "보통": 2, "나쁨": 3, "매우나쁨": 4}
dust = {}
for code in ("PM10", "PM25"):
    for sd in sorted({now.strftime("%Y-%m-%d"), (now - timedelta(days=1)).strftime("%Y-%m-%d")}):
        q = urllib.parse.urlencode({"serviceKey": KEY, "returnType": "json", "numOfRows": 100, "pageNo": 1, "searchDate": sd, "InformCode": code})
        items = None
        try:
            d = get_json("https://apis.data.go.kr/B552584/ArpltnInforInqireSvc/getMinuDustFrcstDspth?" + q)
            items = d["response"]["body"]["items"] or []
        except Exception as e:   # 미세먼지는 덤: 못 받아도 날씨는 저장
            print("dust skip", code, sd, e)
        if items is None: continue
        for it in sorted(items, key=lambda x: x.get("dataTime", "")):  # 나중 발표가 덮어씀
            day = it.get("informData")
            for part in (it.get("informGrade") or "").split(","):
                if ":" not in part: continue
                area, g = [x.strip() for x in part.split(":", 1)]
                cur = dust.setdefault(day, {}).setdefault(area, {})
                cur[code] = g
for name, reg in out["regions"].items():
    area = DUSTAREA.get(name)
    for day, v in reg["days"].items():
        gs = [g for g in (dust.get(day, {}).get(area, {}) or {}).values() if g in RANK]
        if gs:
            v["dust"] = max(gs, key=lambda g: RANK[g])
out["dust_source"] = "에어코리아 미세먼지 예보"

if not out["regions"]:
    sys.exit("날씨를 하나도 못 받았어요")
os.makedirs("data", exist_ok=True)
with open("data/weather.json", "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=0)
print("weather saved", out["base"], len(out["regions"]), "regions")
