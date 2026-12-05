"""dp-data.yml 실행기. TASK(쉼표로 여러 개) 또는 예약 실행이면 요일에 맞춰 스크립트를 차례로 돌림.
작업: eat(전체) eat_add(새 코스만) eat_kakao(카카오 부분만 전체) near teat neweat info hot review_sum region_grid(가끔)
예약(매일): neweat, hot, eat_add, review_sum / 월요일 추가: eat_kakao, near, teat, info
하나가 실패해도 나머지는 계속, 끝나면 sanitize.py로 주소의 구·읍 이름 정리·개인정보 단어 검사."""
import os, subprocess, sys, time
D = os.path.dirname(os.path.abspath(__file__))
JOBS = {
    'eat': ('eat_build.py', {}), 'eat_add': ('eat_build.py', {'ADD_MISSING': '1'}), 'eat_kakao': ('eat_build.py', {'KAKAO_ONLY': '1'}),
    'near': ('eat_near.py', {}), 'teat': ('tour_eat.py', {}), 'neweat': ('new_eat.py', {}), 'info': ('info_build.py', {}),
    'hot': ('hot_find.py', {}), 'review_sum': ('review_sum_build.py', {}), 'region_grid': ('region_grid.py', {}),
}
task = (os.environ.get('TASK') or '').strip()
if not task:
    monday = time.gmtime(time.time() + 9 * 3600).tm_wday == 0
    task = 'neweat,hot,eat_add,review_sum' + (',eat_kakao,near,teat,info' if monday else '')
fails = []
for t in [x.strip() for x in task.split(',') if x.strip()]:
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
