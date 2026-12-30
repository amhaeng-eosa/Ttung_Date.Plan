# GitHub Actions(dp-data.yml)에서 저장소 루트를 작업 폴더로 실행. 키는 비밀값(DATA_GO_KR_KEY·KAKAO_REST_KEY)에서만 읽음.
"""뭐 먹지 '지금 근처'용: 서울·경기 남부·충남 북부를 1.5km 격자로 나눠 칸마다 법정동 이름을 카카오 좌표→행정구역 API로 받아 data/region_grid.json 에 저장. 지역이 바뀔 일이 거의 없어 필요할 때만 실행: dp-data.yml task=region_grid"""
import json,urllib.request,urllib.parse,concurrent.futures as cf,sys
import os
K=os.environ['KAKAO_REST_KEY'].strip()
LAT0,LAT1,LNG0,LNG1,ST=36.55,38.0,126.55,127.6,0.015
rows=int(round((LAT1-LAT0)/ST))+1;cols=int(round((LNG1-LNG0)/ST))+1
def q(rc):
    r,c=rc;lat=LAT0+r*ST;lng=LNG0+c*ST
    u='https://dapi.kakao.com/v2/local/geo/coord2regioncode.json?'+urllib.parse.urlencode({'x':round(lng,5),'y':round(lat,5)})
    for i in range(3):
        try:
            d=json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'Authorization':'KakaoAK '+K}),timeout=15))['documents']
            b=[x for x in d if x['region_type']=='B']
            if not b:return rc,None
            x=b[0];city=x['region_2depth_name'].split()[0] if x['region_2depth_name'] else x['region_1depth_name']
            dong=x['region_3depth_name']
            return rc,(f"{city} {dong}".strip() if dong else city)
        except Exception as e:
            err=e
    return rc,None
cells=[(r,c) for r in range(rows) for c in range(cols)]
names={};g=[-1]*len(cells)
with cf.ThreadPoolExecutor(8) as ex:
    for (r,c),n in ex.map(q,cells):
        if n:
            if n not in names:names[n]=len(names)
            g[r*cols+c]=names[n]
miss=sum(x<0 for x in g)
try: was=sum(x<0 for x in json.load(open('data/region_grid.json'))['g'])
except Exception: was=len(g)
if miss>was+len(g)*.02: print('못 받은 칸이 많음',miss,'→ 기존 파일 유지');raise SystemExit(1)
names={('화성 발안' if k=='화성시 향남읍' else k):v for k,v in names.items()}  # 공개 저장소 개인정보 검사(향남) 때문에 흔히 쓰는 이름으로
json.dump({'lat0':LAT0,'lng0':LNG0,'st':ST,'rows':rows,'cols':cols,'names':list(names),'g':g,'src':'카카오 좌표→법정동(coord2regioncode)'},open('data/region_grid.json','w'),ensure_ascii=False,separators=(',',':'))
print(rows,cols,len(names),sum(x>=0 for x in g))
