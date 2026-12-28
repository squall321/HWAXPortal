# SSO 그룹 값 확인 — 계획

> 요청서 [request.md](request.md) · 할 일 [checklist.md](checklist.md) · 결정과 까닭 [context-notes.md](context-notes.md)

SSO가 보내는 그룹을 권한에 연결할지 정하려면 어떤 값이 몇 개 오는지부터 알아야 한다. 값을 따로 받아 두고 본인과 관리자가 보게만 한다.

## 짓는 것

| 자리 | 무엇 |
|---|---|
| 설정 `SAML_ATTR_GROUPS_VIEW` | 볼 항목의 전체 이름. 비우면 아무것도 받지 않는다(기본) |
| 원장 파일의 새 표 `sso_groups` | 사람마다 한 줄 — 값 목록 · 원래 개수 · 잘림 · 받은 시각 |
| `complete_login` | 로그인 때 그 표에만 적는다. 실패해도 로그인은 계속된다 |
| `saml_provider` 누락 로그 | 검사 대상에 새 설정을 더한다 |
| `GET /auth/me` | `dept_id`는 늘, `sso_groups*` 네 칸은 설정을 켰을 때만 |
| `GET /auth/local/users` | 설정을 켰을 때만 줄마다 개수와 시각 |
| `GET /auth/local/users/{email}/sso-groups` | 한 사람의 값 전체(관리자) |
| `GET /auth/local/sso-groups` | 값별 인원수(관리자) |
| 사용자 관리 화면 | 「SSO 그룹」 칸, 눌러서 펴는 값 목록, 값별 인원수 상자 |

## 칸의 뜻

| `sso_groups_at` | `sso_groups` | `sso_groups_count` | 뜻 |
|---|---|---|---|
| `null` | `null` | `null` | 설정을 켠 뒤 아직 SSO로 로그인하지 않았다 |
| 시각 | `null` | `null` | 로그인했는데 항목이 오지 않았다 |
| 시각 | `[]` | `0` | 항목은 왔고 값이 0개다 |
| 시각 | 목록 | 원래 개수 | 받았다. `sso_groups_truncated`가 참이면 목록이나 값이 잘렸다 |

## 차례

1. 백엔드와 시험 → 확인 기준 여섯을 시험으로 본다
2. 관리자 화면 → 빌드 · 임시 포털로 눈으로 본다
3. 포털 전체 회귀 → main → dev 재기동 → cae00 편지함
