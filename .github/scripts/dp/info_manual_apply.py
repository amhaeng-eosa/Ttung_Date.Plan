"""키 없이 data/info_manual.json(직접 확인한 값)을 data/info.json 에 덮어씀. 아침 작업이 manual만 고친 날 deploy.sh가 실행.
info_build.py와 같은 규칙(manual 칸이 이김, 근거 s는 manual 것을 앞에), 같은 링크의 근거는 한 번만."""
import json
info = json.load(open('data/info.json', encoding='utf-8'))
man = json.load(open('data/info_manual.json', encoding='utf-8'))
for t, m in man.items():
    if t.startswith('_'):
        continue
    ms = m.get('s') or []
    ms = ms if ms and isinstance(ms[0], list) else [ms] if ms else []
    cur = info['d'].setdefault(t, {})
    cur.update({k: v for k, v in m.items() if k != 's' and v != ''})
    old = cur.get('s') or []
    old = old if old and isinstance(old[0], list) else [old] if old else []
    urls = {s[1] for s in ms}
    cur['s'] = ms + [s for s in old if s[1] not in urls]
json.dump(info, open('data/info.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('info_manual applied', len(man) - 1)
