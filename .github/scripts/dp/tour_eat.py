# GitHub Actions(dp-data.yml)에서 저장소 루트를 작업 폴더로 실행. 키는 비밀값(DATA_GO_KR_KEY·KAKAO_REST_KEY)에서만 읽음.
# 뭐 먹지 > 동네 맛집: 한국관광공사 TourAPI 음식점(39)을 동네별로 받아 data/teat.json 에 저장
import json,re,urllib.request,urllib.parse,time
import os
K=os.environ['DATA_GO_KR_KEY'].strip()
B='https://apis.data.go.kr/B551011/KorService2/'
AREAS={'동탄':(127.09573,37.19994,4000),'수원 행궁동':(127.01404,37.28191,2000),'광교':(127.06692,37.28422,3000),'오산':(127.06681,37.14552,4000),
'병점':(127.03320,37.20675,3000),'천안 불당동':(127.10850,36.81737,4000),'평택':(127.08557,36.99064,4000),
'서울 성수':(127.05606,37.54458,1500),'서울 강남역':(127.0265,37.5017,1800),'서울 홍대':(126.92377,37.55687,1500),'서울 을지로':(126.99098,37.56629,1500),'서울 용산':(126.96482,37.53007,2000)}
CAT={'A05020100':'한식','A05020200':'양식','A05020300':'일식','A05020400':'중식','A05020700':'이색','A05020800':'술집'}
def api(op,**q):
    q.update(serviceKey=K,MobileOS='ETC',MobileApp='DatePlan',_type='json')
    u=B+op+'?'+urllib.parse.urlencode(q,safe='%')
    for i in range(3):
        try: return json.load(urllib.request.urlopen(u,timeout=20))['response']['body']
        except Exception: time.sleep(3)
    return None
clean=lambda t:re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',t or '')).strip()
PER=int(__import__('os').environ.get('PER','20'))
out={}
for a,(x,y,r) in AREAS.items():
    b=api('locationBasedList2',mapX=x,mapY=y,radius=r,contentTypeId=39,numOfRows=100,arrange='E')
    items=(b and b['items'] and b['items']['item']) or []
    items=[i for i in items if i.get('cat3')!='A05020900' and i.get('lclsSystm2')!='FD05'][:PER]
    L=[]
    for i in items:
        d=api('detailIntro2',contentId=i['contentid'],contentTypeId=39)
        it=(d and d['items'] and d['items']['item'][0]) or {}
        L.append({'n':i['title'],'c':CAT.get(i.get('cat3'),''),'m':clean(it.get('firstmenu')) or clean(it.get('treatmenu'))[:40],
          'a':re.sub(r'^(서울특별시|경기도|충청남도)\s+','',i['addr1'])[:40],'id':int(i['contentid']),'mt':i['modifiedtime'][:8],
          'o':clean(it.get('opentimefood'))[:50],'rd':clean(it.get('restdatefood'))[:30]})
        time.sleep(.1)
    out[a]=L; print(a,len(L),flush=True)
print('total',sum(len(v) for v in out.values()))


import json as _j,time as _t,os as _o
_j.dump({'date':_t.strftime('%Y-%m-%d',_t.gmtime(_t.time()+9*3600)),'d':out},open('data/teat.json','w'),ensure_ascii=False,separators=(',',':'))
print('saved data/teat.json')
