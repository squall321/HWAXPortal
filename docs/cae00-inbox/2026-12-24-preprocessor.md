# 2026-12-24 — 전처리 이미지 Pre v145(stcx — 운영 측 설치) · 다시 만들 덱 두 가지

> 12-15 글의 v144 를 대신한다. v144 를 아직 안 깔았으면 건너뛰고 **v145 만** 깐다. update-all 몫이 아니다 — 이미지 교체는 지금처럼 운영 쪽 사람 몫이고 때도 그쪽이 정한다.
> 급한 것은 이미지보다 **2절의 덱**이다. 앞 판이 성공이라고 말하고 틀린 덱을 낸 경우가 둘 있다.

## 물음

| 번호 | 받는 곳 | 무엇 | 돌려받을 것 |
|---|---|---|---|
| Q1 | 운영 헤드 | v145 를 깔았는지 | 깐 시각 · `SmartTwinPreprocessor.release.json` 의 `version`(안 깔았으면 「안 깖」) |
| Q2 | 해석하는 사람 | 2절에 드는 덱으로 돌린 해석이 있는지 | 없음 · 있음이면 갈래(초기응력 · 거울)와 건수 |

## 1. 판 — Drive `SmartTwinPreprocessor/`

| 파일 | 바이트 | 파일 sha256 |
|---|---|---|
| `SmartTwinPreprocessor_20261224_v145.sif` | 1,624,911,872 | `a33febcf5f69e7e66520214d23138e9c0edeec55a8e86a824c252369784ca1c8` |
| `SmartTwinPreprocessor_20261224_v145.tar.gz` | 1,386,125,560 | `7d39794e6b60a30539a964bb493b9beaaef24acd11b1324988a6be78757c9999` |

- 별칭 `SmartTwinPreprocessor.sif` · `SmartTwinPreprocessor.release.json` 이 v145 를 가리킨다. 해시 파일은 같은 폴더의 `SmartTwinPreprocessor_20261224_v145.SHA256SUMS` 다. 포털 세션이 Drive 의 바이트 수 · 해시 ·
  release.json 이 위와 같음을 봤다.
- 지은 것 — pyKooCAE `4b22eb72` · KooRemapper 바이너리 `5229ec13`(DynaForge 12-22 · 12-23 판과 같은 바이너리).
- KCR 의 사본을 따로 두고 쓰면 그 사본과 바이너리를 같은 v145 로 함께 바꾼다.
- **LS-DYNA 로는 돌려 보지 못했다**(dev 라이선스 만료). 덱과 명령까지만 본 결과다. 깐 뒤 늘 쓰는 작은 해석 하나를 먼저 돌려 본다.

## 2. 앞 판(v144 이하)으로 만든 덱 가운데 다시 만들 것

- **REMAP 을 둘 이상 이은 시나리오 — 초기응력이 사라졌을 수 있다.** 앞 REMAP 이 낸 응력(휨 · 굽힘 · 압입 · 예압 따위)이 다음 REMAP 에 넘어가지 않았는데 성공으로 끝났다.
  - 드는 것 — REMAP 단계가 이어지고, 뒤 단계 앞에서 응력을 쓰는 연산을 했고, 설정에 `dynain_embed: true` 가 없는 것.
  - 가리는 법 — 마지막 단계의 덱과 그 인클루드에 `*INITIAL_STRESS` 카드가 있는지 본다. 있어야 하는데 없으면 그 덱이다.
  - REMAP 이 하나뿐이거나, 여러 연산을 한 REMAP 의 `assemble` 에 모두 적었으면 해당하지 않는다.
- **거울 변환(KooMeshModifier `TRANSFORM` 의 Mirror)을 한 10절점 사면체 덱** — 중간 절점 차례가 틀렸다. v145 로 다시 만든다.
- 앞 판 KooRemapper 의 `convert`(tet10)가 쓴 10절점 사면체도 차례가 틀렸다. 이것은 다시 만들 것 없이 새 판의 `convert` 에 한 번 더 넣으면 바로잡힌다. `KooRemapper info <덱>` 이 `[WARN] 10 절점 사면체 …` 를 내면 그 덱이다
  (12-23 글 5절과 같은 이야기).
- 그 덱으로 이미 돌린 해석을 다시 돌릴지는 사람이 정한다.

## 3. 바뀌는 기본 동작 — 고장으로 보기 전에 볼 것

- **전에는 성공하던 REMAP 이 rc 1 로 멈출 수 있다.** 전에는 설정을 조용히 무시하고 틀린 덱을 냈다. 자주 만날 꼴은 넷이다.
  - 덱에 없는 파트 번호를 적었다.
  - 한 `assemble` 안에서 `disconnect` 뒤에 `refine` 이나 `contact` 를 건다 — REMAP 을 둘로 나눈다.
  - 파트를 고르지 않는 연산(`database` · `load`)에 `target_pid` 를 적었다 — 그 줄을 지운다.
  - 하중이나 구속을 걸 절점이 인클루드 안에만 있다 — `flatten_includes: true` 를 준다.
- **`matdb` 의 `target_pid` 가 이제 듣는다.** 앞 판은 경고만 내고 덱 전체의 재질을 바꿨으므로 같은 설정의 결과가 달라진다.
- **배치 제출이 덜 냈으면 rc 1 이다.** 덱을 못 만든 조건을 빼고도 성공으로 끝나던 것, 요소가 빠진 덱(rc 3)으로 잡을 내던 것, 다시 제출할 때 옛 덱으로 내던 것을 고쳤다.
- **큰 묶음 제출(`--mode large-scale`)의 `--time-limit` · `--partition` · `--memory` 가 이제 듣는다.** 적어 두고 안 듣던 값이 있으면 이번부터 그 값으로 나간다.
- 보드 형상(KAM) — 한 `*PCB` · `*ODB` 블록에 같은 키를 두 번 적었거나 윤곽이 닫히지 않았으면 rc 1 로 말한다. 아랫면 부품의 둥근 모서리와 호 윤곽이 바르게 나온다.
- 전체 표와 고치는 법은 pyKooCAE `docs/manual/04_KooRemapper/README.md` 의 「이 판에서 새로 rc 1 로 멈추는 것」 이다.

## 4. 새로 되는 것

- 설계 연구 — MCP 도구 `study_create` · `study_ask` · `study_tell` · `study_tick` · `study_status` · `study_result` 가 여섯 다 되려면 이 판이 있어야 한다. 도구 자체는 SmartTwin MCP(KooSlurm `698deef9` 뒤)가 낸다.
  - **이 판으로는 `study_tick` 이 덱을 짓는 연구가 로그인 노드에서 멈춘다**(더한 날 12-24). 평가기 `dynaforge_kcr` 이 부르는 KooRemapper 가 배포 묶음에 없어 `deck_build`(「KooRemapper 바이너리가 없거나 실행할 수 없다」)로 선다. 원장은 그대로다.
    다음 판 v146 이 전처리 이미지 안의 것을 부르게 고쳤다. 그 판이 오를 때까지 설계 연구는 만들어 두기만 하고 `study_tick` 은 기다린다.
- 포털 게이트웨이의 `design_candidates_to_decks` 를 연구와 함께 쓸 때도 이 판이 있어야 한다. 연구 없이 값을 직접 주는 길은 이 판과 상관없다.
- 누적 제출도 `nodes_per_job` 이 2 이상이면 여러 노드로 돈다. 적지 않으면 전과 같다.

주소 · 계정 · 과제 이름은 적지 않는다.
