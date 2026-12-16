# 뚱플랜 알림 서버 (Cloudflare Workers 무료)

상대의 한마디·찜, 그날 새 코스를 폰 알림으로 보내요. 앱은 `data/push.json`의 주소로 이 서버를 불러요.

- `/vapid` 알림 공개키 (비밀키는 서버가 처음 쓸 때 만들어 KV에 둠)
- `/sub`, `/unsub` 폰의 알림 구독 저장·삭제 (Firebase 로그인 토큰 + 커플 멤버 확인)
- `/notify` 한마디·찜을 같은 커플의 상대 폰에만 보냄
- 예약 실행(08:40·12:40·19:40 KST): `data/courses.js`에서 오늘 `add` 날짜인 코스가 늘었으면 모두에게 알림

배포는 `.github/workflows/push-worker.yml`이 해요. 저장소 Secrets에 `CLOUDFLARE_API_TOKEN`(템플릿 "Edit Cloudflare Workers"),
`CLOUDFLARE_ACCOUNT_ID`가 있어야 하고, Cloudflare 대시보드에서 Workers & Pages를 한 번 열어 workers.dev 주소가 정해져 있어야 해요.
