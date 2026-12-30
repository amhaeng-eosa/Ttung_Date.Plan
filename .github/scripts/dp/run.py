"""dp-data.yml 실행기. TASK(쉼표로 여러 개) 또는 예약 실행이면 파일마다 날짜를 보고 받을 때가 된 스크립트만 차례로 돌림.
작업: eat(전체) eat_add(새 코스만) eat_kakao(카카오 부분만 전체) near teat neweat info hot review_sum region_grid(가끔)
예약(3시간마다 확인):
- 매일: neweat.json 이 오늘 것이 아니면 neweat, hot, eat_add, review_sum
- 주 1회(월요일, 또는 7일 넘게 묵었을 때): eat_kakao·near / teat / info 를 각각 자기 파일 날짜로 판단
받다가 실패한 파일은 기존 내용과 기존 날짜가 남으므로(keep.py) 다음 예약 때 그것만 다시 받음.
  (12/28 전에는 near.json 날짜 하나로 묶음 전체를 판단해서, teat 만 실패하면 다음 주까지 그대로였음)
하나가 실패해도 나머지는 계속, 끝나면 sanitize.py로 주소의 구·읍 이름 정리·개인정보 단어 검사.
--check: 돌릴 게 있는지만 보고 GITHUB_OUTPUT 에 skip=true/false 를 적음."""
import calendar, json, os, subprocess, sys, time
D = os.path.dirname(os.path.abspath(__file__))
JOBS = {
    'eat': ('eat_build.py', {}), 'eat_add': ('eat_build.py', {'ADD_MISSING': '1'}), 'eat_kakao': ('eat_build.py', {'KAKAO_ONLY': '1'}),
    'near': ('eat_near.py', {}), 'teat': ('tour_eat.py', {}), 'neweat': ('new_eat.py', {}), 'info': ('info_build.py', {}),
    'hot': ('hot_find.py', {}), 'review_sum': ('review_sum_build.py', {}), 'region_grid': ('region_grid.py', {}),
}
now = time.time() + 9 * 3600  # KST를 UTC처럼 다룸


def age(name):
    """data/<name>.json 의 date 가 며칠 전인지. 파일이 없거나, 날짜가 없거나, 모든 칸이 비었으면 아주 오래된 걸로 침."""
    try:
        j = json.load(open(f'data/{name}.json', encoding='utf-8'))
        if not any(j['d'].values()):
            return 999
        return int(now // 86400) - calendar.timegm(time.strptime(j['date'], '%Y-%m-%d')) // 86400
    except Exception:
        return 999


def due():
    monday = time.gmtime(now).tm_wday == 0
    weekly = lambda name: age(name) >= (1 if monday else 7)
    t = ['neweat', 'hot', 'eat_add', 'review_sum'] if age('neweat') >= 1 else []
    if weekly('near'):
        t += ['eat_kakao', 'near']
    return t + [n for n in ('teat', 'info') if weekly(n)]


if __name__ == '__main__':
    if '--check' in sys.argv:
        t = due()
        print('받을 것:', t or '없음 (건너뜀)', {n: age(n) for n in ('neweat', 'near', 'teat', 'info')})
        with open(os.environ.get('GITHUB_OUTPUT', '/dev/null'), 'a') as o:
            o.write(f'skip={"false" if t else "true"}\n')
        raise SystemExit
    todo = [x.strip() for x in (os.environ.get('TASK') or '').split(',') if x.strip()] or due()
    print('할 일:', todo)
    fails = []
    for t in todo:
        if t not in JOBS:
            print('unknown task', t); fails.append(t); continue
        f, env = JOBS[t]
        print(f'::group::{t} ({f})', flush=True)
        r = subprocess.run([sys.executable, os.path.join(D, f)], env={**os.environ, **env})
        print('::endgroup::', flush=True)
        if r.returncode:
            print(f'::warning::{t} failed ({r.returncode})'); fails.append(t)
    subprocess.run([sys.executable, os.path.join(D, 'sanitize.py')], check=True)
    print('failed:', fails or 'none')
