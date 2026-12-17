# 뚱플랜 알림 서버 (Cloudflare Workers 무료)

상대의 한마디·찜, 그날 새 코스를 폰 알림으로 보내요. 앱은 `data/push.json`의 주소로 이 서버를 불러요.

- `/vapid` 알림 공개키 (비밀키는 서버가 처음 쓸 때 만들어 KV에 둠)
- `/sub`, `/unsub` 폰의 알림 구독 저장·삭제 (Firebase 로그인 토큰 + 커플 멤버 확인)
- `/notify` 한마디·찜을 같은 커플의 상대 폰에만 보냄
- 예약 실행(08:40·12:40·19:40 KST): `data/courses.js`에서 오늘 `add` 날짜인 코스가 늘었으면 모두에게 알림

배포는 `.github/workflows/push-worker.yml`이 해요. 저장소 Secrets에 `CLOUDFLARE_API_TOKEN`(템플릿 "Edit Cloudflare Workers"),
`CLOUDFLARE_ACCOUNT_ID`가 있어야 하고, Cloudflare 대시보드에서 Workers & Pages를 한 번 열어 workers.dev 주소가 정해져 있어야 해요.

## 알림이 안 올 때 (12/17 추가)
- `GET /status`: 서버에 등록된 폰 수, 마지막 새 코스 확인 결과(`course`), 마지막으로 실제 보낸 결과(`courseSent`), 마지막 한마디·찜 알림(`notify`)과 테스트(`test`) 결과. 숫자와 푸시 서버 상태 코드(예: 201, 403 BadJwtToken)만 담겨요.
- 앱 설정 > 알림에 같은 내용이 한 줄로 보이고, **테스트 알림** 버튼은 그 폰에만 알림을 보내 결과를 보여 줘요.
- 등록된 폰이 하나도 없을 때는 그날 코스를 '보냄'으로 표시하지 않아요. 그래서 아침 확인 뒤에 알림을 켜도 낮·저녁 확인 때 그날 새 코스 알림을 받아요.
