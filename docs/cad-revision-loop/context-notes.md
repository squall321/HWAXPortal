# CAD 개정 이월 · 설계 반복 — 결정 기록

## RL-D1 (12-12) 있는 이월 위에 쌓는다
- 세 리포를 읽으니 StepForge 이월 a87 ~ a89(판정 · 계획 판 2 · 변위장 · 조각 · 형상 인식 · 편집 연산 일곱 · 설계안)와 DynaForge `apply_carryover_plan`(판 2)이
  이미 착지해 있었다. 사용자 지시의 「그대로인 것은 새 모델로 · 바뀐 부분은 비슷한 개념으로」 는 처리 낱말(keep · transform · morph · remesh · add)과 간소화 기술서 ·
  옛 메시 칸으로 이미 표현돼 있다. 새 파이프라인을 짓지 않고 **빈 고리**(저절로 걸기 · 덱이 어디 있나 · 기억 · 레시피 · 요약 · 반복 재료)만 청한다.

## RL-D2 (12-12) 앱 사이 파일은 허브가 옮긴다
- StepForge 코드에 DynaForge 를 부르는 길이 없고(경계 합의 — 두 앱은 파일로만), DynaForge `import_session_files` 는 세션끼리만 복사한다. 지금은 사람이나 LLM 이
  받아서 올려야 한다 — LLM 이 바이트(base64)를 나르면 토큰이 가장 크게 샌다. 그래서 옮기기는 허브(게이트웨이 도구 · 포털 자동 파이프라인)가 한다(HB-RL1).
  앱끼리 직접 부르게 하면 경계 합의를 바꿔야 하고 신원 · 권한 배선이 앱마다 생긴다.

## RL-D3 (12-12) review 는 멈추지 않고 초안 세션 + 기억
- 「자동으로」 가 지시의 핵심이라 review 가 있어도 사슬을 멈추지 않는다. 그 파트는 옛 메시 그대로 두고 표시한 초안 세션을 세운다. 사람이 판정하면 판정 기억에
  남아 다음 판부터 묻지 않는다. 앞 세션은 덮지 않는다(되돌리기가 늘 있다). 이 정책은 권장안으로 잡은 것이다 — 사용자가 「판정 표만 내고 승인 뒤 적용」 을
  원하면 HB-RL2 의 단계를 「한 번 눌러」 에 묶어 두면 된다(자동 파이프라인의 단계적 켜기 꼴과 같다).

## RL-D4 (12-12) 자리로 다시 잇기는 옵트인
- 11-07 DynaForge 사용자 결정(나눠 쓰는 절점 · 다시 지은 파트를 가리키는 세트 · 접촉은 거절하고 목록)을 바꾸지 않는다. 자동 사슬이 멎지 않으려면 자리로 다시
  잇기가 있어야 해서, 옵션으로 청하고 자동 사슬만 켠다(계약 §6).

## RL-D5 (12-12) 반복 바퀴의 주인은 pyKooCAE
- 최소 토큰의 핵심은 반복 한 바퀴마다 LLM 을 부르지 않는 것이다. pyKooCAE 는 이미 KCR(시나리오 · Slurm · 결과 모으기)과 표본 뽑기를 가졌고, 빠진 것은 결과를
  보고 다음 후보를 고르는 최적화기와 묻고 답하기 API 다. scikit-learn · scipy · pyDOE 가 이미 있어 새 꾸러미 없이 된다(에어갭 운영 박스에도 맞다).
  LLM 은 목표 · 설계 공간을 정하고 결과를 해석하며, 원하면 `study_tell(source="llm")` 로 후보를 직접 넣는다 — 둘 다 같은 원장에 든다.

## RL-D6 (12-12) 두 빠르기 — 모프 기저 · 덱 변수가 먼저, 범위 밖은 CAD 길
- 반복마다 CAD 를 다시 짓고 메시를 새로 구우면 느리고 메시 잡음이 결과에 섞인다. StepForge 가 이미 짓는 morph 변위장을 단위 기저로 내면 DynaForge 가 절점만 옮겨
  번호가 그대로인 덱을 바로 낸다. 선형 범위(`valid`)를 넘거나 면 구성이 바뀌는 변수는 설계안 → 이월 → 적용의 정확한 길로 간다.

## RL-D7 (12-12) 변형 연산은 네 갈래 · 설계 변수 쓸모 차례
- 「CAD 변형 함수 최대한」 을 목록으로 청하되, 차례는 설계 변수로 쓸모가 큰 것부터 — 치수로 고치기(인식한 피처의 칸 하나) → 피처 더하기 → 몸체 · 조립 → 자유 변형.
  할 수 없는 연산은 StepForge 가 까닭과 함께 뺀다(a89 의 검사 열하나로 받치지 못하면 넣지 않는다 — OCC 가 성공이라 답하고 틀리는 실측 넷).

## RL-D8 (12-12) 공용 꼴의 정본은 포털, 앱 꼴의 정본은 그 앱
- 세 앱이 같이 쓰는 낱말(바뀐 것 요약 · 레시피 · 판정 기억 · 변수 · 후보 · 평가 · KPI · 핫스폿 · 모프 기저 머리)은 포털 [contract.md](contract.md) 가 정본이다.
  이월 계획 판 2 처럼 한 앱이 내고 한 앱이 받는 꼴은 지금처럼 내는 앱이 정본이다.

## RL-D9 (12-12) pyKooCAE 의 MCP 는 SmartTwinMCP 경유
- 게이트웨이에서 KooChainRun 은 `smart-twin-mcp` 백엔드(코드는 KooSlurm 리포)로만 보인다. 연구 도구를 LLM 이 쓰려면 그쪽이 실어야 해서 smarttwinmcp-c8 에도 PK-RL5 를
  알렸다. 꼴은 pyKooCAE 가 정하고 SmartTwinMCP 는 그대로 싣는 꼴을 권했다(두 곳에서 꼴이 갈리지 않게).

## RL-D10 (12-12) 토큰 상한을 숫자로
- 요약 1,500자 · 목록 20줄 · 상태 300자 · 파일은 ref 만(계약 §11). 받아들이기는 개정 하나를 따라가는 동안 LLM 이 보는 것 도구 3번 · 4,000자 안이다. 숫자가 없으면
  앱마다 「요약」 의 크기가 갈려 결국 LLM 이 상세를 다시 부른다.

## RL-D11 (12-12) 보낸 세션
- StepForge — stepforge-d4(11-27 자동 파이프라인 · 그 전 요청의 받는 쪽). DynaForge — kooremapper-4a(11-25 · 11-27 요청의 받는 쪽 — fd 는 10-30 Drive 한 번).
  pyKooCAE — pykoocae-53(지난번 연락). SmartTwinMCP — smarttwinmcp-c8(11-27 KooSlurm 요청의 받는 쪽).

## RL-D12 (12-12) pyKooCAE 제안 답 넷을 받아들인다 · RL-D5 정정
- pykoocae-53 이 그쪽 사용자에게 직접 확인받아 PK-RL1 · PK-RL3 을 시작했다(계획 pyKooCAE `docs/design_study_20261212/` · `5c143d43`). 「묻는 것」 넷의 제안 답을
  포털 쪽에서 막을 까닭이 없어 그대로 받는다(시험 수치 뒤 그쪽이 확정 — 계약 v1 에 싣는다).
- **RL-D5 정정** — 요청서와 RL-D5 는 「scikit-learn · scipy · pyDOE 가 이미 있다」 고 했는데 그것은 리포의 requirements 기준이었다. 배포되는 KCR 묶음에는
  scikit-learn 이 없어 그쪽은 numpy · scipy 로 가우스 과정을 짓는다. 새 꾸러미 없이 된다는 결론은 그대로다. 교훈 — 「있다」 는 배포본(SIF · 묶음) 기준으로 본다.
- 원장을 NFS 위 JSON + jsonl + fcntl 잠금으로 두는 것은 KCR `simulation_index` 와 같은 꼴이라 계산 · 로그인 노드 모두 읽는다. 평가 주인은 KCR 제안이고 DynaForge 답을
  기다린다 — 겹치게 짓지 않는 것이 요점이라 둘이 정한 대로 계약에 적는다.

## RL-D13 (12-12) 허브 몫을 막히지 않은 것부터 — 옮기기는 한쪽만 먼저
- 사용자 「ㄱㄱ」 — 앱 회신을 기다리지 않고 지금 창구만으로 되는 허브 몫부터 지었다.
- **HB-RL1a(StepForge → DynaForge)는 지금 된다** — 받기는 StepForge MCP `download_artifact` 조각(부르는 사람 명의 · `artifact_to_ste_upload` 와 같은 길), 올리기는
  게이트웨이 REST 다리 `dyna-forge`(per_user — 그 사람의 DynaForge 자격)로 `POST /api/v1/sessions/{id}/files`. DynaForge 는 파일 이름의 하위 경로를 살려
  (`safe_relpath`) `carryover/<열쇠>/` 폴더째 둘 수 있고, apply_carryover_plan 은 동반 파일이 plan.json 과 같은 폴더여야 한다. DynaForge 는 같은 이름을
  `<이름>_1` 로 바꿔 넣어 계획의 이름이 깨지므로, 먼저 목록을 보고 같은 바이트는 건너뛰고 다른 바이트면 하나도 올리지 않는다. 업로드는 분당 한도가 있어
  한 번의 multipart 로 묶었다. 계획 files 표의 지문과 다르면 DynaForge 에 닿기 전에 멈춘다(반쪽 묶음을 세션에 남기지 않는다).
- **HB-RL1b(DynaForge → StepForge)는 미뤘다** — StepForge REST 업로드(`/projects/{id}/files`)는 게이트웨이의 사람 명의 쓰기 경로(`write_paths`) 밖이라 서비스 주입
  자격으로만 쓸 수 있고(「쓰기는 누가 했는지가 남아야 한다」 와 부딪친다), MCP `upload_step` 은 서버 안 절대경로만 받아 박스가 갈리면 못 쓴다. StepForge 가
  SF-RL1(덱 등록)의 창구를 정하면 그 창구로 짓는다 — 지금 지으면 헛일이 될 수 있다.
- 서비스 신원은 두 방향 모두 아직 받지 않는다 — DynaForge 세션의 주인이 사람이고, 자동 파이프라인의 서비스 길(KR-AP3)이 서야 HB-RL2 가 그 길을 쓴다.

## RL-D14 (12-12) DynaForge 회신을 계약 v0.2 에 싣는다 · 옮기기 도구를 같은 자리 이름에 맞춘다
- kooremapper-4a 회신(그쪽 사용자 확인)을 고쳐 쓰지 않고 그대로 받았다 — 묻는 것 다섯(파생 연산 한 번에 묶음 받기 · geometric 허용 거리 · 연결 낱말 열하나 · 일괄 덱 자리 ·
  평가 길) · 더 정한 셋(파생 세션 꼴 · shared_nodes 는 follow 까지 · 요약의 거절은 낱말로 접기) · 바로잡음 넷(mm-t-s 의 시간은 s · plan_key 정의 · 핫스폿 elem/xyz · 접촉은
  ID · 제목으로). 영역 덮기(세트는 개수가 바뀐다)가 「요소는 중심이 든 새 요소」 보다 맞다 — 다시 지은 파트는 요소 수가 바뀌어 하나 대 하나가 성립하지 않는다.
- **plan_key** — 계약 §2 가 쓴 `plan_key` 는 StepForge 코드에 정의가 없었다(제 요청서가 지어낸 칸). DynaForge 의 「plan.json sha256 앞 12」 를 받아들이되 StepForge 파일이라
  그쪽 확인을 받는다. 게이트웨이 `artifact_to_dynaforge_session` 의 기본 폴더를 `carryover/<열쇠>` 에서 `carryover/<plan_key>` 로 바꿨다(`6250755`) — 같은 계획이면 두 길이 같은
  폴더이고, StepForge 가 같은 열쇠로 계획을 다시 지으면(코드 판이 바뀜) 열쇠 폴더에서는 겹침 거절이던 것이 새 폴더로 선다.
- **도구 설명 바로잡음** — 이월 잡은 옛 CAD 과제에서 돈다(`other_project_id` 가 새 CAD · 산출물이 옛 과제 `export/carryover/<열쇠>/` — StepForge job_worker 인자표). 도구 설명이
  「새 CAD 과제」 라 틀렸다 — 그대로 두면 LLM 이 엉뚱한 과제에서 산출물을 찾는다. 함께 고쳤다.
- v1 은 StepForge 회신 뒤에 올린다 — plan_key · role 낱말 · 요약 크기(거절 접기)가 StepForge 몫이라 그쪽 확인 없이 정본으로 못 박지 않는다.

## RL-D15 (12-12) 초안 파생 세션은 준비 키 하나로 — 포털 코드는 그대로
- DynaForge 가 review 를 남긴 파생 세션을 `derived_from.state = draft` 로 `auto_changes` 줄에 싣겠다고 했고, 「자동 규칙을 돌릴지는 포털이 정함」 이라 했다. 포털 엔진은 이미
  규칙의 `ready_when` 이 적은 준비 키로 줄을 거르고, 줄에 없는 키는 준비 안 됨으로 막는다(닫힌 쪽). 그래서 새 준비 키 `final` 하나면 규칙마다 초안을 기다릴지 고를 수 있고
  포털 코드를 고칠 일이 없다. 대신 DynaForge 는 그 칸을 늘 실어야 한다(비면 그 키를 고른 규칙에서 모든 세션이 멈춘다) — 계약에 굵게 적었다.
- 「초안이면 model_registered 를 거짓」 으로 하는 길도 있었지만 버렸다 — 그러면 초안을 돌리고 싶은 규칙이 고를 수 없고, 「덱이 갖춰졌다」 는 뜻을 흐린다.
- 기본으로 실린 규칙이 DynaForge 준비 키를 쓰지 않음을 확인했다 — 키를 더해도 지금 도는 실행이 막히지 않는다.
- HB-RL2 의 단계 짓기는 아직이다 — DynaForge 파생 연산의 경로 · 이름과 StepForge 가 이월을 스스로 거는지(SF-RL2)가 일 나누기를 정한다.

## RL-D16 (12-12) 계약 v1 — 세 앱 회신을 고쳐 쓰지 않고 그대로
- StepForge 회신으로 v1 을 올렸다. 그쪽이 꼴을 정한 자리(덱 등록 자리 · 상황 서명 · 기저 다섯 점 · 수정안 씨앗 · role 낱말)는 앱 꼴의 정본이 그 앱이라는 RL-D8 대로 그대로 받았다.
- **자유 변형(FFD · RBF)은 하지 않는다**는 StepForge 판단을 받았다 — 요청서는 「최대한」 이었지만 검사로 받치지 못하는 연산은 조용한 오답을 낸다(a89 — OCC 가 성공이라 답하고 틀린
  실측 넷). 그 몫은 메시 쪽 모프(변위장 · 모프 기저 · DynaForge 메시 변형)가 맡아 CAD 수정안의 「모양 다듬기」 는 덱 쪽 변수로 간다. 사용자 지시의 「CAD 변형 함수 최대한」 은 넷
  갈래 가운데 셋(치수 · 피처 더하기 · 몸체 · 조립)으로 채운다.
- 예시의 `housing` 은 role 낱말에 없어 `frame` 으로 고쳤다 — 계약 예시가 닫힌 집합 밖 낱말을 쓰면 앱이 그대로 베낀다.
- 착수는 세 앱 모두 각자 사용자 결정 뒤다. pyKooCAE 는 PK-RL1 · PK-RL3 을 이미 시작했다.

## RL-D17 (12-12) pyKooCAE 착지 수치를 받아 계약 v1.1 — 핫스폿 틀은 칸으로 드러낸다
- pyKooCAE 가 PK-RL1 · PK-RL3 을 main 에 넣고(`0e1ed40d`) 시험 수치를 보냈다. 같은 예산 30 에서 `bo` 가 Branin 최솟값에 거의 닿고(0.398 대 최솟값 0.3979) `lhs` 는 1.168 이었다 —
  반복 바퀴를 코드가 돌리면 LLM 이 후보를 고르지 않아도 수렴한다는 RL-D5 의 전제를 수치로 봤다. 끊고 다시 띄워도 같은 평가를 두 번 내지 않는다(K3).
- 더 정한 칸(KPI null 의 reason · where · verdict unknown/null · 연구 꼴의 seed · n_init · settings · evaluator · ask 는 원장을 안 바꿈 · tell 줄 세우기)은 앱 꼴이라 그대로 받았다(RL-D8).
- **핫스폿 틀** — DynaForge 는 「리포트 군집 중심은 결과(변형) 틀」 이라 했고 pyKooCAE 는 「KooD3plotReader 군집 중심은 처음 형상」 이라 한다. 둘 다 내는 값은 처음 자리이고 CAD 면
  대응에도 처음 자리가 맞아, 틀을 말로 미루지 않고 `frame` 칸(기본 initial)으로 드러낸다 — 받는 쪽(StepForge SF-RL10)이 틀을 짐작하지 않게. DynaForge 답이 오면 「답 대기」 를 뗀다.

## RL-D18 (12-12) HB-RL2 는 해석 규칙과 따로 — 감시 둘(덱 등록 · 계획 넘기기)
- 사용자 「ㄱㄱ」 — StepForge · DynaForge 에 진행 신호를 전하고, 허브 사슬의 설계를 굳혔다([hb-rl2-design.md](hb-rl2-design.md)). 짓기는 앱 창구 이름 · 경로가 정해진 뒤다.
- `auto_*` 해석 규칙의 한 단계로 넣지 않는다 — 이 사슬은 모델을 짓는 일이고 파일을 옮기는 단계가 있는데, `auto_*` 계약은 JSON(결과 봉투)만 오간다. 같은 박자 · 커서 · 서비스
  신원 · 그림자 → 한 번 눌러 → 자동을 쓰되 감시 둘로 따로 둔다.
- **W1 은 새 판이 오기 전에 미리** — StepForge SF-RL2 는 등록된 덱만 보고 이월을 건다. 그래서 DynaForge 세션이 StepForge 개정에 묶이는 순간 덱을 등록해 둬야 새 판이 왔을 때
  사람 손이 0 이다.
- 설계에서 앱에 더 청할 창구 넷이 드러났다(4절 — StepForge 이월 상태를 auto_changes 로 · DynaForge refs 의 묶인 StepForge 과제 · 파생 연산 멱등). 지금 커서 하나로 받으면 과제마다
  박자마다 묻지 않아도 된다.

## RL-D19 (12-12) 덱 → StepForge 옮기기 — 닫힘은 바이트에서 · 변형 인클루드는 거절 · 창구는 OpenAPI 로 먼저
- 사용자 「ㄱㄱ」 — StepForge 가 덱 등록 REST 의 꼴을 내놓아(경로 · multipart 칸 · 사람 단언 · 같은 sha256 이면 reused) RL-D13 에서 미룬 HB-RL1b 를 그 꼴로 지었다
  (게이트웨이 `a090ba6`). 받는 쪽 꼴은 아직 안이라 경로 · 칸 이름을 상수 한 자리(`SF_DECK_*`)에 모았다 — 착지 때 그쪽 답신에 맞춘다.
- **닫힘을 `meta.includes` 로 세지 않는다** — DynaForge `kfile_inspect._scan_keywords` 는 앞 8,000,000 바이트만 읽고 `truncated_scan` 을 남긴다. 메시를 주 덱에 둔 큰 덱은
  흔하고, 그 뒤쪽의 `*INCLUDE`(재료 · 접촉 묶음 같은)를 놓치면 StepForge 에 반쪽 모델이 등록돼 이월 계획이 조용히 틀린다. DynaForge 도 stcx 제출 길에서 같은 까닭으로 meta 를
  쓰지 않는다(`runner_loop._deck_has_include`). 그래서 받은 바이트를 끝까지 훑는다 — 규칙은 그쪽과 같게(줄머리 `*INCLUDE` · 그 뒤 첫 주석 · 빈 줄이 아닌 줄). 덱 대부분인 수치
  줄에는 `*` 가 없어 mmap 에서 `*` 만 찾아 2 GB 도 C 속도로 지나간다.
- **변형 인클루드는 거절** — `*INCLUDE_TRANSFORM` · `*INCLUDE_PATH` … 는 DynaForge 규칙도 StepForge 계약도 따라가지 않는다. 넘기면 그 파일이 빠진 덱이 되고, 빼고 넘기면
  좌표 변환 · 검색 경로가 사라져 같은 꼴의 조용한 오답이다. 시끄럽게 멈추고 「*INCLUDE 로 바꾸거나 한 덱으로 펼쳐 올린다」 고 말한다. StepForge 가 변형을 받게 되면 푼다.
- **창구는 받기 전에 OpenAPI 로** — 게이트웨이의 OpenAPI 캐시(5분)로 StepForge 에 `POST …/decks` 가 있는지 먼저 본다. 넣을 때의 404 는 「과제가 없다」 와 섞여 창구 판정에 못
  쓰고, 창구 없이 2 GB 를 받은 뒤 실패하면 헛일이다. 문서를 못 받으면 모름이라 그대로 간다(막는 쪽으로 틀리지 않게). 경로 변수 이름은 보지 않는다.
- 도구는 두 REST 다리(`rest.dyna-forge` per_user · `rest.step-forge` inject + delegate)가 다 있을 때만 보인다. 서비스 신원은 받지 않는다 — 자동 사슬(HB-RL2 W1)은 서비스 단언
  길로 따로 짓는다. 이 규칙들은 계약 v1.2 §5 에 실었다(파생 연산이 앞 세션 덱의 닫힘을 셀 때도 같다 — DynaForge 에 알림).


## RL-D20 (12-12) 덱 닫힘은 두 앱의 정본 규칙 그대로 — v1.2(RL-D19)의 「kfile_inspect 규칙」 을 바로잡음
- 사용자 「더 해」 — StepForge 가 SF-RL P1 계획을 올렸다(D-720 · 갈래 `feat-sfrl-p1`). 덱 등록 REST 는 허브 도구의 꼴 그대로(`POST /api/projects/{id}/decks` · multipart
  다섯 칸 · OpenAPI 에 남김)이고 사람 · 서비스 단언 둘 다 받는다(D2) — 허브 쪽 꼴은 바꿀 것이 없다. 바로잡을 셋(plan_key 는 빌드에 딸림 · 덱 열쇠는 닫힘 지문 ·
  `ready.parsed` 가 pipeline 잡을 안 셈)과 덱 자리(`decks/<deck_id>/` — raw/ 밖)는 계약 v1.3 에 실었다.
- 그 계획이 받은 덱을 `include_closure(root=임시)` 로 다시 걸어 **받은 파일 집합 = 제 닫힘** 일 때만 받는다고 해서 두 앱의 닫힘 코드를 읽었다. 정본은 DynaForge C++
  `include_closure::read`(StepForge 가 「받는 쪽과 같은 규칙」 으로 맞춰 둠)이고, RL-D19 가 따른 DynaForge Python `kfile_inspect._scan_keywords` 는 콘솔의 메타 훑기(앞 8MB ·
  첫 이름만)였다. 첫 판의 허브는 넷이 달랐다 — 이름 카드 여러 장 중 첫 장만 · ` +` 이음 모름 · `*END` 뒤까지 따라감 · 세션 뿌리로 내려가 찾음, 그리고 다시 끌어온 파일을
  조용히 한 번만. 앞의 넷은 멀쩡한 덱을 StepForge 가 거절하게 했고(빠진 파일 · 남는 파일), 마지막은 두 앱이 불완전으로 보는 덱을 넘겨 거절당하게 했다. 이제 허브는 C++ 의
  걸음(walk · card · namesFrom · resolvePath)을 세션 파일 목록 위에서 그대로 한다(게이트웨이 `1a369f7` — 시험 30 · 변이 37 · 전체 1,480).
- **두 앱이 갈리는 자리 하나** — DynaForge 는 11-08 · 11-23(`723f6f38`)부터 1열 규칙(들여 쓴 `*` 줄은 자료)인데 StepForge main 의 닫힘은 들여 쓴 줄도 키워드로 읽는다
  (`_KEYWORD_LINE` · `_include_names`). 들여 쓴 `*INCLUDE` · `*END` 나 이름 자리의 `*` 줄이 있는 덱은 어느 쪽으로 옮겨도 한쪽이 거절하거나 계획 대조가 갈린다 — 허브는
  그런 덱을 거절하고(까닭 `odd`) StepForge 에 1열 규칙으로 맞춰 달라고 알렸다. 맞추면 이 거절을 걷는다. LS-DYNA 매뉴얼(「키워드 앞 `*` 는 1열」)은 DynaForge 쪽이다.
- `*INCLUDE_PATH` 는 거절하지 않고 따라간다(v1.2 는 변형으로 거절했다) — 두 앱이 찾는 폴더로 쓰고 불완전으로 보지 않으므로. 폴더 밖 · 절대 경로의 찾는 폴더만 거절한다
  (받는 쪽이 같은 자리를 볼 수 없다).
- HB-RL2 에 닿는 것 — plan_key 가 빌드에 딸려 StepForge 재배포 뒤 같은 개정에서 이월이 다시 걸리면 새 plan_key 가 서고 W2 는 그것을 새 계획으로 넘긴다(파생 세션이 둘 —
  계보의 머리가 원천이라 받아들인다). `ready.parsed` 결함은 SF-RL2 가 고칠 때까지 자동 파이프라인의 StepForge `parsed` 준비 키에도 걸린다(StepForge 가 고치면 알린다).

## RL-D21 (12-12) StepForge 답 — 1열 규칙은 그쪽이 맞추고 W2 는 auto_changes 의 carryover 칸 · W1 감지는 이미 있는 꼴로 된다
- StepForge(stepforge-d4) 12-12 답 넷 — ① 덱 등록 REST 는 지금 꼴 그대로 짓고 착지 때 실제 답(deck_id · reused · sha256)과 경로를 알린다. ② 1열 규칙을 SF-RL1 에서
  맞춘다 — 그쪽 덱 리더 본체(read_k · head)는 이미 1열 규칙이었고 닫힘 셈(`_KEYWORD_LINE` · `_include_names`)만 갈려 있었다(그쪽 안에서도 리더와 닫힘이 갈렸다). DynaForge
  `isKeywordLine` · `isDataLine` · `namesFrom` 을 그대로 옮긴다 — 착지하면 허브의 `odd` 거절을 걷는다. ③ W2 는 `auto_changes` 줄로 — 이월 계획 상태가 바뀌면 그 과제가 다시
  나오고 `carryover: [{deck_id, plan_key, state, review}]` 를 `inputs` 밖에 싣는다(입력 지문은 안 바뀐다 · `carryover_state` 는 LLM 용으로 그대로). ④ 자동 걸기는 사건(파싱 끝 ·
  set_revision · 덱 등록)에서만 — 재배포만으로는 다시 걸리지 않는다. `ready.parsed` 고침은 SF-RL2 착지 알림에 싣는다.
- 허브 쪽에서 찾은 것 — DynaForge `auto_changes` 줄에는 `links.step_forge`(= `linked_cad.project_id` — `modules/auto/services.py` `links()` · 11-29 AP-28 에서 받아 두고 포털이
  버리던 칸)와 준비 키 `deck_ready`(세션 입력 덱이 하나)가 이미 있다. HB-RL2 설계 4절의 「DynaForge refs 에 묶인 StepForge 과제」 는 청할 것이 아니었다 — W1 의 감지는 지금 꼴로
  된다. W1 에 남은 것은 **서비스 신원으로 그 세션의 덱 · 인클루드를 내려받는 허락** 하나다(사람 명의 HB-RL1b 와 같은 셈을 자동 사슬이 하려면 — 12-12 DynaForge 에 더 청함).
  세션 주인 명의로 바꿔 부르는 길은 쓰지 않는다 — 자동 사슬은 주인의 행동이 아니고 `auto_changes` 는 사람 이메일을 싣지 않는다(계약 §1).

## RL-D22 (12-12) HB-RL2 W1 그림자를 미리 짓는다 — 따로 둔 커서 · 주 덱은 짐작하지 않는다 · 짓지 않은 모드는 그림자로
- 사용자 결정(12-12 · 권장안) — 「그림자만 미리 짓기」. W1 감지가 지금 있는 꼴(DynaForge `links.step_forge` · `deck_ready` — RL-D21)로 되므로, 「이 세션의 덱을 그 개정에
  등록했을 것」 만 원장에 적는 그림자를 앱 착지 전에 지었다(포털 자동 파이프라인 · 기본 꺼짐). cae00 에서 켜면 묶인 세션이 얼마나 잡히고 얼마나 막히는지를 앱 착지 전에 본다.
- **커서를 따로 둔다**(`follow:<백엔드>`) — 해석 규칙이 이미 DynaForge 원천을 끝까지 읽은 박스에서 따라가기를 켜면, 같은 커서로는 이미 묶인 세션을 하나도 못 본다.
  그림자의 쓸모(재고)가 그것이라 따로 읽는 값(둘 다 켜졌을 때 원천을 두 번 읽음)을 치른다(AP-34).
- **주 덱을 짐작하지 않는다** — DynaForge 의 `deck_ready` 는 세션 입력 가운데 덱 꼴 파일이 하나일 때만 참이다. 인클루드가 `.k` 면 덱 꼴이 여럿이라 거짓이고, 그때 허브가
  이름 · 크기로 주 덱을 고르면 틀린 덱을 등록할 수 있다(인클루드를 주 덱으로). `blocked: main_deck_ambiguous` 로 적고 cae00 그림자 수를 본 뒤 DynaForge 에 주 덱 표지를
  청할지 정한다.
- **짓지 않은 모드는 그림자로 돈다** — click · auto 를 적어도 쓰기 0 이다. 적은 값을 조용히 바꾸지 않고 상태 창구 · 화면이 `mode → effective` 와 까닭(note)을 보인다.
  모르는 값은 꺼짐(닫힌 쪽).
- 시험 — 새 13(`test_autopipe_revision_follow.py`) + 창구 1 + 화면 1(헤드리스 브라우저) · 변이 21 모두 잡힘(첫 판에서 살아남은 하나 — 묶이지 않은 세션 건너뛰기를 빼도
  원장의 NOT NULL 제약이 터지고 그 예외를 삼켜 같아 보였다 → 「줄 실패 로그 0」 단언으로 막음).

## RL-D23 (12-14) StepForge D-720 · D-721 착지 — 허브를 착지 꼴에 맞추고 계약 v1.4 · ~~서비스 신원은 처음 등록을 못 한다~~(틀림 — RL-D24)
- StepForge(stepforge-d4)가 착지 전에 cae00 보류를 물었고 포털은 보류 없음과 함께 맞춰 볼 꼴(자동 파이프라인 검증기가 버리는 칸 · 지문 칸 빈 글 · `ready` 안의 글 상태 ·
  허브 순서 · 덱 REST 답 꼴 · 목적 묶음 도구 일곱)을 보냈다. 착지 — main `42a72dc1`(코드 `2082571e`) · Drive `dist-20261214-011127Z` · 포털이 Drive 의 `SHA256SUMS` ·
  `.sif.hash`(판 폴더 · `latest/`)를 읽어 대조했다(같음).
- **닫힘을 세 구현에서 맞대 봤다** — StepForge 새 `core/kfile.include_closure`(`_is_keyword` · `_kw_token` · `_include_names` · `_no_bom`)와 DynaForge `IncludeClosure.cpp` ·
  `DeckScan.h`(origin/main)를 줄 단위로 읽었다. 게이트웨이에 어긋남이 둘 남아 있었다 — ① 들여 쓴 `*` 줄 거절(`odd` — 12-12 StepForge 가 키워드로 읽던 때의 막이) ②
  키워드 낱말을 `bytes.split()` 으로 끊어 `\x0b` · `\x0c` 에서도 끊었다(두 앱은 빈칸 · 탭 · CR · LF 만 — `*INCLUDE\x0b…` 를 허브만 맨 `*INCLUDE` 로 따라갔다).
  둘 다 고쳤다(게이트웨이 `7ad3f76` — 시험 HB_RL1b 32 · 변이 열 · 전체 1482). StepForge 가 보낸 「규칙 같음」 문장만 믿지 않은 까닭은 RL-D20 이다(요약 문장 · 다른
  훑기를 믿다가 첫 판이 틀렸다).
- **등록 답의 `carryover_jobs`** — D-720 은 덱 등록도 이월 걸기 자리라 등록 답에 그 잡이 실린다. 허브 도구는 그것을 버리고 「손으로 run_job」 을 안내하고 있었다 → 짧게
  싣고(state · job_id · plan_key · trigger · why 200자) 다음 안내를 새 개정의 `carryover_state` 로.
- ~~**서비스 신원은 처음 등록을 못 한다**~~(틀렸다 — 같은 날 RL-D24 가 바로잡음. 아래는 그때 적은 그대로다) — StepForge 의 단언 규칙(서비스 클레임 s · `system:auto-pipeline` 은 등록과 같은 바이트의 되살림만). 그래서 HB-RL2 W1 의 실제
  등록은 사람이 한 번 누르는 길(click)이고, W1 「자동」 은 StepForge 가 규칙을 넓히기 전에는 서지 않는다. 지금 그림자(RL-D22)는 그대로 쓸모가 있다(누를 후보 · 막힘 까닭).
  넓힐지는 사람 결정 거리다 — 자동 사슬이 사람 대신 개정에 덱을 다는 것이 맞는지(지금은 묻지 않는다 — W1 실제 등록은 DynaForge 서비스 내려받기 허락도 기다린다).
- **잼 기준을 계약에 적었다**(§11 — StepForge 물음) — 앱이 내는 MCP `text` 블록 그대로(들여쓰기 2 JSON). 게이트웨이가 압축하는 것은 제 도구(`search_tools`)의 답뿐이고 앱
  도구의 글은 기본으로 그대로 넘기므로, 이 값이 모델이 받는 글의 위끝이다(압축 JSON 은 33 ~ 50% 짧게 나와 상한 넘는 글이 통과해 보인다).
- 그 밖에 맞춘 것 — HE팀 StepForge 운영자에 새 쓰기 넷(writes 셋 · confirm `retire_deck` — 두 목록 밖이면 update-all §6 이 「목록 밖 쓰기」 로 알린다) · dev 게이트웨이
  재기동(함께 켜진 남의 커밋 없음 · 도는 심의 0) 뒤 스모크 StepForge · DynaForge 성공 · dev AIDataHub 운영자 동기화(고침 둘 — 이것과 SmartTwin 도구 수 24 → 27).
  계약 §5 의 `refs.step_forge_supersedes` 는 없는 칸이라 걷었다(D-711 — 앞 판은 `get_project_meta.revision.supersedes`).
- 허브 몫의 인클루드 위끝 256 은 그대로 둔다 — 게이트웨이가 받은 파일마다 임시 파일을 열어 둔 채 넣는 요청 하나로 보내 열린 파일 수가 위끝이다(StepForge 는 10,000).
  실물 덱이 256 을 넘으면 받은 파일을 폴더에 두고 넣을 때 여는 꼴로 바꾼다.

## RL-D24 (12-14) RL-D23 의 「서비스 신원은 처음 등록을 못 한다」 는 틀렸다 — 알림 글을 잘못 읽었다 · 코드로 확인
- StepForge 착지 알림의 「서비스는 등록과 같은 바이트의 되살림만」 을 「(처음) 등록은 못 하고 되살림만」 으로 읽었다. 뜻은 「등록, 그리고 같은 바이트의 되살림」 이었다
  (StepForge 바로잡음 12-14 · 그쪽 사용자 결정 D2 「서비스 단언 받는다」 그대로). 코드로 확인했다 — `app/admins.py` `service_refusal("deck_register")` 는 조건 없이 None
  (토큰 `deck_register:register_or_restore`) · 덱 등록 라우트(`app/rest.py`)가 그 판정을 부른다. 서비스 단언으로 못 하는 것은 거두기(`retire_deck` — 보통 쓰기)와 목록 GET(403)뿐.
  StepForge 는 착지 전 허브 사슬 받아들이기 시험에서 서비스 단언으로 새 덱 201 · 자동 이월 잡 하나 · 같은 바이트 다시 200 `reused` · `same_input` 까지 봤다.
- 바로잡은 곳 — 계약 §1 · §5 · 판 이력(v1.4 그대로 — 같은 날) · hb-rl2-design §4 · 게이트웨이 머리말과 서비스 PAT 거절 글(`dynaforge_deck_to_step_forge` — 이 도구가 서비스 PAT 를
  받지 않는 까닭은 DynaForge 세션 파일을 서비스 신원으로 내려받는 허락이 아직 없어서다 · 동작 변화 없음) · cae00 받은 편지함 12-14 · 업데이트 이력 · 문서 색인.
- 그래서 HB-RL2 W1 은 사람 손 없이 서비스 단언으로 실제 등록하는 길로 지을 수 있다(그림자 → 한 번 눌러 → 자동 꼴 그대로). W1 에 남은 것은 DynaForge 세션 파일을 서비스 신원으로
  내려받는 허락 하나다(12-12 DynaForge 에 청함). RL-D23 에서 「사람 결정 거리」 라 적은 물음은 없어졌다.
- 교훈 — RL-D20 과 같은 꼴이다(요약 문장을 믿고 코드를 안 봤다). 앱 규칙을 문서 · 설계에 옮겨 적을 때는 그 앱 코드의 판정 자리를 한 번 읽는다.

## RL-D25 (12-14) DynaForge 큰 판 — `meta.includes` 가 C++ 닫힘의 정본이 됐다 · 허브는 받은 바이트를 그대로 걷는다
- DynaForge(kooremapper-4a) 큰 판(`dist-20261214-115835Z` · 코드 `16cf053` · 그쪽 cae00 문서 §1-25) — 업로드 때 도는 modelmeta 의 `model.include_closure`(C++ — 두 앱의
  정본 규칙)가 `meta.includes` 의 정본이 됐다. 출처는 `meta.includes_source`(`modelmeta`, 또는 옛 바이너리 · modelmeta 실패 때 앞 8 MB 훑기 `scan`), 자세한 것은
  `meta.modelmeta.include_closure`(names[] · not_followed[] · complete · depth_cut). 파생 소비자(include_status 따위)는 예전과 같은 이름 목록 꼴로 본다.
- 허브(`dynaforge_deck_to_step_forge`)는 바꾸지 않는다 — `scan` 이 남는 세션 · 박스가 있고(옛 바이너리 · 실패), 받은 바이트로 세면 meta 와 상관없이 받는 쪽(StepForge) 닫힘과
  같은 셈이 선다(RL-D20 · RL-D23 — 세 구현 일치). 나중에 쓸 수 있는 것 — `includes_source == "modelmeta"` 이고 `complete` 가 거짓이면 내려받기 전에 거절해 대역을 아낀다
  (지금은 짓지 않는다 — 실물에서 불완전 덱이 잦은지 본 뒤).
- 같은 판 — 서버 글이 합쇼체로(포털 안내서 다섯 고침) · REST 맨 위 칸 null 은 422 · MCP 135(HE팀 DynaForge 운영자에 새 쓰기 둘) · 보안 머리(포털 정문 Referrer-Policy 는
  12-13 고침으로 허브 길에 한 줄 — 허브 Caddy 는 응답 머리를 건드리지 않는다). cae00 은 받은 편지함 `2026-12-14-dynaforge.md`.

## RL-D26 (12-15) StepForge P2 · P3 착수 — 차례 바꿈 · 계약 v1.6 꼴 여덟 · 열린 물음 둘
- StepForge(stepforge-d4) D-723 — 그쪽 사용자 결정 U1 ~ U5(12-15): 자유 곡면 CAD 편집(FFD · RBF)은 안 한다(형상 바꾸기는 치수 연산 · 메시 모핑 두 길 — 계약 §7 ④ 그대로) ·
  차례를 협력 앱이 기다리는 것부터로 바꿈(물결 A 치수 · 기저 첫 판 · 결과 → 수정안 → B 설계 공간 · 일괄 → C 기저 전부 → D SF-RL6 → E 피처 더하기 · 몸체 · 큰 연산) ·
  파트 구성을 바꾸는 큰 연산은 마지막(새 STEP 쓰기 장치와) · 서비스 신원 설계안 · 일괄 50. 계획 `docs/PLAN-2026-12-15-sfrl-p2p3.md`(갈래 `feat-sfrl-p2` — main 아님).
- 계약 v1.6 에 실은 것 — §7 `part` · `address`(이름표 `target` 은 개정을 건너 바뀐다) · `dimension` 한 종류(잰 값과 다른 baseline 거절 · 빈 값은 채우고 말함 · 인스턴스 전부 ·
  리브 대칭) · 자리 변수는 deck_param · 후보 id = 설계안 id(pyKooCAE `candidate_id` 셈을 코드에서 읽어 그대로 적음 — `normalize_values` 의 정수 반올림 · `%.6g` · −0.0) ·
  일괄 50 · 서비스 신원 · §8 기준 덱 칸 · 여러 PID · 셸 두께는 deck_param · Δ 기본 · §9 `deck` 은 허브가 채움 · 출력 `part` + `address` · 수정안 범위 · 질량 1차 근사.
- **알림 글만 믿지 않고 계획서 원문(갈래의 그 커밋)과 pyKooCAE 코드를 읽었다**(RL-D20 · RL-D24 교훈). 다른 곳이 둘 나왔다 — ① §8 여러 PID: 알림은 「한 변수에 한 파일(절점
  합집합)」, 계획서는 「PID 마다 파일」 — 알림(계약에 넣어 달라고 한 꼴)대로 적고 물었다. ② §8 `valid`: 계획서의 「기저 잡 안 다섯 점(−2Δ … 2Δ)」 이 v1 합의(범위 전체의
  다섯 점)를 바꾸는 것인지 — 바뀌면 DynaForge 가 거절하는 범위가 기준값 둘레로 좁아진다. 계약에는 열린 물음으로 적고 물었다(짐작해 적지 않는다). §9 `deck` 꼴은 계획서의
  `{step_forge_project, deck_id}` 에 알림의 「닫힘 지문도」 를 얹었다.
- 허브에 새로 생긴 일 — §9 핫스폿 `deck` 채우기(HB-RL4 — 물결 A 착지 뒤). DynaForge 세션 덱은 등록 답의 deck_id 를 쓰거나, 닫힘 지문을 DynaForge 파일 sha256 과
  `meta.includes`(출처 `modelmeta` — RL-D25)로 내려받기 없이 셀 수 있다. 「설계 반복」 묶음(HB-RL3)의 도구 이름은 StepForge 가 물결 A 착지 때 준다.
- 알릴 곳 — DynaForge(§8 기준 덱 칸 · 여러 PID · 셸 두께 · Δ · 자리 변수는 deck_param · 열린 물음 ②), pyKooCAE(§7 새 키는 그대로 넘김 · 후보 id 셈이 같다는 것).

## RL-D27 (12-15) RL-D26 의 열린 물음 둘을 닫음 · 섞인 연구의 후보 → 설계안 표는 허브 몫
- StepForge 답 — ① 여러 PID 는 한 변수에 한 파일(절점 합집합 · 나눠 쓰는 절점은 한 번 · 다르게 움직이면 거절)이 맞고 계획서의 「PID 마다 파일」 은 틀린 줄 ② `valid` 는 v1 합의
  그대로(범위 전체의 다섯 점 · 다 지난 가장 넓은 이어진 구간 · 기준값을 품음) — 「−2Δ … 2Δ」 는 잘못 적은 것이고 「기저 잡 안에서만」 은 판정을 이월의 `max_disp ≤ h` 가 아니라
  기저 잡이 면 구성 · 뒤집힘 · 비선형도로 한다는 뜻. 계획서를 고쳤다(`feat-sfrl-p2` `5a74c3b5` — 포털이 그 줄을 읽어 확인). §9 `deck` 의 닫힘 지문(64)도 받는다.
- 후보 id 세부(pyKooCAE 가 StepForge 에 확인해 준 것 — 포털이 `Runner/StudyLedger.py` 로 다시 맞대 봄): 실수 글은 파이썬 float repr(`5.0` · `1e-07`) · 경계 밖 오차
  1e-9 × max(1, |hi − lo|) 안이면 경계로 자름 · 고르기는 그 원소 타입. 계약 §7 에 그대로 적었다.
- **섞인 연구**(cad_op + deck_param)에서는 설계안 id(cad_op 만) ≠ 후보 id(모든 변수) — 덱 변수만 다른 후보들이 한 설계안을 나눠 쓴다. 후보 → 설계안(+ 덱 ref) 표는 허브가 쥔다
  (HB-RL4 — 연구 원장은 pyKooCAE, 설계안은 StepForge 라 둘을 잇는 자리가 허브다). DynaForge 에는 열린 물음이 닫혔다고 다시 알렸다.
- (같은 날 덧붙임) pyKooCAE(pykoocae-53) 확인 — `part` · `address` 를 실제로 넣어 원장 · `status --view full` 에 그대로 남고 ask → tell 왕복 rc 0. 후보는 정의 칸을 다시 싣지
  않으니 허브의 후보 → 설계안 표는 원장에서 정의를 읽는다. 후보 id 셈을 공용으로 받았고 고정값 시험(`tests/test_study_candidate_id_contract.py` · main `808e8862`)을 넣었다 —
  포털이 사본에서 돌려 세 벡터 통과를 봤다. StepForge 구현 대조에도 같은 벡터를 쓴다(계약 §7).

## RL-D28 (12-16) DynaForge 답 — 연산 이름 확정 · 간격 목표 · 맞대기는 deck_variants 첫 판에 · 계약 v1.7
- DynaForge(kooremapper-4a) — ① 덱 변수 일괄(`deck_variants` · DF-RL5)은 아직 짓지 않았고 지금 자리 바꾸기는 강체 옮김(`applyfold`)뿐이라 간격 목표 · 맞대기는 받지 않는다 ②
  그쪽 사용자 결정(12-14) — `deck_variants` 첫 판에 파트 옮김과 함께 간격 목표 · 맞대기를 넣는다(두 파트 사이 거리를 재어 옮길 거리를 구함) · 칸 꼴은 지을 때 §7 표에 맞춰 회신
  ③ §8 v1.6 은 적어 두었고 StepForge 기저 첫 표본을 받았으며 SF-RL6 중간 정책 · 레시피 낱말은 StepForge 에 직접 답했다(review 로 내린 줄은 그 줄만 skipped · 변위장 없는 morph 는
  계획 전체 거절 · 덱 반쪽도 같은 뜻은 같은 낱말) ④ 이름 확정(그쪽 사용자 확인) — `derive_session_from_carryover`(`POST /sessions/{id}/derive`) · `session_lineage`
  (`GET /sessions/{id}/lineage` · 칸 `sessions.derived_from`) · `deck_variants` · `promote_variant` · `report_hotspots` 의 `view="contract"`.
- 포털이 DynaForge main(`f966868e`)을 훑어 본 것 — 앞 넷은 아직 코드에 없고(이름만 확정 · 짓기 전), `report_hotspots` 는 이미 있는 도구라 `view` 칸만 새로 붙는다. 계약에는 그
  구분을 살려 적었다(「짓기 전」).
- 허브에 닿는 것 — W2(HB-RL2)는 `derive_session_from_carryover` 로 부르게 된다(요청 꼴 · 서비스 허락 · 멱등은 착지 때). 간격 목표 · 맞대기 변수는 그 전에는 내지 않는다(§7).

## RL-D29 (12-22) 세 앱의 착지를 코드로 읽어 계약 v1.8 로 — 허브 쪽 함께 고침
- 착지 — StepForge D-723 물결 A ~ E · D-724(main `a91db715` · 도구 217 → 224) · DynaForge DF-RL(12-20 판 · 코드 `dd25f978` · 도구 135 → 140) · pyKooCAE PK-RL2 와 걸음 꼴
  (main `8553eef0`). 알림 글을 그대로 옮기지 않고 세 리포의 그 커밋을 읽어 적었다. 그래서 알림이나 앞 계약과 다른 것이 넷 나왔다.
  - `nonlinearity` 는 문턱 없이 값만 낸다. 앞 계약은 「기저 잡이 면 구성 · 뒤집힘 · 비선형도로 판정한다」 였다. 값이 큰 기저를 막는 자리가 어느 앱에도 없으므로, 기저로 고른 최선은 그 값의
    `cad_op` 설계안으로 한 번 다시 지어 확인하는 걸음을 HB-RL4 에 둔다.
  - `rebind_tol` 은 mm 가 아니라 두 기본 거리에 함께 곱하는 배수다.
  - DynaForge 의 파생은 적용이 실패해도 같은 열쇠면 그 세션을 `created: false` 로 돌려준다 — 허브는 `created` 로 성패를 가르면 안 된다.
  - `report_hotspots(view="contract")` 의 자리는 결과 틀 그대로인데 `frame` 은 `initial` 이다(RL-D30).
- **`owner` 낱말** — KMM 레시피 변수를 가를 낱말을 pyKooCAE 가 포털에 맡겼다. `pykoocae` 로 정했다. 나머지 두 낱말(`step_forge` · `dynaforge`)이 모두 값을 적용하는 앱 이름이라
  도구 이름(`kmm`)을 섞지 않는다. 비우면 `dynaforge` 라는 지금 동작은 그대로다.
- **평가의 `deck` 은 절대 경로** — pyKooCAE 칸 이름을 그대로 받되, 클러스터 경로가 허브 응답 · LLM 으로 나가지 않게 요약에는 `repro.deck.sha256` 과 후보 id 를 싣는다고 적었다.
- 게이트웨이 `ce869c2` — ① `hotspot_proposals` 를 읽기로(사용자 결정 12-18 「읽기로」 — 앱 표지는 쓰기지만 이월 표본 잡을 걸 뿐 CAD · 덱을 바꾸지 않는다. 읽기 토큰 · 루틴 단계도
  부른다 · HE팀 쓰기 목록에는 넣지 않는다) ② `artifact_to_dynaforge_session` 의 답이 파생 연산을 다음 부름으로(그 도구가 없는 옛 판이면 예전 글 그대로) · `file_ids` 는 건너뛴
  파일까지 ③ 목적 묶음 — 이월 묶음에 파생 · 계보, 새 묶음 둘 「핫스폿에서 수정안」 · 「설계안 일괄」. 전체 1,484 통과.
- HE팀 — StepForge 운영자 쓰기에 `save_design_space`, 확인에 `save_proposal_rule`(규칙 판을 바꾼다 — 앱 표지 destructive). DynaForge 운영자 쓰기에 `derive_session_from_carryover` ·
  `deck_variants` · `promote_variant`. 셋 다 새 세션 · 새 파일을 더할 뿐 앞 것을 고치지 않아 확인이 아니라 쓰기다.
- **운영 노드가 늦을 때** — 운영자 동기화(update-all §6)는 게이트웨이에 없는 도구 이름 하나로 운영자 **모두**를 멈춘다(미리보기가 끝 코드 2). StepForge 는 같은 update-all 의 허브가 먼저
  올리지만 운영 노드의 DynaForge 는 사람이 올려 늦을 수 있다. 그래서 DynaForge 의 새 쓰기는 도구마다 있을 때만 붙는 선택 칸(`needs_tool`)에 두고, 12-14 에 필수 칸에 넣은
  둘(`update_campaign` · `delete_campaign`)도 함께 옮겼다. 확인 관문은 선택 칸을 늘 읽으므로 지우기 카드는 그대로 선다.
- 시험 하나를 고침 — `test_HE팀_페르소나_앱이_모두_플랫폼에_속한다` 가 dev 에서 거짓 실패했다. 박스 권한표 파일이 있나로 cae00 인지 가렸는데, 12-15 부터 dev 에도 PackageForge 만 적은
  파일이 있다. 코어 허브를 적었나로 가른다.
- HB-RL2 를 막던 것이 풀렸다 — DynaForge 가 묶인 세션의 파일 읽기를 서비스 계정에 열었다(그쪽 사용자 결정 12-19). W1 실제 등록과 W2 파생을 지을 수 있다. 포털도 게이트웨이도
  `linked_cad` 를 스스로 채우지는 않는다(코드 확인) — 묶는 것은 사람과 DynaForge 파생이다.

## RL-D30 (12-22) 핫스폿 자리의 틀 — 허브는 요소 번호가 있는 줄만 넘긴다
- 본 것 — DynaForge `reports/services.py` `hotspots_contract` 는 군집 중심을 mm 로만 바꾸고 `frame: "initial"` 을 붙인다. 까닭 글에는 「덱 틀로 다시 재지 않았습니다 · 각도 런의 결과
  틀입니다」 라고 적지만 기계가 읽는 칸은 아니다. 전각도(sphere) 압축 리포트에는 요소 번호도 없다.
- 왜 위험한가 — StepForge 는 좌표만 온 줄을 그 PID 의 덱 상자(+ 요소 크기) 안인지만 본다. 돌아간 틀의 좌표가 우연히 상자 안이면 거절 없이 다른 면에 이어지고, 수정안까지 그럴듯하게
  나온다. 상자 밖이면 `off_pid` 로 거절되니 틀린 답은 조용한 쪽에서만 나온다.
- 정한 것 — HB-RL4 는 `elem` 이 있는 줄만 넘긴다(요소가 있으면 StepForge 가 요소로 자리를 다시 잰다). 없는 줄은 「자리 확인 안 됨」 으로 사람에게 보인다. DynaForge 에는 그 줄의 자리를
  덱 틀로 되돌리거나 `xyz_mm` 을 비우고 까닭을 적는 것 가운데 하나를 청한다. 새 `frame` 낱말도 되지만 받는 두 앱이 함께 바뀌어야 해서 권하지 않는다.
- 게이트웨이의 묶음 「핫스폿에서 수정안」 은 사람 · LLM 이 직접 잇는 길이라 같은 위험이 있다 — 묶음 글에 요소 번호가 있는 줄만 넘기라고 적었다(`70d3d00`).
- **pyKooCAE 의 v1.8 대조(12-22 답)** — 이름 · 큰 틀은 맞고 다섯을 더했다(포털이 `StudyEvaluator.py` · `StudyKcr.py` · `StudyCli.py` · `StudyOptimizer.py` 를 읽어 확인). 요약에서 뺄 경로 칸 둘(`repro.deck.report` ·
  `repro.kcr.campaign`) · `core_h_from: unknown` 의 0 은 「못 읽음」 · 빈 칸이 되는 때 · tick 오류 답의 꼴 · tick 연구에 ask 를 섞지 않기. HB-RL3 · HB-RL4 는 이 규칙대로 읽는다.
  PK-RL4(레시피 변수 `pykoocae`) · PK-RL5(MCP)는 시작 전이고, 그 전까지 그 owner 는 연구 만들 때 거절된다. 최선 후보를 다시 지어 확인하는 걸음은 HB-RL4 몫이다.
- **StepForge 의 v1.8 대조(12-22 답)** — 포털이 StepForge `origin/main` `a91db715` 의 `app/admins.py` · `core/hotspot_link.py` 를 읽어 셋을 확인하고 §7 · §9 를 고쳤다. 「`save_design_space` 는 사람
  신원만」 은 포털이 틀리게 적은 것이다 — 막히는 것은 단언이지 신원 없는 호출이 아니다. 거절 낱말 `pid_unknown` · `no_face` 가 빠져 있었다. 허브는 사람 단언으로 이 둘을 부를 계획이 없어
  StepForge 에 경로를 더 열어 달라고 하지 않는다.
- **D-725(아직 main 아님)에서 바뀔 것** — §8 의 `valid` 가 「면 구성 + 선형 예측 자리의 요소 품질」 이 되고 `points[].state` 에 `low_quality` 가 늘며 기저 열쇠가 바뀐다(같은 요청이 새 열쇠로 다시
  지어지고 범위가 좁아질 수 있다). 착지 알림을 받은 뒤에 §8 을 고친다.
- **DynaForge 의 답(12-22 · 그쪽 사용자 결정)** — main `2288dd9b` 에서 둘 다 고쳤다(포털이 코드로 확인 · 배포 전). `view="contract"` 의 `xyz_mm` 은 모든 줄에서 null + 까닭, `elem` 은 그대로, `frame` 은
  `initial` 그대로다(아니면 StepForge 가 요소 번호가 있는 줄까지 `frame_unknown` 으로 거절한다). 전각도 압축 리포트의 줄은 둘 다 null 이라 `no_location` 으로 거절되고 그것이 맞다. 덱 자리로 되돌리기는
  그쪽 다음 단계다. `derived_from.by` 는 DB 에만 남는다. 계약 §1 · §9 의 두 줄은 그 판이 나간 뒤 고치고, 그때까지 「`elem` 있는 줄만」 을 지킨다.
- **D-725 착지(12-22)** — main `86351d3a`(코드 `81013fd7`). 포털이 `core/morph_basis.py` · `core/carryover_build.py` · `core/job_worker.py` 를 읽어 알림의 넷을 확인하고 §8 · §9 를 고쳤다.
  알림에 없던 것 하나 — 같은 관문이 이월 변위장에도 걸려 모프로 지나가던 줄이 `review` 로 내려올 수 있다(편지함에 적음). 관문이 두 앱에서 같아져도 여러 기저를 더한 덱은 DynaForge 가 다시 재야
  한다 — StepForge 는 변수 하나씩만 잰다.

## RL-D31 (12-22) W1 의 주인 확인 — 허브가 주인을 알 길이 아직 없다
- 본 것 — 허브가 서비스 신원으로 읽는 DynaForge 답(`auto_changes` 줄 · 세션 상세 `SessionRead`)에는 세션 주인이 없다. 그래서 RL-D29 에 적은 「등록 전에 주인의 StepForge 권한을 본다」 는 지금
  창구로는 지을 수 없다. DynaForge 는 「우리 쪽은 바꿀 것이 없다」 고 답했지만 이 칸은 필요하다.
- 청한 것 — 서비스 신원에게만, StepForge 에 묶인 세션에서만 주인을 돌려주는 좁은 읽기 하나. 목록 · 계보 · 봉투에는 싣지 않는다(이메일은 앱 안에만 — 계약 §1). 허브는 권한을 판정하는 데만
  쓰고 원장에는 판정 결과만 남긴다. 꼴은 DynaForge 가 정한다.
- 그때까지 — W1 은 그림자로 둔다. 주인을 모르는 채로 서비스 신원 등록을 켜지 않는다(닫힌 쪽).
- W2 도 같은 확인이 든다 — 파생 세션은 앞 세션 주인의 것이 되고 그 안에 새 개정의 이월 계획(CAD 에서 나온 내용)이 들어간다. 주인이 StepForge 를 못 쓰는 사람이면 자동 사슬이 그 내용을 넘겨주는
  길이 된다. W2 를 짓더라도 주인 확인이 서기 전에는 그림자까지만 켠다.
- **답(12-22)** — DynaForge 가 청한 꼴로 지었다(main `832db514` · 배포 전). 포털이 코드로 확인했다 — 서비스 계정 × 묶인 세션만 200, 그 밖은 404, 로그에 주인 이메일은 없다. 계약 §5 에 실었다.
  허브 규칙 — 등록 · 파생 **바로 앞에서** 읽고 담아 두지 않는다(권한은 바뀐다) · 포털 권한 계산으로 그 사람이 StepForge 를 쓸 수 있는지 본다 · 원장에는 결과 낱말만 · 404 와 포털에 없는 사람은
  「주인 모름」 으로 막는다. 배포 알림을 받은 뒤에 짓는다.

## RL-D32 (12-22) 비공개 세션의 덱을 저절로 등록하면 보이는 사람이 늘어난다 — 정할 것
- 본 것 — DynaForge 는 서비스 신원에게 묶인 세션의 파일을 공개 범위와 상관없이 내준다. StepForge 는 과제마다의 시야가 없다(`app/admins.py` — 읽기 `all_projects`). 그래서 W1 이 비공개
  세션의 덱을 등록하면 주인만 보던 덱의 내용(덱 이름 · 파트 구성 · 이월 결과)이 StepForge 를 쓰는 모두에게 보인다.
- 주인 확인으로는 안 막힌다 — RL-D31 의 확인은 주인이 StepForge 를 쓸 수 있는지만 본다. 주인이 과제를 묶은 것을 덱을 여는 데까지 동의한 것으로 볼지는 다른 물음이다.
- 지금 위험은 없다 — W1 은 그림자라 쓰기가 0 이다. 사람이 스스로 부르는 `dynaforge_deck_to_step_forge` 는 그 사람의 결정이라 이 물음 밖이다.
- 권하는 것 — 비공개 세션은 저절로 등록하지 않고 막힘(`private_session`)으로 적어 주인이 직접 등록하게 한다. 공개 · 부서 공개도 StepForge 쪽이 더 넓을 수 있으니 함께 정한다. 그러려면
  `auto_changes` 줄이나 주인 읽기에 공개 범위 칸이 하나 더 있어야 한다(지금은 없다). **사용자 결정이 서기 전에는 W1 실제 등록을 켜지 않는다.**
- **사용자 결정(12-22) — 「비공개는 빼기(권장)」.** 비공개(`private`) 세션의 덱은 저절로 등록하지 않고 막힘 `private_session`(「주인이 직접 등록」)으로 적는다. 주인이
  `dynaforge_deck_to_step_forge` 를 한 번 부르면 그 뒤 이월은 저절로 이어진다.
- 공개 범위는 주인 읽기의 답에 칸 하나(`visibility`)로 청했다 — 등록 바로 앞에서 주인과 같은 때의 값으로 본다(`auto_changes` 에 실으면 그 사이에 바뀔 수 있다). 칸이 없으면 비공개로 본다(닫힌 쪽).
- 아직 안 물은 것 — 팀 · 부서 공개(`team` · `department`) 세션이다. StepForge 로 가면 그 범위보다 넓게 보인다. 물은 것은 비공개뿐이라 결정에 넣지 않았다. 실제 등록을 켜기 전에 묻고, 그때까지는
  이 둘도 등록하지 않는다. → **답(12-23) — 전사 공개만 등록한다**(RL-D37).
- W2(파생)는 이 결정 밖이다 — 파생 세션은 앞 세션의 주인 · 보이기를 그대로 물려받아 보이는 사람이 늘지 않는다.

- **DynaForge 답(12-22)** — 칸을 지었다(가지 `integrate-1219` 의 `13fa4e30` · 포털이 코드로 확인). 아직 main 이 아니라 합칠 때 해시가 바뀔 수 있다 — 판 알림을 받으면 그때의 커밋으로 고친다.
  세션의 공개 범위가 비어 있으면 `null` 이 올 수 있고, DynaForge 도 빈 값을 비공개로 보므로 허브도 그렇게 본다.

## RL-D33 (12-22) StepForge D-726 · D-727
- main `bad5c9cd`(코드 `a991ba3c`) · Drive `dist-20261222-054455Z`. 포털이 코드로 `split_from` 의 자리와 이월 열쇠를 확인하고, Drive 의 판 폴더와 `latest/` 의 두 숫자가 알림과 같은 것을 보았다.
- `split_from` 은 힌트라 허브 사슬이 판정에 쓰지 않는다. 새 반쪽의 레시피나 접촉을 원래 파트에서 물려받을지는 DynaForge DF-RL3 (e) 설계의 거리다(`plan.json` 에 없으므로 필요하면 그쪽이 StepForge 에 청한다).
- D-727 은 REST 로 같은 계산을 겹쳐 부를 때만 걸린다. 게이트웨이의 StepForge 도구 호출은 MCP 라 안 걸렸고, REST 다리(`rest_call`)와 콘솔은 걸릴 수 있었다.

## RL-D34 (12-23) DynaForge 12-22 판 착지 — 계약 두 줄 · 새 파트 접촉 · 10절점 사면체 차례가 앱마다 다름
- 판 — main `732eba01`(코드 `b15ca99e`) · Drive `dist-20261222-233350Z` · 바이너리 `5229ec13`. 포털이 코드 · Drive 해시(판 폴더 = `latest/`) · dev health 를 보았다. RL-D32 의 `13fa4e30` 은 이 판에 들었다.
- `new_part_contacts` — 자동 사슬은 `inherit` 를 켜지 않는다. DynaForge 가 「닮은 옛 파트는 후보」 라 했고, 틀린 접촉이 저절로 들면 결과를 봐야 안다. 요약의 수만으로는 물려받을 접촉이 있는지 모른다
  (`report` 에서 `inherited` 가 0) — W2 를 지을 때 「새 파트가 있으면 보고의 `inheritable` 을 사람에게」 로 적는다.
- 멱등 열쇠에 옵션이 하나 늘었지만 기본값은 같은 열쇠라 이미 지은 파생은 그대로 찾는다.
- rc 1 로 바뀐 꼴 — 자동 파이프라인은 앱 계약(`auto_*`)만 부르고 op 을 직접 부르지 않는다. 포털에 고칠 것은 없다. 사람이 짠 절차 · 루틴이 그 op 을 부르면 실패로 드러난다(편지함에 적음).
- **10절점 사면체** — DynaForge 가 이 판에서 고친 차례를 StepForge(`core/deck_surface.py`)와 pyKooCAE(`KooRigidBodyProperties.py`)가 옛 꼴로 들고 있다. 어느 쪽이 맞는지는 R16 Vol I 그림 19-31 을
  직접 보고 정했다(DynaForge 가 맞다). StepForge 관문에 사면체 하나를 넣어 재니 1.1 배로 늘린 매뉴얼 차례 요소가 `mid_outside` 로 거절되고 옛 차례는 통과했다. 두 세션에 알렸다 — 고칠지는
  그쪽이 정한다.
- **pyKooCAE 답(12-23)** — 맞다고 확인하고 그쪽 사용자에게 고칠지 묻는다. 질량 · 관성 셈은 매뉴얼 차례 사면체에서 0.875 배다(강체 낙하의 끝 시각 · 회전 중심에 쓴다 — 덱의 질량은 안 바뀐다). 읽고 쓰기는
  카드 차례 그대로다. 더 찾은 것은 `TRANSFORM` 거울 변환이 중간 절점을 틀리게 쓰는 것이다(rc 0 — 포털이 XY 갈래를 코드로 확인). 지금 배포된 Pre v144 의 바이너리는 `448b2dbc` 이고 `5229ec13` 은 v145 에
  든다(때 미정).

## RL-D35 (12-23) DynaForge 보안 판 — 받기 전 `.env` 한 줄
- 판 — main `557eb941`(코드 `4ef29353`) · Drive `dist-20261223-062506Z`(판 폴더 = `latest/` · 앞 판과 `BUILD_INFO.txt` 만 다름) · 바이너리 `5229ec13` 그대로. dev health 확인. 받은 편지함 `2026-12-23.md` 의 받을 판을 이것으로 바꿨다.
- 포털이 걸리는 자리는 하나다 — 챗 업로드의 DynaForge 목적지가 호스트 경로를 `upload_local_path` 에 넘긴다(`routes.py` dispatch). 그 폴더가 `KOORM_MCP_READ_ROOTS` 에 없으면 거절된다. 포털 코드는 고칠 것이 없다.
- 업로드 폴더를 옮기면(`HWAX_UPLOAD_STAGING`) 그 줄도 함께 고친다. dev 에서 옮길 계획은 없다.
- 폴더를 열어도 남의 업로드를 짚기 어렵다 — 파일은 `<사용자>/<무작위 uuid>/` 아래에 있고 기한이 지나면 지워진다.
- 운영의 DynaForge 는 다른 노드에서 돈다. 경로만 넘기는 길이라 그 노드에서 같은 경로가 안 보이면 이 판과 상관없이 챗 덱 올리기가 안 된다 — 편지함 2026-12-23 Q2 로 물었다. 안 보인다는 답이 오면 본문을 REST 로 나르는 길을 따로 짓는다.

## RL-D36 (12-23) StepForge D-728 · D-729 착지 — 간소화 CAD 이어 짓기 · 10절점 차례
- 판 — main `cbbffc0a`(코드 `5316f4cb`) · Drive `dist-20261223-075628Z`(판 폴더 = `latest/` · 두 숫자가 알림과 같음) · dev 게이트웨이 226 도구. 새 두 도구의 읽기 · 쓰기는 앱 표지로 맞게 갈렸다.
- 10절점 — 앞서 거절되던 매뉴얼 차례 사면체(1.1 배 늘림)를 새 코드에 넣으니 `mid_outside` 0 으로 통과한다. 좌표로 가리는 함수도 옛 차례와 매뉴얼 차례를 바르게 갈랐다.
- 허브 사슬은 바꿀 것이 없다. 이월은 여전히 간소화 CAD 과제의 개정에서 걸리고 상태 줄도 그 과제에 나온다. `held` 판을 받아들이는 것은 사람의 결정이라 사슬이 `link_simplified_cad` 를 부르지 않는다.
- 운영자 정의 — `link_simplified_cad` 를 선택 칸(needs_tool)에 둔다. 필수 칸이면 옛 판이 떠 있는 박스에서 운영자 동기화 전체가 멈춘다(RL-D29 와 같은 까닭). StepForge 소스와 맞대는 시험은 선택 칸의 이름을 따로 센다 —
  이 박스의 `../StepForge` 작업본이 그 판보다 낡아 도구가 없을 수 있다.
- 게이트웨이 목적 묶음을 따로 둔 까닭 — 「개정 이월」 묶음에 넣으면 간소화 CAD 가 없는 과제에도 단계가 늘어 읽을 글이 길어진다.

## RL-D37 (12-23) W1 실제 등록 — 전사 공개 세션만, 넣기 바로 앞에서 두 번 본다
- **사용자 결정(12-23) — 「전체 공개로해」.** 물은 것은 「전사 공개 세션만 저절로 등록하고 팀 · 부서 공개는 뺄까」 였고, 이 답을 **전사 공개(`company`) 세션만** 으로 읽었다. 팀 · 부서 공개는 막힘
  `not_company_wide`, 비공개는 `private_session` 이다. 어느 쪽이든 사람이 `dynaforge_deck_to_step_forge` 를 직접 부르는 길은 그대로 열려 있다.
- 길 — 포털 엔진(click · auto)이 게이트웨이 도구 `dynaforge_deck_to_step_forge` 를 서비스 신원(`system:auto-pipeline`)으로 부른다. 앱 사이 파일은 허브가 옮긴다는 RL-D2 그대로다. 사람 명의 길과 같은
  함수라 인클루드 닫힘 · 크기 · sha256 규칙이 갈라지지 않는다.
- **열리는 문이 셋** — 스위치 `AUTO_PIPELINE_REVISION_FOLLOW`(기본 off) · 게이트웨이 박스 파일의 허용 목록에 `_gateway:dynaforge_deck_to_step_forge` · DynaForge `KOORM_AUTO_SERVICE_EMAILS`. 하나라도
  없으면 쓰기가 0 이다. 허용 목록으로 열 수 있는 게이트웨이 자체 도구는 이것 하나다(다른 이름은 적어도 안 열린다).
- 세션을 보는 차례 — 공개 범위 → 지금도 그 과제에 묶였나 → 초안이 아닌가 → 주인이 포털이 아는 사람이고 StepForge 권한이 있나. **받기 전과 넣기 바로 앞에 두 번** 본다. 덱이 크면 받는 데 몇 분이
  걸려 그 사이 공개 범위나 권한이 바뀔 수 있다.
- 주인 권한을 `entitlements` 로 묻지 않고 `POST /internal/access/check` 를 새로 둔 까닭 — ① 원장에 없는 이메일도 `entitlements` 에서는 기본 허가를 받아 「쓸 수 있다」 로 보인다 ② 이메일이 주소에 실리면
  접속 로그에 남는다. 주인 이메일은 답 · 감사 · 원장 · 로그 어디에도 적지 않는다.
- 다시 하기 — 결과를 모르는 실패(연결 · 5xx · 시간 초과)는 1분 · 5분 · 30분 · 2시간 · 6시간 뒤 다섯 번까지다. 이미 들어갔으면 StepForge 가 같은 바이트를 `reused` 로 돌려줘 두 번 생기지 않는다.
  앱 밖에서 풀리는 막힘(주인 권한 없음 · 주인 모름 등)은 DynaForge 가 다시 알려 주지 않으므로 auto 가 여섯 시간마다 다시 본다. 공개 범위를 바꾼 것도 세션이 다시 나와야 보인다 — click 이면 「다시」 로 본다.
- 박스 설정이 빠져 막힌 것(허용 목록 · 토큰)은 줄을 고치지 않고 그 박자를 멈춘 뒤 화면 위 글(note)에 적는다. 줄마다 막힘을 남기면 설정을 고친 뒤에도 줄을 하나씩 풀어야 한다.
- 한 박자에 셋까지 — 덱을 통째로 옮기는 일이라 해석 박자와 update-all 의 기다림을 붙들지 않게 했다.
- dev 에서 못 본 것 — 살아 있는 사슬 전체. dev DynaForge 에는 서비스 계정에 보이는 세션이 없고 `KOORM_AUTO_SERVICE_EMAILS` 도 비어 있다(12-23 읽기로 확인). 지금 증거는 가짜 앱 시험(게이트웨이 23 · 포털 시험)과
  변이 확인(게이트웨이 10 가지가 모두 붉음)이다. 첫 실물 확인은 cae00 에서 shadow → click 한 줄 → auto 차례로 한다.

## RL-D38 (12-23) W2 — 이월 계획이 서면 DynaForge 새 세션을 저절로 짓는다
- 길 — 포털이 StepForge `auto_changes` 의 `carryover` 줄을 따로 둔 커서로 읽어 원장에 적고(W2 줄), click · auto 면 게이트웨이 도구 `step_forge_carryover_to_dynaforge` 를 서비스 신원으로 부른다. 도구가 계획
  묶음을 받아 DynaForge `POST /sessions/{앞 세션}/derive` 에 한 요청으로 넘긴다. 새 세션이 서면 포털이 `session_lineage` 로 적용이 끝날 때까지 본다. 스위치는 W1 과 같은 것 하나다.
- **앞 세션을 고르는 자리** — StepForge 덱 등록의 출처(`list_decks` 의 `source.session_id`)다. 같은 개정에 묶인 세션이 여럿이어도 계획은 그 덱에서 나왔으므로 짐작할 것이 없다. 세션에서 오지 않은 덱(손으로
  올린 파일)은 `no_source_session` 으로 막는다.
- **서비스 전용 도구로 둔 까닭** — 사람은 이미 두 걸음(`artifact_to_dynaforge_session` → `derive_session_from_carryover`)으로 같은 일을 하고, 도구를 더 얹으면 목록만 길어진다. 그래서 사람 목록 · `/tools-map` 의
  `map` 에는 없고 `service_only` 칸에만 있다. 그 칸이 없으면 포털이 도구를 못 찾는다(부르기 전에 `tool_missing`) — 가짜 게이트웨이 시험만으로는 안 보이던 틈이다.
- 허용 목록에는 도구 하나만 적는다. 그 도구가 안에서 부르는 StepForge 읽기 넷(`carryover_state` · `list_decks` · `carryover_report` · `download_artifact`)은 도구가 도는 동안만 열린다. 넷을 따로 적게 하면 하나를
  빠뜨린 박스가 중간에서 막힌다.
- **재결속은 `geometric`** — 계약 §5 단계 5 · §6 이 자동 사슬에 정한 값이다. 처음 지을 때 옵션을 비웠다가 계약과 맞대며 고쳤다(게이트웨이 `bf2a8c9`). 비우면 다시 메시한 파트의 접촉 · 구속이 모두 거절된다. 새 파트의
  접촉 물려받기(`inherit`)는 켜지 않는다(RL-D34) — 새 파트 수를 표에 적고 접촉은 사람이 본다고 말한다.
- **거절이 있어도 새 세션은 「확정」 이다** — DynaForge 의 초안 · 확정은 계획의 review 줄로만 정해진다. 상태만 보면 거절된 줄을 놓치므로 계보 요약의 거절 수 · 다시 이은 수 · 못 이은 수를 표에 함께 적는다.
- **지금 판(current)인 개정만 저절로 넘긴다** — 켜는 날 커서가 처음부터 읽으므로, 거르지 않으면 대체된 옛 개정의 모델까지 한꺼번에 짓는다. StepForge `ready.current` 는 초안과 대체됨을 가르지 않아 초안 개정도 여기서
  멈춘다(`not_current`). 사람은 그 줄도 눌러 지을 수 있고, 개정을 current 로 정하면 저절로 이어진다.
- **공개 범위는 보지 않는다**(RL-D32) — 새 세션은 앞 세션의 주인 · 공개 범위를 물려받는다. 다만 **새 CAD 에서 나온 메시가 앞 세션을 볼 수 있던 사람에게 보인다.** 사람이 손으로 파생해도 똑같은 결과라 막지 않았다.
  대신 주인이 StepForge 를 쓸 수 있는 사람인지는 W1 처럼 받기 전 · 넣기 바로 앞에 두 번 본다.
- 같은 계획은 한 번만 — 원천이 같은 계획을 다시 내거나 이월이 다시 돌다 같은 계획으로 돌아와도 결과를 되찾는다. 새 `plan_key` 면 다시 넘기고 세션이 하나 더 선다(계보의 머리가 원천 — RL-D21).
  줄이 처음으로 돌아가도 DynaForge 가 (앞 세션, 계획, 옵션)으로 앞 세션을 돌려주므로 두 벌이 생기지 않는다.
- 적용의 성패는 늘 계보로 읽는다 — 실패한 파생도 `created: false` 로 돌아온다(계약 §5). 못 읽으면 다섯 번까지 다시 보고 `derived_unreadable`(지운 세션도 이 꼴이다), 하루를 넘기면 `apply_stuck` 이다.
- 이월 묶음의 파일 상한 64 를 900 으로 올렸다 — 바뀐 파트마다 파일이 하나라 큰 조립이 쉽게 넘는다(받는 쪽 multipart 가 한 요청에 1,000). 사람이 쓰는 `artifact_to_dynaforge_session` 도 함께 풀렸다.
- dev 에서 못 본 것 — W1 과 같다. dev DynaForge 에 묶인 세션이 없고 서비스 계정 설정도 비어 있다. 증거는 두 앱의 코드 꼴에 맞춘 가짜 시험과 변이 확인(게이트웨이 14 · 포털 16 이 모두 붉음)이다.

## RL-D39 (12-23) HB-RL4 첫 조각 — 핫스폿의 덱 칸을 허브가 채워 수정안까지 한 번에
- 도구 `dynaforge_hotspots_to_step_forge`(게이트웨이 로컬 · 읽기) — 리포트 id 와 CAD 과제 id 를 받아 `report_hotspots(view=contract)` → 덱 맞대기 → `hotspot_proposals` 를 부르는 사람의 자격으로 잇는다. LLM 이 줄 스무 개를
  받아 덱 칸을 고쳐 다시 넘기면 같은 글이 모델을 두 번 지나고, 번호를 옮겨 적다 틀린다.
- **덱은 바이트로 맞댄다** — StepForge 등록의 닫힘 지문은 (주 덱 이름 · 주 덱 sha256 · 인클루드 표)의 해시라, 리포트의 원본 K 파일 sha256 을 넣어 다시 세면 같은 등록인지 정확히 나온다. 이름이나 세션 번호로 고르면
  고친 덱을 옛 등록에 이을 수 있다. 인클루드 바이트는 등록 쪽 값을 쓰므로 「주 덱이 같다」 까지만 말한다(`includes_checked: false`). 지문 셈은 시험이 StepForge 원문과 맞댄다.
- 같은 등록이 없으면 등록하는 법과 함께 멈춘다. 사람이 `deck_id` 를 주면 그 등록을 쓰되 원본과 같은 바이트인지를 `verified` 로 말한다 — 제어 카드만 바꾼 덱처럼 메시가 같은 다른 덱이 실제로 있어 막지 않았다.
  요소 · PID 가 어긋나면 StepForge 가 줄마다 거절한다.
- 요소 번호가 없는 줄은 넘기지 않고 센다(RL-D30). 전부 그런 전각도 압축 리포트면 `no_element` 로 답하고 deep 리포트를 가리킨다.
- 읽기로 둔 까닭 — 안에서 부르는 셋이 모두 읽기 판정이다(`hotspot_proposals` 는 사용자 결정 12-18). 읽기 전용 토큰도 부르고, 안쪽 셋은 그 이름으로 다시 판정된다. 심의 좌석의 자유 조회 접두에는 걸리지 않는다.
- **함께 찾은 결함** — 게이트웨이는 `list_` · `get_` 으로 시작하는 읽기를 300초 담아 두는데, REST 로 바로 넣는 옮기기 도구 셋(덱 등록 · 이월 묶음 · 파생)은 그것을 비우지 않았다. 등록하고 곧바로 `list_decks` 를 부르면 등록 전
  목록이 나왔다. 이제 넣기에 성공하면 그 앱의 것을 비운다.
- HB-RL4 에 남은 것 — 설계안 → 이월 → 적용 → 덱 ref 사슬, 후보 id → 설계안 id 표, 최선 다시 지어 확인. 셋 다 연구 원장을 허브에서 읽어야 하는데 그 길(pyKooCAE 연구의 MCP — PK-RL5)이 아직 없다. 표만 먼저
  지으면 넣을 줄이 없어 짓지 않았다.
- dev 에서 못 본 것 — 살아 있는 두 앱으로 끝까지 부르기(dev 에 등록된 DynaForge 덱과 그 리포트의 짝이 없다). 받은 편지함 2026-12-23-postprocessor Q2 로 묻는다.

## RL-D40 (12-23) 연구 도구는 여섯 — `study_run` 은 MCP 로 내지 않는다
- pyKooCAE 의 권고를 받아들였다. `study_run` 은 잡이 다 끝날 때까지 돌아오지 않고 위끝이 72시간이다. 게이트웨이의 호출 제한(1,800초)에 먼저 걸려, 부른 쪽은 실패로 보는데 잡은 계속 돈다. `study_tick` 은 기다리지 않고
  돌아오고 끊겨도 다음 부름이 잇는다. CLI 의 `study run` 은 그대로다.
- 바꾸는 셋(create · tell · tick)은 파괴 표지까지 참이다. `tick` 은 Slurm 잡을 내므로 게이트웨이의 읽기 목록에 넣지 않는다. 판정 줄은 도구가 `tools/list` 에 뜬 뒤 그 표지와 맞대며 단다.
- **어림으로 센 코어 시간은 잰 값과 섞어 말하지 않는다** — 예산은 어림으로도 줄지만 낱말(`est:wall` · `est:median`)과 어림 몫(`core_h_est`)이 따로 온다. 연구 묶음(HB-RL3)의 요약은 이 둘을 합친 수만 보이지 않는다.
- 계약의 문장은 옮기기 전에 pyKooCAE 코드와 하나씩 맞댔다(`StudyEvaluator.py` · `StudyKmmRecipe.py` · `StudyKcr.py` · `StudyLedger.py`). 어긋난 것은 없었다. 실제 해석으로는 아직 돌리지 않았다 — 가짜 Slurm 시험뿐이다
  (LS-DYNA 라이선스 만료).
- HB-RL4 의 남은 셋은 그대로 PK-RL5(SmartTwinMCP) 뒤다. 섞은 연구의 앞 단계 지문(`repro.deck.dynaforge.fingerprint`)이 후보 id → 설계안 id 표에서 덱을 되짚을 열쇠가 된다.
