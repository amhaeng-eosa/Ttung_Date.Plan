"""코스별 이동 비용 → data/toll.json
- 통행료: 카카오모빌리티 길찾기 추천 경로 통행료 × 50%(경차 감면). 화성(h)·천안(n) 출발.
  새 코스만 계산, FULL=1 이거나 월요일이거나 마지막 전체 계산(full)이 7일 지났으면 전체 다시 계산. 도착지 고정은 data/toll_dest.json.
- 기름값 기준: 오피넷 보통휘발유 평균(경기=화성 출발, 충남=천안 출발) + data/fuel_base.json 연비.
비밀값: KAKAO_REST_KEY, OPINET_KEY, ORIGIN_H, ORIGIN_N("경도,위도"). 출발 좌표는 결과 파일에 넣지 않음.
"""
import json, os, subprocess, time, urllib.parse, urllib.request

TODAY = time.strftime('%Y-%m-%d', time.gmtime(time.time() + 9 * 3600))
MONDAY = time.gmtime(time.time() + 9 * 3600).tm_wday == 0
KK = os.environ.get('KAKAO_REST_KEY', '')
H = {'Authorization': 'KakaoAK ' + KK}
OUT = 'data/toll.json'
old = json.load(open(OUT)) if os.path.exists(OUT) else {'d': {}}
# 예약 실행이 늦어 월요일을 넘겨도 주 1회 전체 계산이 빠지지 않게 마지막 전체 계산 날짜로도 판단
try:
    FULL_STALE = (time.mktime(time.strptime(TODAY, '%Y-%m-%d')) - time.mktime(time.strptime(old.get('full', '2000-01-01'), '%Y-%m-%d'))) / 86400 >= 7
except Exception:
    FULL_STALE = True
last_full = old.get('full')


def get(u, headers=None):
    for _ in range(3):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(u, headers=headers or {}), timeout=20))
        except Exception as e:
            err = e
            time.sleep(2)
    print('fail', u.split('?')[0], err)
    return None


# 1) 기름값 기준
fuel = dict(old.get('fuel') or {})
fuel.update({k: v for k, v in json.load(open('data/fuel_base.json')).items() if not k.startswith('_')})
ok = os.environ.get('OPINET_KEY')
if ok:
    j = get(f'https://www.opinet.co.kr/api/avgSidoPrice.do?out=json&code={ok}&prodcd=B027')
    try:
        oil = {o['SIDONM']: float(o['PRICE']) for o in j['RESULT']['OIL']}
        fuel.update(price=round(oil['경기']), ph=round(oil['경기']), pn=round(oil['충남']), plabel='오피넷 보통휘발유 평균',
                    purl='https://www.opinet.co.kr/user/main/mainView.do', pdate=TODAY)
        print('fuel 경기', fuel['ph'], '충남', fuel['pn'])
    except Exception as e:
        print('opinet parse fail, keep old', e)

# 2) 통행료
res = dict(old.get('d') or {})
date = old.get('date', TODAY)
orig = {k: os.environ.get('ORIGIN_' + k.upper(), '') for k in ('h', 'n')}
if KK and all(orig.values()):
    P = json.loads(subprocess.run(['node', '-e', r'''const fs=require("fs"),s=fs.readFileSync("index.html","utf8")+"\n"+fs.readFileSync("data/courses.js","utf8");
const P=eval(s.match(/const P=(\[[\s\S]*?\n\]);/)[1]);console.log(JSON.stringify(P.map(x=>({t:x.t,tr:x.tr,q:x.q,h:x.h,n:x.n,g:x.g||0}))))'''],
                              capture_output=True, text=True, check=True).stdout)
    fix = json.load(open('data/toll_dest.json')) if os.path.exists('data/toll_dest.json') else {}
    full = os.environ.get('FULL') == '1' or MONDAY or FULL_STALE
    if full:
        last_full = TODAY
    names = {x['t'] for x in P}
    res = {t: v for t, v in res.items() if t in names}  # 지운 코스 정리
    for x in P:
        if x['tr'] not in ('car', 'transit') or x['g'] or (not full and x['t'] in res):
            continue
        q = fix.get(x['t'], x['q'][0])
        j = get('https://dapi.kakao.com/v2/local/search/keyword.json?size=1&query=' + urllib.parse.quote(q), H)
        d = (j or {}).get('documents') or []
        if not d:
            print('CHECK no place', x['t'], q); continue
        e = {'to': d[0]['place_name']}
        for k, o in orig.items():
            j = get(f'https://apis-navi.kakaomobility.com/v1/directions?origin={o}&destination={d[0]["x"]},{d[0]["y"]}&summary=true&car_type=1', H)
            r = ((j or {}).get('routes') or [{}])[0]
            if r.get('result_code') != 0:
                continue
            s = r['summary']; toll = s['fare']['toll']
            e[k] = [round(toll / 2 / 100) * 100 if toll else 0, round(s['distance'] / 1000), round(s['duration'] / 60)]
            if x[k] and not (0.4 * x[k] <= e[k][2] <= 2.2 * x[k]):
                print('CHECK', x['t'], k, x[k], e[k][2], d[0]['place_name'], d[0].get('address_name', ''))
        if 'h' in e or 'n' in e:
            res[x['t']] = e
            date = TODAY
        time.sleep(0.1)
else:
    print('toll skipped: KAKAO_REST_KEY/ORIGIN_* not set')

json.dump({'date': date, 'src': '카카오맵 길찾기(추천 경로) 통행료에 경차 50% 감면 적용', 'fuel': fuel, **({'full': last_full} if last_full else {}), 'd': res},
          open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'))
print('courses', len(res))
