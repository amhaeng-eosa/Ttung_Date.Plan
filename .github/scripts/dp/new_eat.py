# GitHub Actions(dp-data.yml)에서 저장소 루트를 작업 폴더로 실행. 키는 비밀값(DATA_GO_KR_KEY·KAKAO_REST_KEY)에서만 읽음.
# 뭐 먹지 > 동네별 새로 연 식당: 행정안전부 일반음식점 인허가(data.go.kr 15154916)에서 최근 60일 인허가·영업 중인 곳을
# 동네 중심 반경 안에서 골라 data/neweat.json 에 저장. 키는 data.go.kr 비밀값.
import json,re,time,urllib.request,urllib.parse,math
import os
K=urllib.parse.unquote(os.environ['DATA_GO_KR_KEY'].strip())
try:
    import pyproj; T=pyproj.Transformer.from_crs('EPSG:5174','EPSG:4326',always_xy=True)
except Exception:
    import subprocess; subprocess.run(['pip','install','-q','pyproj']); import pyproj; T=pyproj.Transformer.from_crs('EPSG:5174','EPSG:4326',always_xy=True)
AREAS={'동탄':(37.19994,127.09573,3500,['화성시']),'수원 행궁동':(37.28191,127.01404,1500,['수원시 팔달구']),'광교':(37.28422,127.06692,2500,['수원시 영통구','용인시 수지구']),
'오산':(37.14552,127.06681,3500,['오산시']),'병점':(37.20675,127.0332,2500,['화성시']),'천안 불당동':(36.81737,127.1085,3000,['천안시']),'평택':(36.99064,127.08557,3000,['평택시']),
'서울 성수':(37.54458,127.05606,1200,['성동구']),'서울 강남역':(37.5017,127.0265,1300,['강남구','서초구']),'서울 홍대':(37.55687,126.92377,1200,['마포구']),
'서울 을지로':(37.56629,126.99098,1000,['서울특별시 중구']),'서울 용산':(37.53007,126.96482,1500,['용산구'])}
SINCE=time.strftime('%Y%m%d',time.gmtime(time.time()+9*3600-60*86400))
SKIP=re.compile(r'기타|출장조리|키즈카페|이동조리|라이브카페|감성주점|정종|룸|단란')
def get(addr,page):
    q={'serviceKey':K,'pageNo':page,'numOfRows':100,'returnType':'json','cond[LCPMT_YMD::GTE]':SINCE,'cond[SALS_STTS_CD::EQ]':'01','cond[ROAD_NM_ADDR::LIKE]':addr}
    u='https://apis.data.go.kr/1741000/general_restaurants/info?'+urllib.parse.urlencode(q)
    for i in range(4):
        try:
            b=json.load(urllib.request.urlopen(u,timeout=25))['response']['body']
            return int(b.get('totalCount') or 0),(b.get('items') or {}).get('item') or []
        except Exception: time.sleep(3)
    return 0,[]
def km(a,b):
    r=math.pi/180;h=math.sin((b[0]-a[0])*r/2)**2+math.cos(a[0]*r)*math.cos(b[0]*r)*math.sin((b[1]-a[1])*r/2)**2
    return 12742*math.asin(math.sqrt(h))
cache={}
def rows(addr):
    if addr in cache: return cache[addr]
    tot,L=get(addr,1); p=2
    while len(L)<tot and p<=10:
        L+=get(addr,p)[1]; p+=1
    cache[addr]=L; return L
out={}
for a,(lat,lng,r,addrs) in AREAS.items():
    res=[]
    for ad in addrs:
        for x in rows(ad):
            if SKIP.search(x.get('BZSTAT_SE_NM') or '') or not x.get('CRD_INFO_X'): continue
            lo,la=T.transform(float(x['CRD_INFO_X']),float(x['CRD_INFO_Y']))
            d=km((lat,lng),(la,lo))*1000
            if d>r: continue
            road=re.sub(r'^\S+\s+\S+[시군]\s+(\S+[구]\s+)?','',x['ROAD_NM_ADDR'] or x['LOTNO_ADDR'] or '')
            road=re.sub(r'\s*\(.*$','',road)[:30]
            res.append({'n':x['BPLC_NM'],'c':x['BZSTAT_SE_NM'],'d':x['LCPMT_YMD'],'a':road,'m':int(d)})
    res.sort(key=lambda z:z['d'],reverse=True)
    out[a]=res[:15]; print(a,len(res),flush=True)

import json as _j,time as _t,os as _o
if not any(out.values()):
    print('모든 동네 0곳 (API 응답 없음?) → 기존 파일 유지');raise SystemExit(1)
_j.dump({'date':_t.strftime('%Y-%m-%d',_t.gmtime(_t.time()+9*3600)),'d':out},open('data/neweat.json','w'),ensure_ascii=False,separators=(',',':'))
print('saved data/neweat.json')
