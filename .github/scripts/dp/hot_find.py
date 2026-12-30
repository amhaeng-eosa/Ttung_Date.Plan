# GitHub Actions(dp-data.yml)에서 저장소 루트를 작업 폴더로 실행. 키는 비밀값(DATA_GO_KR_KEY·KAKAO_REST_KEY)에서만 읽음.
# 요즘 핫한 식당 후보 찾기: 다음(카카오) 웹검색 최신순으로 "해외 브랜드 한국 1호점·상륙" 같은 기사 후보를 모음.
# 후보일 뿐이라 기사를 직접 열어 확인한 뒤에만 HOT에 넣을 것. 결과: hot_candidates.json
# 12/30: 이미 앱에 있는 가게·해외 매장 기사와 같은 가게 반복 기사가 목록을 채워서 새 가게가 묻히던 것 정리.
#  - 순서: w:1(naver_watch.json 에서 지켜보던 이름의 기사) → near:1(경기 남부·천안 지명) → 나머지 기사 → 블로그
#  - same: 같은 가게로 보이는 다른 기사 수
import json,re,urllib.request,urllib.parse,time,os
M=time.gmtime(time.time()+9*3600).tm_mon
K=os.environ['KAKAO_REST_KEY'].strip()
QS=[f'{M}월 1호점 오픈',f'{(M-2)%12+1}월 1호점 오픈 국내','한국 첫 매장 오픈 줄','국내 1호점 오픈 웨이팅','한국 1호점 오픈 버거','한국 1호점 오픈 레스토랑','국내 1호점 오픈 카페 브랜드','국내 상륙 1호점 맛집','국내 첫 매장 오픈 외식 브랜드','해외 외식 브랜드 국내 진출','1호점 오픈 웨이팅','팝업 레스토랑 오픈 성수','미쉐린 셰프 새 레스토랑 오픈','한국 진출 디저트 브랜드 1호점',
 '플래그십 매장 오픈 카페','새 외식 브랜드 1호점 문 열어','흑백요리사 셰프 새 식당 오픈','수원 신상 맛집 오픈','동탄 신상 맛집 오픈','천안 신상 맛집 오픈','분당 판교 1호점 오픈']
TITLE=re.compile(r'1호점|상륙|첫 매장|국내 진출|한국 진출|오픈런|웨이팅|그랜드 오픈|첫선')
# 뉴스는 제목이 짧아서 넓게: 문을 연 소식이거나 가게를 소개하는 기사 (정치·실적 기사는 아래 ABROAD·BIZ로 거름)
NEWS=re.compile(r'\d호점|플래그십|상륙|첫 매장|국내 진출|한국 진출|오픈|개점|문 연|문 열|문을 연|문을 열|첫선|론칭|런칭|선보[여이]|새단장|맛집|레스토랑|식당 \d+곳|빕 구르망|줄 서|신규 매장|외식 영토')
ABROAD=re.compile(r'미국|뉴욕|日|일본|도쿄|오사카|신주쿠|美|中|중국|상하이|대만|베트남|호치민|하노이|태국|방콕|필리핀|말레이시아|인도네시아|싱가포르|몽골|우즈베키스탄|카자흐|에티오피아|아프리카|인도\b|유럽|파리 1호점|런던|캐나다|새크라멘토|북가주|\bLA\b|H ?마트|두바이|중동|호주|해외 영토|글로벌 공략')
KOR=re.compile(r'국내|한국|서울|강남|성수|명동|홍대|연남|한남|용산|이촌|잠실|여의도|압구정|청담|신사|광화문|종로|을지로|대학로|서촌|북촌|판교|분당|서현|수원|동탄|천안|평택|오산|화성|용인|광교|경기|더현대|신세계|롯데|스타필드')
BIZ=re.compile(r'매출|영업이익|주가|투자|실적|채용|창업|가맹점주|공정위|브리핑|Weekly|이모저모|레이더|단신|결산|리뷰\]|케이크 예약|식당 예약|크리스마스 (외식|예약)')
NEARBY=re.compile(r'수원|동탄|천안|평택|오산|화성|용인|광교|기흥|분당|서현|판교|병점|아산|타임빌라스|스타필드 (안성|수원)')
FOOD=re.compile(r'버거|피자|카페|커피|레스토랑|식당|맛집|디저트|베이커리|도넛|치킨|라멘|스시|타코|브런치|외식|푸드|다이닝|셰프|빵|훠궈|마라|베이글|쿠키|아이스크림')
ART=re.compile(r'articleView|/article/|/news/(view|read|article)|newsView|view\.php\?|/view/|/\d{8,}|idxno=')
BAD=re.compile(r'dcinside|theqoo|nate\.com|fmkorea|ruliweb|instiz|clien|ppomppu|bobaedream')
CUT=time.strftime('%Y-%m-%d',time.gmtime(time.time()-90*86400))
seen=[]  # 이미 본 기사 거르기는 아침 작업(checked.json hot_seen_urls)이 함
nz=lambda t:re.sub(r'[\W_]','',t).lower()
# 앱 HOT에 이미 있는 이름(두 글자 이하는 다른 말과 겹쳐서 제외)과, 지켜보는 이름(블로그만 있어 보류 중인 곳)
HOT=[]; WATCH=[]
try:
    c=open('data/courses.js',encoding='utf-8').read(); c=c[c.index('const HOT=['):]
    HOT=[nz(n) for n in re.findall(r"\{n:'([^']+)'",c) if len(nz(n))>=3]
except Exception as e: print('HOT skip',e)
try: WATCH=[n.split()[0] if len(n.split()[0])>=3 else n for n in json.load(open('data/naver_watch.json',encoding='utf-8'))['names']]
except Exception as e: print('watch skip',e)
def news_ok(t):
    if any(nz(w) in nz(t) for w in WATCH): return True
    if any(h in nz(t) for h in HOT) or BIZ.search(t) or (ABROAD.search(t) and not KOR.search(t)): return False
    return bool(NEWS.search(t))
out={}
for q in QS:
    for kind,page in (('web',1),('web',2),('blog',1)):
        u=f'https://dapi.kakao.com/v2/search/{kind}?'+urllib.parse.urlencode({'query':q,'sort':'recency','size':50,'page':page})
        try: docs=json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'Authorization':'KakaoAK '+K}),timeout=15))['documents']
        except Exception as e: print('fail',q,e); continue
        for d in docs:
            t=re.sub(r'<[^>]+>','',d['title']).replace('&quot;','"').replace('&#39;',"'").replace('&amp;','&')
            if d['url'] in seen or BAD.search(d['url']) or d['datetime'][:10]<CUT or (kind=='web' and not ART.search(d['url'])) or not TITLE.search(t) or not FOOD.search(t+d['contents']) or any(h in nz(t) for h in HOT) or (ABROAD.search(t) and not KOR.search(t)): continue
            out[d['url']]={'k':kind,'t':t,'u':d['url'],'d':d['datetime'][:10],'c':re.sub(r'<[^>]+>','',d['contents'])[:160]}
        time.sleep(.2)
# 구글 뉴스 RSS (GitHub Actions news.yml이 매일 07:07 KST에 저장소 data/news.json으로 받음): 언론 기사만이라 우선 후보
R='.'
try:
    for x in json.load(open(R+'/data/news.json'))['items']:
        if x['u'] in seen or not news_ok(x['t']): continue
        out[x['u']]={'k':'news','t':x['t']+' ('+x['src']+')','u':x['u'],'d':x['d'],'c':'구글 뉴스 링크라 원문은 제목으로 다시 찾아 확인'}
except Exception as e: print('news.json skip',e)
# 네이버 뉴스 (GitHub Actions naver.yml → data/naver.json): 원문 주소가 바로 있어 가장 먼저 확인
try:
    NV=json.load(open(R+'/data/naver.json'))
    for x in NV.get('news',[]):
        if x['u'] in seen or not (x.get('w') or news_ok(x['t'])): continue
        out[x['u']]={'k':'news','t':x['t']+' (네이버 뉴스)','u':x['u'],'d':x['d'],'c':'원문 기사 주소',**({'w':1,'c':'원문 기사 주소 · 지켜보던 '+x['q']+' 이름이 나온 기사'} if x.get('w') else {})}
    W=NV.get('watch',{});T=NV.get('trend',{})
    print('네이버 블로그 최근 14일 글 수(100이면 100개 이상) · 검색 추이 마지막 4주:')
    for n,v in W.items(): print(' ',n,v['n14'],T.get(n,[])[-4:])
except Exception as e: print('naver.json skip',e)
# 같은 가게 기사 묶기: 따옴표 안 이름이나 제목 앞 상호가 같으면 최신 기사 하나만 남기고 same 에 개수
GEN=re.compile(r'^(오픈|개점|국내|한국|서울|현장|단독|포토|신규|디저트|브랜드|레스토랑|베이커리|플래그십|크리스마스|연말|맛집|카페|커피|웨이팅|매장|스토어|첫|새|올해|요즘)+$')
def names(t):
    t=re.sub(r'\((네이버 뉴스|[^()]{2,20})\)$','',t).strip(); t=re.sub(r'^\s*\[[^\]]*\]\s*','',t)
    q=[nz(x) for x in re.findall(r"['‘’\"“”〈<]([^'‘’\"“”〉>]{2,16})['‘’\"“”〉>]",t)]
    q+=[nz(t.split(',')[0])] if ',' in t[:12] else []
    return {x for x in q if len(x)>=3 and not GEN.match(x)}
L=sorted(out.values(),key=lambda x:x['d'],reverse=True)
K=[]
for x in L:
    if x['k']!='news': K.append(x); continue
    ns=names(x['t']); y=next((y for y in K if y['k']=='news' and (ns&y['_n'] or any(n in nz(y['t']) for n in ns) or any(n in nz(x['t']) for n in y['_n']))),None)
    if y:
        y['same']=y.get('same',0)+1; y['_n']|=ns
        if 'news.google.com' in y['u'] and 'news.google.com' not in x['u']: y.update(u=x['u'],c=x['c'],t=x['t'],d=x['d'])  # 원문 주소가 있는 기사를 대표로
        continue
    x['_n']=ns; K.append(x)
for x in K:
    x.pop('_n',None)
    if any(nz(w) in nz(x['t']) for w in WATCH): x['w']=1
    if NEARBY.search(x['t']): x['near']=1
L=sorted(K,key=lambda x:(x['k']!='news',not x.get('w'),not x.get('near')))  # 안에서는 최신순 유지
if not L: print('후보 0개 → 기존 파일 유지'); raise SystemExit(1)
json.dump(L,open('data/hot_candidates.json','w'),ensure_ascii=False,indent=1)
print(len(L),'candidates (기사',sum(x['k']=='news' for x in L),')');[print(x['d'],'★지켜보던 곳' if x.get('w') else '가까움' if x.get('near') else '',x['t'][:60],f"(같은 가게 기사 +{x['same']})" if x.get('same') else '',x['u'][:80]) for x in L[:40]]
