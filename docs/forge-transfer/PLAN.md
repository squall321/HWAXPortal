# 부품 앱의 STEP · 덱을 StepForge와 DynaForge로 보내기

사용자 요청 2026-12-26 — 「게이트웨이에 STEP이랑 덱 보내는 도구 만들어줘」.

## 무엇을 짓나

부품 앱(PackageForge · InterconnectForge · ThermalForge · MagneticsForge · BatteryForge · PCBForge)에서 만든 파일을, 부르는 사람 본인의 권한으로 옮기는 게이트웨이 도구 둘이다. 파일 내용은 대화를 지나지 않는다.

| 도구 | 하는 일 |
|---|---|
| `forge_step_to_step_forge` | STEP을 StepForge의 새 과제(또는 있는 과제)에 올린다 |
| `forge_deck_to_dynaforge` | LS-DYNA 덱을 DynaForge의 새 세션(또는 내 세션)에 올린다 |

## 왜

지금은 InterconnectForge · ThermalForge · BatteryForge만 자기 화면에 보내기가 있고, 앱마다 공용 토큰을 `.env`에 넣어야 켜진다. 그러면 누가 보냈는지 남지 않고 박스마다 설정이 는다. 허브는 부르는 사람을 이미 알고 두 앱에 그 사람 이름으로 넣을 수 있다.

## 길

1. 앱의 도구가 알려 준 내려받기 주소(`/<앱>/api/…`)를 그대로 받는다. GET만 하고, 다른 앱이나 `/api/` 밖은 거절한다.
2. 부르는 사람의 포털 토큰으로 그 앱에서 받는다(`docs/forge-rollout/rest-credential.md` 1절과 같은 자격). 앱이 포털에 권한을 묻는다.
3. 파일의 이름이 아니라 내용으로 STEP · 덱 · zip을 가린다. zip이면 필요한 파일만 푼다.
4. StepForge는 `POST /api/projects/intake`(담당자 칸에 그 사람), DynaForge는 그 사람 자격으로 세션을 만들고 올린다.

## 하지 않는 것

- 서비스 토큰으로는 부르지 않는다. 과제와 세션의 주인은 사람이다.
- 있는 파일을 덮어쓰지 않는다. 이름이 같고 내용이 다르면 하나도 올리지 않는다.
- 앱마다의 주소 표를 두지 않는다. 앱이 새 주소를 내도 게이트웨이를 고치지 않게 한다.
- DropForge는 내려받을 STEP · 덱 주소가 없어 뺀다.
