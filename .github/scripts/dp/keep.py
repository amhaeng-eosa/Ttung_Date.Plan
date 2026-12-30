"""dp 스크립트 공통: API가 안 될 때 기존 데이터를 지우지 않게 하는 도구.
(12/28 관광공사 서버가 14분 내내 응답이 없었는데 teat.json 이 전 동네 0곳으로 덮어써진 일 때문)
- Api.get(url): 성공하면 JSON, 실패하면 None. '실패(None)'와 '결과 없음([])'을 꼭 구분해서 쓸 것.
  연속 3번 완전히 실패하면 서버가 죽은 걸로 보고 남은 호출은 바로 None (몇십 분씩 헛돌지 않게).
- load(path): 기존 파일 (없거나 깨졌으면 빈 값)
- save()는 내용이 기존의 60% 아래로 갑자기 줄면 저장하지 않고 끝냄 (성공 응답인데 내용이 비어서 온 경우)
- save(path, d, ok): ok=False(못 받은 게 있음)면 날짜를 기존 날짜로 둬서, run.py가 다음 예약 때(3시간 간격) 다시 받게 함."""
import json, os, time, urllib.request

TODAY = time.strftime('%Y-%m-%d', time.gmtime(time.time() + 9 * 3600))


class Api:
    def __init__(self, name, tries=3, timeout=20, wait=3, limit=3):
        self.name, self.tries, self.timeout, self.wait, self.limit = name, tries, timeout, wait, limit
        self.fails = 0   # 완전히 실패한 호출 수
        self.streak = 0  # 연속 실패

    @property
    def down(self):
        return self.streak >= self.limit

    def get(self, url, pick=lambda j: j, headers=None):
        """pick: 응답에서 쓸 부분을 꺼내는 함수. 오류 응답이라 못 꺼내면 실패로 침."""
        if self.down:
            self.fails += 1
            return None
        err = None
        for i in range(self.tries):
            try:
                r = pick(json.load(urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}), timeout=self.timeout)))
                self.streak = 0
                return r
            except Exception as e:
                err = e
                if i < self.tries - 1:
                    time.sleep(self.wait)
        self.fails += 1
        self.streak += 1
        print(f'{self.name} 실패: {type(err).__name__} {str(err)[:80]}', flush=True)  # 주소에는 키가 있어서 안 찍음
        if self.down:
            print(f'::warning::{self.name} 응답 없음 (연속 {self.limit}번) → 남은 호출은 건너뛰고 기존 데이터 유지', flush=True)
        return None


def load(path):
    try:
        j = json.load(open(path, encoding='utf-8'))
        return j if isinstance(j.get('d'), dict) else {'date': '', 'd': {}}
    except Exception:
        return {'date': '', 'd': {}}


def filled(d):
    """채워진 칸 수: 동네별 목록이면 빈 목록이 아닌 동네 수, 코스·메뉴별 묶음이면 값이 있는 칸 수"""
    return sum(sum(map(bool, v.values())) if isinstance(v, dict) else bool(v) for v in d.values())


def save(path, d, ok=True):
    old = load(path)
    if filled(d) < filled(old['d']) * .6:
        print(f"::warning::{path} 내용이 갑자기 줄어서 ({filled(old['d'])} → {filled(d)}) 저장 안 함, 기존 파일 유지")
        raise SystemExit(1)
    date = TODAY if ok or not old['d'] else old.get('date') or ''
    # 오늘 이미 다 받은 파일을 다시 받다 실패하면 날짜는 오늘 그대로 → 내용은 기존 것이라 다시 받을 필요 없음
    json.dump({'date': date, 'd': d}, open(path, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print(f'saved {path} ({date})' + ('' if ok else ' · 못 받은 곳은 기존 목록 유지, 다음 예약 때 다시 받음'))
