# 2027-01-02 — StepForge 새 판: 부품 상세를 세트에서 켜고 끄기

세트의 부품 자리마다, 부품 앱이 만든 상세 모델을 넣을지 말지를 고른다. 전체 업데이트를 한 번 돌리면 들어온다. StepForge에 새로 적을 설정은 없고, 부품 앱 넷의 `.env`에 한 줄씩 더 적는다(3절).

같은 날의 [DynaForge](2027-01-02.md), [BatteryForge 등 셋](2027-01-02-forges.md), [PackageForge 등 넷](2027-01-02-forges-2.md)과 함께 받는다. 그래야 부품 앱에서 세트를 거쳐 해석 덱까지 이어진다.

## 물음

| 번호 | 받는 곳 | 무엇 | 돌려받을 것 |
|---|---|---|---|
| Q1 | 이 박스 | StepForge가 새 판으로 떴는지(2절) | 됨 · 안 됨(안 되면 나온 문구) |
| Q2 | 부품 앱을 쓰는 사람 | 4절을 한 번 끝까지 해 본 결과. 로그인한 사람으로는 아직 아무도 해 보지 않았다 | 된 차례까지의 번호와, 멈췄으면 화면의 문구(과제와 부품 이름은 빼고) |

## 1. 받을 판

| 무엇 | 받을 것 | 앞 판 |
|---|---|---|
| StepForge | main `5c969a42` · Drive `dist-20270102-112618Z` · 이미지 sha256 `bfb1dc7d…` · 캐시 열쇠 `0f4289c4…` | `d0e9cbec` · Drive `dist-20261228-092205Z` |

- `d2761d7c`([VC 3D 자동 갱신](2026-12-30-stepforge-vc-auto-view.md))을 품고 있다. 그 판을 따로 받을 필요가 없다.
- 포털과 게이트웨이가 2026-12-29 글의 판이거나 그 뒤여야 한다. 전체 업데이트는 함께 받는다.

## 2. 받은 뒤 확인

| 확인 | 어디서 | 기대값 |
|---|---|---|
| 도구 | `curl -s --noproxy '*' localhost:9110/tools-map`의 StepForge | `tool_count` 231 · `reachable` true · `set_details`가 있음 |
| 상세를 받을 준비 | 게이트웨이 `provision.env` | `STEPFORGE_SSO_SECRET`이 있음. 온톨로지 적용과 덱 등록에 쓰는 그 값이다. 없으면 상세 보내기가 503으로 거절된다([넣는 법](../core-link/server-setup.md)) |

## 3. 부품 앱 넷에 적을 주소

StepForge가 새 판으로 뜬 것을 확인한 뒤에 적는다. 앱이 도는 운영 노드에서, 앱 폴더의 `deploy/hwax/.env`에 한 줄씩 더한다. 이미 같은 값이 있으면 그대로 둔다.

| 앱 | 더할 줄 |
|---|---|
| PCBForge | `PCBFORGE_STEPFORGE_URL=http://127.0.0.1:8723/systems/pcbforge/link/step-forge` |
| InterconnectForge | `INTERCONNECTFORGE_STEPFORGE_URL=http://127.0.0.1:8723/systems/interconnectforge/link/step-forge` |
| ThermalForge | `THERMALFORGE_STEPFORGE_URL=http://127.0.0.1:8723/systems/thermalforge/link/step-forge` |
| MagneticsForge | `MAGNETICSFORGE_STEPFORGE_URL=http://127.0.0.1:8723/systems/magneticsforge/link/step-forge` |

- 이름이 `_STEPFORGE_TOKEN`으로 끝나는 줄이 있으면 비운다. 부른 사람의 로그인으로 잇는다.
- 적은 뒤 앱을 다시 띄운다. 도는 계산이 없을 때 앱 폴더에서 `bash deploy/hwax/stop.sh`, 이어서 `bash deploy/hwax/start.sh`.
- **PackageForge에는 적지 않는다.** 설정 파일을 읽지 않아 앱이 다시 뜨면 값이 사라진다. 다음 판에서 고친다.
- **BatteryForge에는 보내는 단추가 아직 없다.** 다음 판에서 더한다.
- 주소를 비우면 단추가 사라지고 파일로 받는다.

## 4. 쓰는 차례

1. 부품 앱에서 세트의 부품 자리를 고르고 상세를 만든다. 단추 이름은 PCBForge와 MagneticsForge(부품 등록 화면)가 「StepForge의 세트에서 가져오기」, InterconnectForge가 「StepForge에서 가져오기」다. ThermalForge는 2번에서 보낼 때 자리를 고른다.
2. 「StepForge로 보내기」(MagneticsForge는 「조립된 모양」 탭의 「StepForge에 등록」)를 누른다. **꺼진 채로 들어가므로** 세트의 모양은 아직 그대로다.
3. StepForge에서 그 과제의 파트 탭을 연다. 「부품 상세」 칸에서 켤 것을 고른다. 켜기 전에 새로 겹치는 곳, 떨어지는 이웃, 무게가 숫자로 나온다.
4. 「고른 대로 짓기」를 누르면 **새 과제**가 생긴다. 원본 과제는 바뀌지 않는다. 모두 끄면 원본 과제로 돌아온다.
5. 해석 덱까지 가려면 챗이나 Claude에서 `step_forge_set_to_dynaforge`로 넘긴다. DynaForge 세션의 「과제 · 개정」 탭에서 켠 덱을 짓는다.

세트의 다음 개정이 오면 고른 것을 이어받는다. 모양이 달라졌거나 확신할 수 없는 자리는 원래 모양으로 두고 「다시 맞춰야 함」이라고 적는다.

## 5. 알고 받아야 하는 것

- **과제마다 볼 사람을 정하는 기능은 꺼진 채로 둔다.** StepForge에 들어온 사람은 모든 과제를 본다. 보낸 상세도 같다.
- **쓰지 않는 지은 과제는 저절로 지워진다.** 고름을 바꿔 새로 지으면 어느 구성도 쓰지 않는 앞 과제를 치운다. 이름이나 개정을 적었거나, 덱이나 판정을 더한 과제는 남긴다. 남겨 둘 것은 이름을 바꿔 둔다.
- **BatteryForge의 상세에서 테라스를 끄면** 셀이 래핑 테이프와 0.05 mm쯤 겹칠 수 있다. 세트에 상자로 그려 둔 배터리에서 나온다. 켜기 전 미리보기의 새 겹침에 나오니 그때는 테라스를 켜 둔다. 다음 판에서 고친다.
- StepForge가 스스로 짜는 덱에는 부품 앱이 적은 무게와 채움 비율이 들어가지 않는다. 5번의 길로 지은 덱에는 들어간다.
- STEP이 아닌 CAD 파일(x_t, dwg 등)을 올리면 「STEP으로 바꿔 올려 주세요」라고 안내한다.
- 「경량 창」의 설계 변수에서 경계 값이 긴 소수로 나오면 설계 연구가 멈출 수 있다. 앞 판도 같다. 피하는 법은 [설계 연구 글](2027-01-02-design-study.md)에 있다.

## 6. 되돌릴 때

Drive의 `dist-20261228-092205Z`를 쓴다. DB는 그대로 둔다(표 여섯과 색인 하나가 늘 뿐이고, 앞 판이 그대로 여는 것을 합성 자료로 확인했다).

- **기다리는 짓기 작업(`set_build`)을 먼저 취소한다.** 앞 판은 이 작업을 집지 못하고, 그 과제의 뒤 작업도 함께 멈춘다.
- 되돌린 동안 「StepForge로 보내기」는 404가 된다. 다시 올린 뒤 보내면 된다.
- 되돌린 동안 상세를 넣은 과제의 질량은 쓰지 않는다. 채움 비율을 보지 않아 무겁게 나온다.

## 7. 아직 확인하지 못한 것

- 실제 포털 로그인으로 앱에서 세트까지 잇는 것. 합성 자료로는 부품 앱 여섯의 상세를 세트 하나에 함께 켜고 짓고 끄는 것까지 됐고, StepForge, 게이트웨이, DynaForge를 잇는 58항도 모두 통과했다.
- 실제 제품 크기의 세트. 합성으로는 몸체 5,000개짜리 상세를 바꿔 끼우는 데 50초, 확인하는 데 31초가 걸렸다.
- 상세를 켠 덱을 LS-DYNA로 푸는 것.
