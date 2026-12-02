"""기상청 단기예보를 앱 지역별로 받아 data/weather.json 으로 저장 (오늘~3일 뒤 낮 시간 요약).
키는 저장소 비밀값 DATA_GO_KR_KEY 에서만 읽고, 파일에는 넣지 않음."""
import json, os, sys, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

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

def fetch(nx, ny):
    q = urllib.parse.urlencode({"serviceKey": KEY, "pageNo": 1, "numOfRows": 2000,
                                "dataType": "JSON", "base_date": bd, "base_time": bt, "nx": nx, "ny": ny})
    url = "https://apis.data.go.kr/1360000/VilageFcstInfoService_2.0/getVilageFcst?" + q
    for i in range(3):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                d = json.load(r)
            if d["response"]["header"]["resultCode"] == "00":
                return d["response"]["body"]["items"]["item"]
            err = d["response"]["header"]["resultMsg"]
        except Exception as e:
            err = str(e)
        time.sleep(3)
    raise RuntimeError(err)

PTYNAME = {1: "비", 2: "비·눈", 3: "눈", 4: "소나기"}
SKYNAME = {1: "맑음", 3: "구름많음", 4: "흐림"}

out = {"source": "기상청 단기예보 조회서비스", "base": f"{bd} {bt}",
       "fetched": now.strftime("%Y-%m-%d %H:%M KST"), "regions": {}}
for name, (city, nx, ny) in REGIONS.items():
    try:
        items = fetch(nx, ny)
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

if not out["regions"]:
    sys.exit("날씨를 하나도 못 받았어요")
os.makedirs("data", exist_ok=True)
with open("data/weather.json", "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=0)
print("weather saved", out["base"], len(out["regions"]), "regions")
