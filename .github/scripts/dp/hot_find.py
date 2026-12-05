# GitHub Actions(dp-data.yml)에서 저장소 루트를 작업 폴더로 실행. 키는 비밀값(DATA_GO_KR_KEY·KAKAO_REST_KEY)에서만 읽음.
# 요즘 핫한 식당 후보 찾기: 다음(카카오) 웹검색 최신순으로 "해외 브랜드 한국 1호점·상륙" 같은 기사 후보를 모음.
# 후보일 뿐이라 기사를 직접 열어 확인한 뒤에만 HOT에 넣을 것. 결과: hot_candidates.json
import json,re,urllib.request,urllib.parse,time,os
K=os.environ['KAKAO_REST_KEY'].strip()
QS=['12월 1호점 오픈','11월 1호점 오픈 국내','한국 첫 매장 오픈 줄','국내 1호점 오픈 웨이팅','한국 1호점 오픈 버거','한국 1호점 오픈 레스토랑','국내 1호점 오픈 카페 브랜드','국내 상륙 1호점 맛집','국내 첫 매장 오픈 외식 브랜드','해외 외식 브랜드 국내 진출','1호점 오픈 웨이팅','팝업 레스토랑 오픈 성수','미쉐린 셰프 새 레스토랑 오픈','한국 진출 디저트 브랜드 1호점']
TITLE=re.compile(r'1호점|상륙|첫 매장|국내 진출|한국 진출|오픈런|웨이팅|그랜드 오픈|첫선')
FOOD=re.compile(r'버거|피자|카페|커피|레스토랑|식당|맛집|디저트|베이커리|도넛|치킨|라멘|스시|타코|브런치|외식|푸드|다이닝|셰프|빵|훠궈|마라|베이글|쿠키|아이스크림')
ART=re.compile(r'articleView|/article/|/news/(view|read|article)|newsView|view\.php\?|/view/|/\d{8,}|idxno=')
BAD=re.compile(r'dcinside|theqoo|nate\.com|fmkorea|ruliweb|instiz|clien|ppomppu|bobaedream')
CUT=time.strftime('%Y-%m-%d',time.gmtime(time.time()-90*86400))
seen=[]  # 이미 본 기사 거르기는 아침 작업(checked.json hot_seen_urls)이 함
out={}
for q in QS:
    for kind,page in (('web',1),('web',2),('blog',1)):
        u=f'https://dapi.kakao.com/v2/search/{kind}?'+urllib.parse.urlencode({'query':q,'sort':'recency','size':50,'page':page})
        try: docs=json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'Authorization':'KakaoAK '+K}),timeout=15))['documents']
        except Exception as e: print('fail',q,e); continue
        for d in docs:
            t=re.sub(r'<[^>]+>','',d['title']).replace('&quot;','"').replace('&#39;',"'").replace('&amp;','&')
            if d['url'] in seen or BAD.search(d['url']) or d['datetime'][:10]<CUT or (kind=='web' and not ART.search(d['url'])) or not TITLE.search(t) or not FOOD.search(t+d['contents']): continue
            out[d['url']]={'k':kind,'t':t,'u':d['url'],'d':d['datetime'][:10],'c':re.sub(r'<[^>]+>','',d['contents'])[:160]}
        time.sleep(.2)
# 구글 뉴스 RSS (GitHub Actions news.yml이 매일 07:07 KST에 저장소 data/news.json으로 받음): 언론 기사만이라 우선 후보
R='.'
try:
    for x in json.load(open(R+'/data/news.json'))['items']:
        if x['u'] in seen or not (TITLE.search(x['t']) or '오픈' in x['t']): continue
        out[x['u']]={'k':'news','t':x['t']+' ('+x['src']+')','u':x['u'],'d':x['d'],'c':'구글 뉴스 링크라 원문은 제목으로 다시 찾아 확인'}
except Exception as e: print('news.json skip',e)
# 네이버 뉴스 (GitHub Actions naver.yml → data/naver.json): 원문 주소가 바로 있어 가장 먼저 확인
try:
    NV=json.load(open(R+'/data/naver.json'))
    for x in NV.get('news',[]):
        if x['u'] in seen or not (TITLE.search(x['t']) or '오픈' in x['t']): continue
        out[x['u']]={'k':'news','t':x['t']+' (네이버 뉴스)','u':x['u'],'d':x['d'],'c':'원문 기사 주소'}
    W=NV.get('watch',{});T=NV.get('trend',{})
    print('네이버 블로그 최근 14일 글 수(100이면 100개 이상) · 검색 추이 마지막 4주:')
    for n,v in W.items(): print(' ',n,v['n14'],T.get(n,[])[-4:])
except Exception as e: print('naver.json skip',e)
L=sorted(out.values(),key=lambda x:(x['k']!='news',x['d']),reverse=False)
L=sorted(L,key=lambda x:x['d'],reverse=True); L=sorted(L,key=lambda x:x['k']!='news')
json.dump(L,open('data/hot_candidates.json','w'),ensure_ascii=False,indent=1)
print(len(L),'candidates');[print(x['d'],x['t'][:60],x['u'][:80]) for x in L[:25]]
