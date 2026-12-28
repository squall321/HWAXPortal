# 부른 사람의 자격으로 StepForge와 DynaForge를 부르기

2026-12-28에 지었다. 포털 `backend/app/catalog/link.py`, 게이트웨이 `rest_proxy.py`. 요청서의 두 문장을 지키려는 것이다. 「공용 토큰 대신 부른 사람의 권한으로 가져와야 한다」, 「StepForge에서 내가 볼 수 없는 과제는 포지의 가져오기 목록에도 나오지 않는다」.

## 무엇이 달라지나

지금은 부품 앱의 `.env`에 적은 토큰 하나로 부른다. 켜면 앱을 쓰는 모두가 그 토큰 주인의 것을 보므로 운영에서 꺼 두었다. 이제 앱은 토큰을 갖지 않는다. 자기가 받은 요청의 자격을 그대로 들고 **포털**을 부르면, 포털이 그 사람의 자격으로 이어 준다.

```
브라우저 → 앱 서버 → 포털 /systems/<앱>/link/<사이트>/<경로> → 게이트웨이 /api/<사이트>/<경로> → StepForge · DynaForge
```

운영 노드의 앱은 이미 포털(`127.0.0.1:8723`)로 가는 통로가 있다. 새 통로는 필요 없다.

## 앱이 할 일

1. `.env`에 주소를 적고 토큰은 비운다. `<사이트>`는 `step-forge`와 `dyna-forge` 둘뿐이고, `<앱>`은 앱이 권한을 물을 때 쓰는 이름이다.

   ```
   INTERCONNECTFORGE_STEPFORGE_URL=http://127.0.0.1:8723/systems/interconnectforge/link/step-forge
   INTERCONNECTFORGE_DYNAFORGE_URL=http://127.0.0.1:8723/systems/interconnectforge/link/dyna-forge
   ```

2. 그 주소로 부를 때 받은 요청의 자격을 싣는다. **읽기에도 CSRF 값을 싣는다.**

   | 받은 요청 | 싣는 것 |
   |---|---|
   | 화면(쿠키) | 쿠키 `hwax_session`과 `hwax_csrf`, 머리 `X-CSRF-Token: <hwax_csrf의 값>` |
   | 스크립트(포털 토큰) | 받은 `Authorization: Bearer …` 그대로 |
   | AI(MCP) | 없다. 앱이 받는 것은 이름뿐이다. 화면에서 하거나 게이트웨이의 도구를 쓰라고 말한다 |

3. **포털 주소로 가는 요청에만 싣는다.** 쿠키와 토큰을 파일, DB, 로그, 뒤에서 도는 일에 남기지 않는다. 오래 걸리는 일은 요청 안에서 파일을 먼저 받아 두고 그 파일로 한다.
4. 경로와 본문은 지금과 같다. StepForge의 `/api/projects`는 `…/link/step-forge/api/projects`가 된다. 이름에 든 `?`, `#`, `%`는 지금처럼 `quote(…, safe="")`로 적는다.

## 되는 것

| 사이트 | 읽기(GET, HEAD) | POST |
|---|---|---|
| `step-forge` | 모두 | 넷뿐이다. `/api/part-history`, `/api/projects/{id}/part-location`(`store_zones`는 안 된다), `/api/projects/{id}/export-part-step`, `/api/projects/{id}/details` |
| `dyna-forge` | 그 사람이 볼 수 있는 세션 | 그 사람이 할 수 있는 것 모두 |

- PUT, PATCH, DELETE는 어디에도 없다. 더 필요하면 포털 창에 경로를 알린다.
- 앞의 셋은 본문이 JSON 객체이고 256 KB까지다. 상세 등록과 DynaForge의 파일은 받는 쪽의 한도를 따른다(StepForge 100 MB).
- 상세 등록에는 게이트웨이가 부른 사람의 서명을 싣는다. StepForge가 그 경로를 열 때까지는 404가 온다.
- 읽기 전용 포털 토큰으로는 GET, HEAD와 앞의 둘(`part-history`, `part-location`)만 된다.

## 돌아오는 답

받는 쪽의 상태 번호와 본문이 그대로 온다. 포털이 스스로 거절할 때는 `{"detail": {"code": "…", "message": "…"}}`이다.

| 번호 | `code` | 뜻 |
|---|---|---|
| 401 | (없음), `token_invalid` | 로그인이나 포털 토큰이 끝났다. 다시 로그인하라고 말한다 |
| 403 | (글뿐) CSRF | 쿠키 `hwax_csrf`나 머리를 싣지 않았다 |
| 403 | `permission_denied` | 이 앱을 쓸 권한이 없다 |
| 403 | 게이트웨이의 `forbidden: <사이트>` | StepForge나 DynaForge를 쓸 권한이 없다. **목록을 비우고** 포털의 「내 권한」에서 요청하라고 말한다 |
| 404 | `unknown_site` | 두 사이트가 아니다 |
| 502 | `site_refused` | 받는 쪽이 이 사람의 자격을 받지 않았다. 앱의 로그인 문제가 아니다 |
| 502 | `site_unreachable` | 게이트웨이나 받는 쪽에 닿지 못했다 |
| 503 | 게이트웨이의 `assertion unavailable` | 상세 등록에 실을 서명을 받지 못했다. 관리자에게 알리라고 말한다 |
| 504 | `site_timeout` | 110초 안에 답하지 않았다 |

## 왜 이 모양인가

- **앱에 토큰을 주지 않는다.** 앞의 설계는 10분짜리 토큰을 앱에 건네는 것이었다. 앱이 게이트웨이에 닿는 통로가 따로 있어야 하고, 앱의 로그나 자료에 토큰이 남을 수 있다. 중계면 둘 다 없어진다.
- **앱마다의 허락 목록과 켜는 스위치를 두지 않는다.** 이 길로 할 수 있는 것은 그 사람이 스스로 할 수 있는 것과 같다. 앱의 `.env`에 주소를 적지 않으면 아무 일도 일어나지 않는다.
- **읽기에도 CSRF 값을 받는다.** 다른 사이트가 건 링크나 주소를 여는 것만으로는 불리지 않는다.
- StepForge로 가는 읽기에는 지금처럼 허브의 공용 자격이 실린다. 보이는 과제는 모두 같다(사용자 12-28). StepForge의 권한이 없는 사람은 게이트웨이가 막는다. 쓰기 하나(상세 등록)만 사람의 서명이 있어야 나간다.

## 아직 없는 것

| 무엇 | 지금은 |
|---|---|
| AI로 부른 요청에서 앱이 StepForge를 부르는 길 | 게이트웨이의 `forge_step_to_step_forge`와 `forge_deck_to_dynaforge`가 파일을 옮긴다. 상세를 자리에 등록하는 인자는 StepForge가 경로를 연 뒤 더한다 |
| 새 과제 만들기(`/api/projects/intake`) | PackageForge만 쓴다. 이 길로는 열지 않았다 |

## 켜기

포털과 게이트웨이가 함께 새 판이어야 한다. 전체 업데이트로 둘을 받고, 앱의 새 판을 받은 뒤 앱의 `.env`에 1번의 주소를 적는다. 상세 등록은 게이트웨이에 `STEPFORGE_SSO_SECRET`이 있어야 한다(덱 등록과 같은 값, `docs/core-link/server-setup.md`).
