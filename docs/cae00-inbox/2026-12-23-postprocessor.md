# 2026-12-23 — 후처리 이미지 Post v62(stcx — 운영 측 설치) · 핫스폿에서 CAD 수정안까지 한 번에

> 12-12 글 5절의 v61 을 대신한다. v61 을 아직 안 깔았으면 건너뛰고 **v62 만** 깐다. v61 을 이미 깔았으면 급하지 않다 — 다음 설치 때 바꾼다.
> 2절은 다음 update-all 한 번에 받는다. 손으로 할 일은 없다.

## 물음

| 번호 | 받는 곳 | 무엇 | 돌려받을 것 |
|---|---|---|---|
| Q1 | 운영 헤드 | v62 를 깔았는지 | 깐 시각 · `SmartTwinPostprocessor.release.json` 의 `version` |
| Q2 | 해석하는 사람 | 2절의 도구를 실제 리포트 하나로 불러 봤는지 | 됨 · 안 됨이면 답의 `code` 한 낱말(과제 이름은 빼고) |

## 1. Post v62

- 자리 — Drive `ApptainerImages:SmartTwinPreprocessor/`. 별칭 `SmartTwinPostprocessor.sif` · `SmartTwinPostprocessorGUI.sif` 와 `SmartTwinPostprocessor.release.json` 이 v62 를 가리킨다. 해시 파일은
  `SmartTwinPostprocessor_20261223_v62.SHA256SUMS` 다. 포털 세션이 Drive 의 바이트 수 · 해시 · release.json 이 아래와 같음을 봤다.

  | 파일 | 바이트 | 파일 sha256 |
  |---|---|---|
  | `SmartTwinPostprocessor_20261223_v62.sif` | 1,156,833,280 | `a29dca306f87d0e251ee83c11122318333c1a17156e67432328d2ca711d2d4af` |
  | `SmartTwinPostprocessorGUI_20261223_v62.sif` | 370,651,136 | `587702ff2bdb6646a70fc2eff6219470c6bad3c9005b53ee6a81c91b5462bacf` |
  | `SmartTwinPostprocessor_20261223_v62.tar.gz` | 575,570,109 | `0d3e611cc60aba5f16be90cffc09df823e174b2b51297e342322eaf63421b798` |

- 바꾸는 법 — 이미지만 바꾼다. 설정 · 부르는 꼴은 그대로다.
- v61 과 다른 점(KooD3plotReader `78950dd` → `ff15d2f` · C++ 변경 없음 · 리포트 산출은 그대로)
  - 브리프 평가 도구(`koo_deep_report.brief_eval`)가 숫자가 아닌 답(NaN · 무한대)을 맞은 답으로 채점하지 않는다. 운영에서 쓰는 도구는 아니다.
  - DynaForge 해석 어휘가 0.5 에서 0.6 이 됐다(소견에 고장모드 칸이 선택으로 생겼다 — 비어 있어도 된다).

## 2. 핫스폿 → CAD 수정안을 한 번에(게이트웨이 `dynaforge_hotspots_to_step_forge`)

- DynaForge 리포트 번호와 StepForge 과제 번호만 주면, 나쁜 자리를 CAD 의 파트 · 면 · 피처에 잇고 수정안을 받는다. 전에는 줄을 받아 덱 번호를 손으로 바꿔 다시 넘겨야 했다.
- 미리 있어야 하는 것 — 그 리포트를 낸 덱이 그 CAD 과제에 등록돼 있어야 한다. 없으면 `deck_not_registered` 와 등록하는 법을 답한다.
- 처음 부르면 StepForge 가 잡을 걸고 몇 초 뒤 다시 부르라고 답한다. 같은 말로 다시 부르면 보고서가 온다.
- 전각도 압축 리포트에는 요소 번호가 없어 `no_element` 로 답한다. 고장이 아니다 — 같은 런의 deep 리포트로 부른다.
- 두 앱의 판 — StepForge 는 `2026-12-23-stepforge.md`, DynaForge 는 `2026-12-23.md` 의 판이면 된다. DynaForge 가 12-20 앞의 판이면 `upstream` 이나 `old_app` 으로 답한다.
- 이 박스 확인(읽기만) — 게이트웨이 `/tools-map` 의 `map` 에 `dynaforge_hotspots_to_step_forge` 가 `_gateway` 로 있다.
- 함께 고친 것 — 덱을 등록하거나 이월 묶음을 옮긴 바로 뒤 5분 동안 목록이 옮기기 전 것으로 나오던 문제를 고쳤다.

주소 · 계정 · 과제 이름은 적지 않는다.
