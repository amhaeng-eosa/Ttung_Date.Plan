# GitHub Actions(dp-data.yml)에서 저장소 루트를 작업 폴더로 실행. 키는 비밀값(DATA_GO_KR_KEY·KAKAO_REST_KEY)에서만 읽음.
# 뭐 먹지: 동네×메뉴별 카카오맵 검색 상위 가게 3곳을 미리 받아 data/near.json 에 저장
import json,re,os,urllib.request,urllib.parse,time
K=os.environ['KAKAO_REST_KEY'].strip()
s=open('index.html',encoding='utf-8').read()  # MENUS는 앱 코드(index.html)에 있음
menus=json.loads('['+re.search(r"const MENUS=\[(.*?)\];",s,re.S).group(1).replace("'",'"')+']')
AREAS={'동탄':(127.09573,37.19994,2500),'수원 행궁동':(127.01404,37.28191,1500),'광교':(127.06692,37.28422,2000),'오산':(127.06681,37.14552,2500),
'병점':(127.03320,37.20675,2000),'천안 불당동':(127.10850,36.81737,2000),'평택':(127.08557,36.99064,2000),
'서울 성수':(127.05606,37.54458,1200),'서울 강남역':(127.0265,37.5017,1300),'서울 홍대':(126.92377,37.55687,1200),'서울 을지로':(126.99098,37.56629,1000),'서울 용산':(126.96482,37.53007,1500)}
QFIX={'된장·김치찌개 백반':'김치찌개','김밥·라볶이':'김밥','전·막걸리':'전 막걸리','포차 안주':'포차','소갈비·돼지갈비':'갈비','닭볶음탕·찜닭':'찜닭','규동·덮밥':'덮밥','팟타이·태국요리':'태국음식','멕시칸·타코':'타코','해물찜·아구찜':'아구찜','짜장·탕수육':'중식당','마라탕·마라샹궈':'마라탕','곱창·막창':'곱창','우동·소바':'우동','대게·킹크랩':'대게','비빔밥·쌈밥':'쌈밥','보쌈·족발':'족발','인도 커리':'인도커리'}
def kq(q,x,y,r):
    u='https://dapi.kakao.com/v2/local/search/keyword.json?'+urllib.parse.urlencode({'query':q,'x':x,'y':y,'radius':r,'category_group_code':'FD6','sort':'accuracy','size':6})
    for i in range(3):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'Authorization':'KakaoAK '+K}),timeout=15))['documents']
        except Exception as e: time.sleep(2)
    return []
def short(a): # 도로명에서 시·구 빼고 길 이름만
    a=re.sub(r'^(서울|경기|충남)\S*\s+\S+[시구군]\s+','',a); a=re.sub(r'^\S+구\s+','',a); return a
NEAR={}
for a,(x,y,r) in AREAS.items():
    NEAR[a]={}
    for i,(c,m) in enumerate(menus):
        q=QFIX.get(m,m.split('·')[0])
        docs=[d for d in kq(q,x,y,r) if not re.search(r'편의점|카페|베이커리',d['category_name'])][:3]
        NEAR[a][i]=[[d['place_name'],d['category_name'].split(' > ')[-1],int(d['id']),short(d['road_address_name'] or d['address_name']),int(d['distance'] or 0)] for d in docs]
        time.sleep(.05)
    print(a,sum(1 for v in NEAR[a].values() if v),'/',len(menus))

import json as _j,time as _t,os as _o
_j.dump({'date':_t.strftime('%Y-%m-%d',_t.gmtime(_t.time()+9*3600)),'d':NEAR},open('data/near.json','w'),ensure_ascii=False,separators=(',',':'))
print('saved data/near.json')
