# GitHub Actions(dp-data.yml)에서 저장소 루트를 작업 폴더로 실행. 키는 비밀값(DATA_GO_KR_KEY·KAKAO_REST_KEY)에서만 읽음.
# 뭐 먹지 > 동네 맛집: 한국관광공사 TourAPI 음식점(39)을 동네별로 받아 data/teat.json 에 저장
# 동네 목록을 못 받으면(실패 또는 0곳) 그 동네는 기존 목록을 그대로 두고 다음 예약 때 다시 받음(keep.py)
import re,urllib.parse,time,os
from keep import Api,load,save
K=os.environ['DATA_GO_KR_KEY'].strip()
B='https://apis.data.go.kr/B551011/KorService2/'
AREAS={'동탄':(127.09573,37.19994,4000),'수원 행궁동':(127.01404,37.28191,2000),'광교':(127.06692,37.28422,3000),'오산':(127.06681,37.14552,4000),
'병점':(127.03320,37.20675,3000),'천안 불당동':(127.10850,36.81737,4000),'평택':(127.08557,36.99064,4000),
'서울 성수':(127.05606,37.54458,1500),'서울 강남역':(127.0265,37.5017,1800),'서울 홍대':(126.92377,37.55687,1500),'서울 을지로':(126.99098,37.56629,1500),'서울 용산':(126.96482,37.53007,2000)}
CAT={'A05020100':'한식','A05020200':'양식','A05020300':'일식','A05020400':'중식','A05020700':'이색','A05020800':'술집'}
A=Api('관광공사')
def api(op,**q): # 목록, 결과 없으면 [], 실패하면 None
    q.update(serviceKey=K,MobileOS='ETC',MobileApp='DatePlan',_type='json')
    return A.get(B+op+'?'+urllib.parse.urlencode(q,safe='%'),lambda j:(j['response']['body'].get('items') or {}).get('item') or [])
clean=lambda t:re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',t or '')).strip()
PER=int(os.environ.get('PER','20'))
OLD=load('data/teat.json')['d']
out={};kept=[]
for a,(x,y,r) in AREAS.items():
    old=OLD.get(a) or []; was={h['id']:h for h in old}
    items=api('locationBasedList2',mapX=x,mapY=y,radius=r,contentTypeId=39,numOfRows=100,arrange='E')
    items=[i for i in items or [] if i.get('cat3')!='A05020900' and i.get('lclsSystm2')!='FD05'][:PER]
    if not items:
        out[a]=old; kept.append(a); print(a,'못 받음 → 기존',len(old),'곳 유지',flush=True); continue
    L=[]
    for i in items:
        d=api('detailIntro2',contentId=i['contentid'],contentTypeId=39)
        it=(d or [{}])[0]
        L.append({'n':i['title'],'c':CAT.get(i.get('cat3'),''),'m':clean(it.get('firstmenu')) or clean(it.get('treatmenu'))[:40],
          'a':re.sub(r'^(서울특별시|경기도|충청남도)\s+','',i['addr1'])[:40],'id':int(i['contentid']),'mt':i['modifiedtime'][:8],
          'o':clean(it.get('opentimefood'))[:50],'rd':clean(it.get('restdatefood'))[:30]})
        if d is None and L[-1]['id'] in was: L[-1].update({k:was[L[-1]['id']][k] for k in ('m','o','rd')}) # 상세만 실패하면 메뉴·시간은 기존 값
        time.sleep(.1)
    out[a]=L; print(a,len(L),flush=True)
print('total',sum(len(v) for v in out.values()))
if len(kept)==len(AREAS):
    print('모든 동네를 못 받음 → 기존 파일 유지'); raise SystemExit(1)
save('data/teat.json',out,ok=not kept)
