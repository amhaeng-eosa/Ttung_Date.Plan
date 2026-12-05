"""공개 저장소에 올리기 전 데이터 정리(build_app.py와 같은 규칙): 가게 주소의 '천안시 서북구', '화성시 향남읍' 같은
구·읍 이름을 지우고, 위치를 드러내는 단어가 남은 파일은 커밋하지 않도록 git checkout 으로 되돌림."""
import re, subprocess
FILES = ['eat', 'near', 'teat', 'neweat', 'info', 'review_sum', 'hot_candidates', 'toll', 'region_grid']
for n in FILES:
    p = f'data/{n}.json'
    try:
        t = open(p, encoding='utf-8').read()
    except FileNotFoundError:
        continue
    t2 = re.sub(r'(천안시) 서북구 ', r'\1 ', t)
    t2 = re.sub(r'(화성시(?: 만세구)?) 향남읍 ', r'\1 ', t2)
    bad = [w for w in ['향남', '서북구', '여친', '내 집'] if w in t2]
    if bad:
        print(f'::warning::{p} has {bad} → 이번엔 커밋 안 함')
        subprocess.run(['git', 'checkout', '--', p])
        continue
    if t2 != t:
        open(p, 'w', encoding='utf-8').write(t2)
print('sanitize done')
