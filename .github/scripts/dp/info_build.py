# GitHub Actions(dp-data.yml)에서 저장소 루트를 작업 폴더로 실행. 키는 비밀값(DATA_GO_KR_KEY·KAKAO_REST_KEY)에서만 읽음.
# 코스 카드 '한눈에' 정보: 가격·예약·소요시간·주차·운영시간
# 1) 코스 근거(VER)가 한국관광공사(ktriptips) 페이지인 코스는 TourAPI detailIntro2/detailInfo2 값을 그대로 가져옴
# 2) info_manual.json(공식·지자체·언론 페이지를 직접 열어 확인한 값, 근거 링크+확인일)이 있으면 그 칸을 덮어씀
# API가 실패한 코스는 기존 값을 그대로 둠(keep.py). 모르는 칸은 비워 둠(지어내지 않음). 결과: data/info.json {date, d:{코스이름:{...}}}
import json, re, urllib.parse, time, os
from keep import Api, load, save
D = ''
K = os.environ['DATA_GO_KR_KEY'].strip()
B = 'https://apis.data.go.kr/B551011/KorService2/'
TODAY = time.strftime('%Y-%m-%d', time.gmtime(time.time() + 9 * 3600))

A = Api('관광공사')
def api(op, **q):  # 목록, 결과 없으면 [], 실패하면 None
    q.update(serviceKey=K, MobileOS='ETC', MobileApp='DatePlan', _type='json')
    u = B + op + '?' + urllib.parse.urlencode(q, safe='%')
    return A.get(u, lambda j: (j['response']['body'].get('items') or {}).get('item') or [])

def clean(t):
    t = re.sub(r'<br\s*/?>', ' / ', t or '', flags=re.I)
    t = re.sub(r'<[^>]+>', ' ', t).replace('&nbsp;', ' ').replace('&amp;', '&').replace('&lt;', '<').replace('&gt;', '>')
    t = re.sub(r'\s*/\s*(/\s*)+', ' / ', re.sub(r'\s+', ' ', t)).strip(' /')
    return '' if t in ('-', '없음', '.') else t

def tidy(t):
    t = re.sub(r'\]\s*-\s*', '] ', t); t = re.sub(r'(?<=\S)(※|\[)', r' \1', t); t = re.sub(r'(?<=[^\s\[])- (?=\S)', ' · ', t)
    return t.strip()

def cut(t, n=140):
    return t if len(t) <= n else t[:n].rstrip() + '…'

# 타입별 필드: (운영시간, 쉬는 날, 요금, 주차, 소요시간, 예약)
F = {
    '12': ('usetime', 'restdate', None, 'parking', None, None),
    '14': ('usetimeculture', 'restdateculture', 'usefee', 'parkingculture', 'spendtime', None),
    '15': ('playtime', None, 'usetimefestival', None, 'spendtimefestival', 'bookingplace'),
    '25': (None, None, None, None, 'taketime', None),
    '28': ('usetimeleports', 'restdateleports', 'usefeeleports', 'parkingleports', None, 'reservation'),
    '38': ('opentime', 'restdateshopping', None, 'parkingshopping', None, None),
    '39': ('opentimefood', 'restdatefood', None, 'parkingfood', None, 'reservationfood'),
}
FEE = re.compile(r'요금|입장료|이용료|관람료|체험료|이용 요금|입 장 료')
RSV = re.compile(r'예약|예매')

src = open(D + 'index.html', encoding='utf-8').read() + '\n' + open(D + 'data/courses.js', encoding='utf-8').read()  # 코스는 12/16부터 data/courses.js
ver = json.loads(re.search(r'^const VER=(\{.*\});', src, re.M).group(1))
body = src[src.index('const P=['):src.index('\n];', src.index('const P=['))]
courses = [(t, re.search(r"v:'(\w+)'", l).group(1) if re.search(r"v:'(\w+)'", l) else '') for l in body.split('\n') if l.startswith('{') for t in [re.search(r"t:'((?:[^'\\]|\\.)*)'", l).group(1)]]

# 기간 행사 출처(SRC)가 관광공사 페이지인 코스도 같은 방식으로
for k, lab, url, dt in re.findall(r"^\s*(\w+):\['([^']*)','([^']*)','([^']*)'\]", src[src.index('const SRC='):src.index('};', src.index('const SRC='))], re.M):
    ver.setdefault('src:' + k, [lab, url, dt])
courses = [(t, v or ('src:' + re.search(r"src:'(\w+)'", l).group(1) if re.search(r"src:'(\w+)'", l) else '')) for (t, v), l in zip(courses, [l for l in body.split('\n') if l.startswith('{')])]

OLD = load(D + 'data/info.json')['d']
def was(t):
    """기존 info.json 에서 관광공사로 받은 칸 (직접 확인한 값은 뒤에서 info_manual.json 으로 다시 덮어씀)"""
    e = OLD.get(t) or {}
    s = [x for x in e.get('s') or [] if len(x) > 2 and str(x[2]).startswith('관광공사 수정')]
    return dict({k: x for k, x in e.items() if k in ('hours', 'rest', 'price', 'park', 'dur', 'rsv')}, s=s[-1]) if s else None

out = {}
kept = []
for t, v in courses:
    f0 = A.fails
    if not v or v not in ver or 'ktriptips.com' not in ver[v][1]:
        continue
    cid = re.search(r'/(\d+)', ver[v][1]).group(1)
    com = api('detailCommon2', contentId=cid)
    if not com:  # 영문 페이지(/eng/) 번호는 국문 서비스에 없어서 이름으로 국문 정보를 찾음(이름이 정확히 같을 때만)
        nm = ver[v][0].split(': ', 1)[-1]
        hit = [i for i in api('searchKeyword2', keyword=nm, numOfRows=20) or [] if i['title'].replace(' ', '') == nm.replace(' ', '')]
        if hit:
            cid = hit[0]['contentid']; com = api('detailCommon2', contentId=cid)
    if not com:
        if A.fails > f0 and was(t):
            out[t] = was(t); kept.append(t); print('못 받음 → 기존 값', t); continue
        print('skip', t); continue
    ct, mod = com[0]['contenttypeid'], com[0]['modifiedtime'][:8]
    it = (api('detailIntro2', contentId=cid, contentTypeId=ct) or [{}])[0]
    f = F.get(ct, (None,) * 6)
    g = lambda k: clean(it.get(k)) if k else ''
    e = {'hours': g(f[0]), 'rest': g(f[1]), 'price': g(f[2]), 'park': g(f[3]), 'dur': g(f[4]), 'rsv': g(f[5])}
    if ct == '14' and it.get('parkingfee'):
        e['park'] = (e['park'] + ' · ' if e['park'] else '') + '요금 ' + clean(it['parkingfee'])
    if ct == '28' and it.get('parkingfeeleports'):
        e['park'] = (e['park'] + ' · ' if e['park'] else '') + '요금 ' + clean(it['parkingfeeleports'])
    for r in api('detailInfo2', contentId=cid, contentTypeId=ct) or []:
        n, x = clean(r.get('infoname')), clean(r.get('infotext'))
        if not x:
            continue
        if FEE.search(n) and not e['price']:
            e['price'] = x
        elif RSV.search(n) and not e['rsv']:
            e['rsv'] = x
    e = {k: cut(tidy(x)) for k, x in e.items() if x}
    if A.fails > f0 and was(t):  # 일부 호출만 실패 → 빈 칸은 기존 값으로
        e = {**{k: x for k, x in was(t).items() if k != 's'}, **e}; kept.append(t)
    if e:
        e['s'] = [ver[v][0], ver[v][1] if cid in ver[v][1] else f'https://www.ktriptips.com/kor/{"leisure" if ct == "28" else "culture" if ct == "14" else "tourspot"}/{cid}', f'관광공사 수정 {mod[:4]}-{mod[4:6]}-{mod[6:]}', TODAY]
        out[t] = e
    print(t, ct, list(e), flush=True)
    time.sleep(.1)

# 직접 확인한 값(공식·지자체·언론)으로 덮어쓰기
try:
    man = json.load(open('data/info_manual.json', encoding='utf-8'))
except FileNotFoundError:
    man = {}
for t, m in man.items():
    if t.startswith('_'):
        continue
    e = {k: x for k, x in m.items() if k != 's' and x != ''}
    if t in out:
        out[t].update(e)
        out[t]['s'] = m['s'] + out[t]['s'] if isinstance(out[t]['s'][0], list) else [m['s'], out[t]['s']]
    else:
        out[t] = dict(e, s=m['s'])

# s는 항상 [[라벨,URL,페이지날짜,확인일], ...] 목록
for e in out.values():
    if e['s'] and not isinstance(e['s'][0], list):
        e['s'] = [e['s']]
    e['s'] = [x for i, x in enumerate(e['s']) if x not in e['s'][:i]]  # 똑같은 출처가 두 번 들어가지 않게

print(len(out), 'courses · 기존 값 유지', kept)
save(D + 'data/info.json', out, ok=not A.down)
