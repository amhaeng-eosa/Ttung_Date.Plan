"""예약 실행이 이미 최신이면 건너뛰기. GitHub 예약 실행은 12~18시간씩 늦게 돌 때가 있어서
예약 시간을 하루 여러 번 걸어 두고, 이미 갱신된 날에는 바로 끝냄 (커밋·Pages 배포도 안 생김).
사용: fresh.py <json 파일> <필드(점으로 하위 키)> today   → 필드 날짜가 오늘(KST)이면 skip
      fresh.py <json 파일> <필드> <시간>                  → 필드 시각이 그 시간 안이면 skip
필드 값은 'YYYY-MM-DD' 또는 'YYYY-MM-DD HH:MM ...' (KST). 결과는 GITHUB_OUTPUT의 skip=true/false."""
import calendar, json, os, sys, time
f, field, rule = sys.argv[1:4]
now = time.time() + 9 * 3600  # KST를 UTC처럼 다룸
skip = False
try:
    v = json.load(open(f))
    for k in field.split('.'):
        v = v[k]
    v = str(v)
    if rule == 'today':
        skip = v[:10] == time.strftime('%Y-%m-%d', time.gmtime(now))
    else:
        t = calendar.timegm(time.strptime(v[:16], '%Y-%m-%d %H:%M'))
        skip = 0 <= now - t < float(rule) * 3600
    print(f'{f} {field}={v} → {"건너뜀" if skip else "실행"}')
except Exception as e:
    print('확인 못 함, 그냥 실행:', e)
with open(os.environ.get('GITHUB_OUTPUT', '/dev/null'), 'a') as o:
    o.write(f'skip={"true" if skip else "false"}\n')
