# GitHub Actions(dp-data.yml)에서 저장소 루트를 작업 폴더로 실행. 키는 비밀값(DATA_GO_KR_KEY·KAKAO_REST_KEY)에서만 읽음.
# review_sum_spec.json(요약 문장 + 근거 글 링크) → 앱 데이터 data/review_sum.json
# spec: {코스: {"good": [문장, 링크, 글날짜], "bad": [...], "q": 검색어, "n": 후기 수, "chk": 요약일}}
import json
D = 'data/'
spec = json.load(open(D + 'review_sum_spec.json', encoding='utf-8'))
out = {t: {k: v for k, v in s.items()} for t, s in spec.items() if not t.startswith('_')}
date = max((s.get('chk', '') for s in out.values()), default='')
json.dump({'date': date, 'd': out}, open(D + 'review_sum.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('saved data/review_sum.json', len(out))
