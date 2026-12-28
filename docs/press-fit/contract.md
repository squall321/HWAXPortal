# 억지끼움 · 초기응력 계약 — 부품 앱 · StepForge · DynaForge 사이

이 문서가 세 쪽이 주고받는 꼴의 정본이다. 받은 계획서 v1.0(사내 숫자가 있어 이 리포에 싣지 않는다)의 제안 형식 셋을 실제 앱 구조에 맞춰 고친 것이다. 왜 그렇게 고쳤는지는 `context-notes.md`.

판: **1.5** (2026-12-28 — §3 `parts[]` 에 `body_uid` 를 더함. 1.4 는 2026-12-27 — 이완 세 걸음을 §4.1 에, StepForge 가 실제로 내는 묶음의 뜻을 §3 끝에 더하고, 지문을 셈하는 법과 이력의 `history` 를 §5 에 적음. 1.3 은 `pressmap` · 관문을 만들며 나온 것을 §4 ~ §6 에 더함. 1.2 는 앱 다섯의 실제 파일을 읽어 §2.2 를 바로잡고, §2.4 와 누르기 설정의 `part_uid` 를 더함. 1.1 은 StepForge 세션의 답으로 §3 을 다듬은 판). 칸을 더하면 1.x, 뜻을 바꾸거나 빼면 2.0.

## 1. 누가 무엇을 내나

| 넘기는 것 | 내는 쪽 | 받는 쪽 | 꼴 |
|---|---|---|---|
| 부품의 층 · 물성 · 판 | 부품 앱 | DynaForge | 앱이 **이미 내는** `report.json`(또는 `manifest.json`) + 물성 JSON. 새 파일을 만들지 않는다 |
| 앱이 모르는 것(단계 · 두께 기준 · 붙는 때 · 경과 시간 · 짝 부품) | 사람 | DynaForge | `extra` — `flatpart/1` 의 칸 이름을 그대로 쓴 부분 JSON |
| 앱이 없는 부품(테이프 · 폼 · 시트) | 사람 | DynaForge | 손으로 쓴 `flatpart/1` JSON |
| 자리 높이 · 지나는 층 · 순서 · 겹침 | StepForge | DynaForge | `setinstall/1`(§3) |
| 초기응력의 이력 | DynaForge | 덱 관문 · 사람 | `prestress.manifest/1`(§5) |

DynaForge 안에서는 앞의 셋을 한 벌의 **`flatpart/1` 보기**로 모아 쓴다. 이 보기는 받는 쪽이 만드는 것이고, 앱이 낼 의무는 없다.

## 2. `flatpart/1` 보기

### 2.1 공통 규칙
- 단위는 mm · N · MPa · s · °C. 칸 이름에 단위를 붙인다. 앱이 µm · kPa 로 주면 옮길 때 바꾸고 원래 값과 단위를 `field_status` 의 출처에 적는다.
- 층은 **아래에서 위로**(−z → +z). 1 이 맨 아래다.
- `thickness_basis` 는 `free`(자유) 또는 `installed`(설치). **앱에서도 extra 에서도 얻지 못하면 거절한다.** 겹침이 있다고 자유로, 없다고 설치로 짐작하지 않는다.
- 모르는 칸은 비우고 `field_status` 에 `missing`. 대신 쓴 값은 `assumed` 와 무엇으로 대신했는지. 앱이 확인된 값이라고 한 것만 `confirmed`.
- 앱의 값과 extra 의 값이 다르면 **멈추고 둘 다 보여 준다.** 어느 쪽도 조용히 이기지 않는다. extra 는 앱이 비운 칸만 채운다.
- `_` 로 시작하는 칸은 주석이라 읽지 않는다. 모르는 칸은 무시하지 않고 경고한다.
- 파일 지문이 적힌 파일은 실제 바이트와 견주고, 다르면 받지 않는다.

### 2.2 앱별로 어디서 읽나

| `flatpart/1` 칸 | InterconnectForge | BatteryForge | ThermalForge | MagneticsForge | PCBForge |
|---|---|---|---|---|---|
| `part_uid` · `part_rev` | `report.json` 의 `manifest` 안 `item` · `version`(과제 적용의 번호. FPCB 자체의 판은 `assembly_version`). 물성 JSON 은 `id` · `version` | `id` · `version` | `id` · `version` | `id` · `version` | `id` · `version` |
| `source_sha256` | 묶음 파일 지문 | 묶음 파일 지문 | `files[].sha256` | `digest`(앞 12자리) | `odb.sha256` |
| 층 순서 | 아래→위 | 아래→위 | 아래→위 | 아래→위 | **위→아래. 뒤집는다** |
| 층 두께 단위 | mm | mm | 물성 JSON 과 명세는 mm. **등록 본문만 µm. 바꾼다** | mm | mm |
| `thickness_basis` | 없음 → extra | 없음 → extra | 고상 TIM: `thickness`=자유 · `gap`=설치. 액상 TIM: `gap`=설치. PCM · 그라파이트: 없음 → extra | 없음 → extra | 없음 → extra(솔더레지스트까지 단단해 보통 눌리지 않는다) |
| `through_thickness` | 없음 → extra | 누름 계산 곡선(계산값 → `assumed`) | 고상 TIM `curve`. 물성 JSON 은 비 · MPa, 등록 본문은 압축률 % · **kPa** | 없음 → extra(`curve` 는 투자율이다. 읽지 않는다) | 없음 |
| `tolerance_mm` | 묶음에 없음. 항목 JSON 에만 층별 | 전극 층에는 없음. 래핑 · 부착 테이프 · 셀의 최소와 최대 | 등록 본문의 `tol`. 단위가 종류마다 다르다(고상 TIM mm, 시트 · PCM %) | 개정 본문에만 층별 `tol [아래, 위]` | 없음 |
| `field_status` | `confirmed` · `unverified` | `unconfirmed`(객체) | 값마다 `source` · `confirmed` | `unconfirmed` · `estimated` | 물성 JSON 의 `confirmed` · `unchecked`(글 목록) |
| `bends[]` | 굽힘선 있음. 순서 · 열성형 여부는 extra | 없음 | 없음 | 반지름만(선 없음) | 없음 |
| 단계 · `bonds.when` · `aging` · 상대 `part_uid` | 없음 → extra | 〃 | 〃(ThermalForge 의 `stage` 는 다른 뜻이라 쓰지 않는다) | 〃 | 〃 |

- 읽은 판은 InterconnectForge `d460d71` · BatteryForge `108d012` · ThermalForge `8a91fa5` · MagneticsForge `ec489b2` · PCBForge `897b571` 이다. ThermalForge 와 MagneticsForge 의 등록 본문에는 `app` 이 없어, 같은 묶음의 다른 파일에 딸린 것으로만 읽는다.
- 값이 앱의 어느 이름으로 오는지는 게시된 판의 실제 파일로 확인하고 읽는다. 이름이 바뀌어 못 읽으면 `missing` 이지 0 이 아니다.
- **ThermalForge 의 고상 TIM 덱은 이미 설치 두께를 0 으로 옮긴 곡선을 쓴다.** 그 덱의 재료에 초기응력을 더하면 두 번 센다. 이런 부품은 초기응력을 적지 않고 `already_installed` 로 표시한다.
- **InterconnectForge 의 FPCB 는 굽힘 초기응력을 이미 만들어 낸다**(`fpcb_flat.k` · `fpcb.k` · `fpcb_stress.k` 의 번호가 같다). DynaForge 가 다시 계산하지 않고 그 응력을 옮겨 쓴다.
- **PCBForge 의 휨 초기응력도 이미 있다**(솔리드는 기준 형상, 적층 셸은 초기응력). 휨의 부호는 낱말(볼록 · 오목)로 옮기지 않고 「부품면(TOP) 쪽 높이가 +」 인 높이값으로 옮긴다.
- 자기 차폐 시트는 MagneticsForge 가 낸다. ThermalForge 에는 그런 종류가 없다.

### 2.3 눌림에 꼭 필요한 최소 칸
`part_uid` · `thickness_basis` · 층별 두께 · 눌리는 층의 압축 곡선(또는 겉보기 압축 탄성계수). 곡선 대신 탄성계수를 쓰면 `assumptions` 에 「직선으로 봤다. 큰 압축에서 힘을 작게 본다」 가 들어간다.

압축 곡선 CSV 의 머리글은 `compressive_strain,pressure_MPa` 다. 첫 줄은 `0,0`, 두 칸 모두 늘어나기만 해야 한다. 곡선의 끝을 넘는 압축은 늘려 읽지 않고 거절한다.

### 2.4 보기에만 있는 칸(1.2)
앱이나 사람이 적을 의무는 없다. DynaForge 가 옮기며 채운다.

| 칸 | 뜻 |
|---|---|
| `through_thickness[].curve` · `modulus_MPa` · `curve_sha256` | 누름 법칙. 점 목록(변형률, MPa)이나 직선. 곡선 파일이면 지문까지 |
| `through_thickness[].pressed: false` | 이 층은 눌리지 않는다고 사람이나 앱이 적은 것 |
| `bends[].name` | 앱이 붙인 굽힘 이름 |
| `already_installed` | 앱의 덱이 이미 설치 두께에서 시작한다. 누르지 않고 얇은 층으로 둔다 |
| `own_prestress` | 앱이 제 초기응력을 만들어 두었다. 그 파일 이름과 까닭. 누르는 응력을 더하지 않는다 |

## 3. `setinstall/1` — StepForge 가 내는 설치 정보

묶음(zip) 하나에 `setinstall.json` 과 CSV 들. **같은 과제 판 · 같은 앱 빌드 · 같은 인자로 두 번 내면 바이트까지 같다** — 만든 시각을 본문에 넣지 않고, zip 안의 시각은 1980-01-01 로 고정한다.

```jsonc
{
  "schema": "setinstall/1",
  "set_ref": {"project": "…", "revision": "…", "cad_sha256": "…", "fold_state": {"fold_angle_deg": null}, "stage": null},
  "units": {"length": "mm", "volume": "mm3", "area": "mm2"},
  "made_by": {"app": "step_forge", "commit": "…"},
  "parts": [
    {"key": "P1", "name": "…", "path": "…", "material": "…", "role": "hard|soft|thin|unknown", "role_source": "ledger|name|person",
     "body": "solid|sheet", "sheet_thickness_mm": null, "part_uid": null, "body_uid": null, "deck_pids": [], "thickness_basis": null}
  ],
  "columns": {"file": "columns.csv", "sha256": "…", "grid_mm": 0.2, "grid_source": "person|part_size", "count": 0,
              "truncated": false, "truncated_note": null},
  "overlaps": [
    {"a": "P1", "b": "P2", "volume_mm3": 0.0, "max_normal_depth_mm": 0.0, "p90_normal_depth_mm": 0.0, "area_mm2": 0.0,
     "field_volume_mm3": 0.0, "file": "overlap_P1_P2.csv", "sha256": "…"}
  ],
  "order": [{"region": 1, "bottom_to_top": ["P1", "P2"], "columns": 120, "method": "ledger|outside|midplane|person"}],
  "seats": [{"region": 1, "hard_below": "P1", "hard_above": "P5", "seat_height_mm": {"min": 0, "p50": 0, "max": 0},
             "drawn_thickness_mm": 0.35, "press_mm": {"min": 0, "p50": 0.05, "max": 0}}],
  "unresolved": [{"type": "fully_buried|order_cycle|no_hard_below|no_hard_above|role_unknown|sheet_thickness_unknown", "parts": ["P3"], "columns": 12, "question": "…"}],
  "field_status": {"…": {"status": "confirmed|assumed|missing", "source": "…"}}
}
```

- **`columns.csv`** — 한 줄이 「한 자리의 한 층」 이다. 머리글은 `column,x,y,z,nx,ny,nz,layer,part,enter_mm,leave_mm`.
  - `(x, y, z)` 는 그 자리의 기준점, `(nx, ny, nz)` 는 아래에서 위로 향하는 단위 법선이다. `enter_mm` · `leave_mm` 은 기준점에서 법선을 따라 잰 거리다. 자리의 여러 줄은 `x … nz` 가 같다.
  - `layer` 는 1 부터이고 아래에서 위로 센다. 겹쳐 그려져 `leave` 가 다음 층의 `enter` 보다 커도 그대로 적는다.
  - `part` 는 `parts[].key` 다. **`key` 는 이 묶음 안에서만 쓰는 번호**이고, 부품을 가리키는 유일한 열쇠는 `path` 다(같은 이름의 부품이 흔하다). 자리 높이 · 눌림량은 여기서 계산할 수 있으므로 CSV 에 따로 적지 않는다.
  - 시트 바디(`body: sheet`)는 형상이 중간면 하나라 들어감과 나옴이 없다. 셸 두께의 절반씩 벌린 값을 적고 그 두께를 `sheet_thickness_mm` 에 적는다. 두께를 모르면 그 부품이 낀 자리는 `unresolved` 다.
  - 격자 간격은 사람이 주거나 부품 크기에 대한 비율로 정하고 `grid_source` 에 적는다. 다 못 쟀으면 `truncated: true` 와 어디까지 쟀는지를 `truncated_note` 에 적는다.
- **겹침 CSV** — 머리글 `x,y,z,nx,ny,nz,depth_mm`. 깊이는 법선 방향이다. StepForge 의 기존 「침투」 값(2V/A)과 이름을 나눈다(`normal_depth`).
- `role` 이 `hard` 인 부품 둘 사이가 자리다. `soft` 는 눌리고, `thin` 은 두께가 그대로인 채 따라 움직인다(FPCB · 그라파이트 · 금속 시트). 층 장부에도 이름에도 근거가 없으면 `unknown` 이고, 그 부품이 낀 자리는 `unresolved` 로 간다. **짐작해서 `soft` 로 두지 않는다.**
- `part_uid` · `deck_pids` · `thickness_basis` · `stage` 는 아는 만큼만 적고 모르면 `null` 이다.
- `body_uid`(1.5)는 부품 앱의 상세를 켠 세트에서만 채운다. 상세의 몸체마다 한 줄이고, `part_uid` 는 항목의 번호, `body_uid` 는 그 안의 몸체 번호다(`docs/forge-cad/contract.md` 4절). 지금의 DynaForge 는 모르는 칸이라고 경고만 하고 나머지는 그대로 읽는다.
- 완전히 묻힌 부품과 순서가 고리를 이루는 자리는 판정하지 않고 `unresolved` 에 적는다.
- StepForge 의 첫 판(D-740)이 내는 꼴에서 알아 둘 것(1.4).
  - 겹침 CSV 의 법선은 아래쪽 부품 `a` 의 바깥 법선이고, 깊이는 그 반대쪽(재료 안쪽)으로 잰다. 완전히 묻힌 쌍은 `max_normal_depth_mm` · `p90_normal_depth_mm` · `field_volume_mm3` 가 `null` 이다. `fully_buried` 의 `parts` 는 `[묻힌 것, 품은 것]` 차례다.
  - `role` 이 `unknown` 이면 `role_source` 는 `null` 이다. 위에 단단한 부품이 없거나 역할을 모르는 자리는 `order` 에만 있고 `seats` 에는 없다.
  - 단단한 부품 둘이 층 없이 겹친 자리도 `seats` 에 나온다(그려진 두께 0, 높이 음수). 받는 쪽은 누를 층이 없는 자리로 빼고 그렇게 말한다.
  - `method: ledger` 는 나오지 않는다. 층 장부는 부품 하나 안의 층이라 부품끼리의 차례 근거가 아니다. `stage` · `part_uid` · `deck_pids` · `thickness_basis` 는 늘 비어 있다.
  - 시트 바디는 부피가 없어 `overlaps` 에 들지 않는다. 겹침은 `columns.csv` 의 구간에서 본다.
  - `unresolved` 의 물음 글에 처음 만난 자리의 번호와 좌표가 있다. 버린 자리의 수와 겹침 격자를 넓힌 사실은 `field_status` 에 글로 있다.

## 4. DynaForge 의 누르기 — `pressmap`

자리 하나(단단한 면과 다음 단단한 면 사이)에서 같은 압력 p 가 모든 층을 지난다고 본다.

```
눌림량  C = Σ t_i(자유) − H
압력    Σ t_i · ε_i(p) = C       (thin 은 ε = 0)
설치 자리  z' = z_아래 + Σ_{j<i} t_j(1 − ε_j) + s · t_i(1 − ε_i),   s = 층 안에서의 자리(0 ~ 1)
응력    σ = −p · (n ⊗ n)
```

- 설정 파일의 칸은 `model` · `drawn` · `source` · `setinstall` · `part_map[{part, pid}]` · `seats[{name, hard, order, normal}]` · `layers[{pid, part_uid, role, law, method, free_thickness_mm}]` · `limits` · `output` · `extra_gap_mm` · `blend_mm` · `flatten_includes` 다. `extra_gap_mm` 는 그만큼 더 눌러 위 단단한 면과 틈을 남기고, `blend_mm` 는 덮이지 않은 곁으로 그 거리까지 눌림을 줄여 간다. 둘 다 `drawn: free` 에서만 쓴다. `part_uid` 는 부품 앱의 번호이고 이력에 그대로 남는다. 설치 정보의 번호와 다르면 경고하고 둘 다 적는다. `free_thickness_mm` 는 `drawn: installed` 에서만 쓴다.
- 손계산 확인값 — 0.05(1.0 MPa) · 0.30(0.5 MPa) · 0.05(1.0 MPa) 를 높이 0.30 에 넣으면 p 0.142857 MPa, 압축률 14.2857 % · 28.5714 % · 14.2857 %.
- `C ≤ 0` 인 자리는 누르지 않고 틈으로 적는다.
- 자리는 두 길로 얻는다. `source: deck`(덱 메시에서 법선으로 줄을 긋는다. 기본) 또는 `source: setinstall`(§3 의 CSV). 둘 다 있으면 자리 높이를 견줘 차이를 리포트에 적는다.
- 설치 정보의 아래 · 위는 StepForge 가 고른 방향이라 덱의 `hard: [아래, 위]` 와 반대일 수 있다. 반대면 뒤집어 읽는다.
- 설치 정보에 `deck_pids` 가 비어 있으면(StepForge 는 덱을 등록한 과제에서만 안다) `part_map` 이 꼭 있어야 한다.
- 누른 뒤 남은 겹침을 다시 재고, 0.001 mm 를 넘으면 경고한다. 거절하지는 않는다(곡면 메시의 처짐이 이만큼은 난다).
- `drawn: free` 면 그려진 메시가 자유 형상이고 누른 메시를 새로 낸다. `drawn: installed` 면 그려진 메시가 설치 형상이고, 자유 두께로 부풀린 **자유 메시**를 같은 요소 · 절점 번호로 낸다. 기준을 적지 않으면 거절한다.
- 거절 — 정한 압력 상한(기본 5 MPa) 초과, 눌린 두께가 자유 두께의 30 % 미만, 야코비안 하한 미만, 곡선 끝을 넘음, 순서를 정하지 못한 자리, 단단한 것끼리의 겹침. 하나라도 걸리면 **덱을 내지 않고 리포트만** 낸다.
- 응력을 적는 법은 둘이고 한 요소에 **하나만** 쓴다.
  - `stress` — `*INITIAL_STRESS_SOLID`.
  - `refgeom` — `*INITIAL_FOAM_REFERENCE_GEOMETRY` 에 자유 좌표를 적고 재료의 기준 형상 스위치를 켠다.
- 적힌 응력을 솔버가 재료마다 어떻게 받아들이는지는 **아직 확인하지 못했다**(dev 의 LS-DYNA 사용권이 끝나 있다). 재료 표에 `verified: false` 로 두고, 리포트와 이력에 그렇게 적는다.

### 4.1 이완 — `relaxbundle` · `relaxjudge` · `statetransfer`

기둥 하나하나의 압력만 맞춘 응력이라 이웃과는 균형이 맞지 않는다. 낙하 덱에 넣기 전에 한 번 푼다. 차례는 자르기 → 솔버(사람이나 클러스터) → 판정 → 옮기기다.

- **`relaxbundle`** — 눌린 부품(`core`)과 닿은 이웃만 잘라 작은 덱과 `bundle.json` 을 낸다. 눌러 넣는 짝을 묶은 접촉은 풀이 동안 미끄러지게 바꾼다. 낙하 덱의 접촉은 그대로다.
- **`relaxjudge`** — 솔버의 글 출력으로 합격 · 불합격 · **판정 못 함** 을 가른다. 출력이 하나라도 모자라면 합격이 아니다. 끝 코드의 3 은 「판정 못 함」, 5 는 「불합격」 이다. 이력을 주면 판정을 `judge` 에 적고, 합격일 때만 `state` 를 `relaxed` 로 바꾼다.
- **`statetransfer`** — 풀린 상태(`dynain`)의 좌표와 응력을 낙하 덱의 고른 부품에만 요소 번호로 옮긴다. 이력의 판정이 불합격이면 거절한다(4). 판정을 못 했거나 하지 않았으면 경고하고 옮기며, 관문도 그 덱에서 같은 말을 한다.
- 옮긴 응력은 따로 떨어진 파일이 아니라 낙하 덱 안에 적힌다. 그래서 §6 의 「초기응력 파일의 글이 다름」 경고는 이 덱에는 나오지 않는다.
- 솔버로는 아직 한 번도 돌려 보지 못했다. 볼 것은 셋이다 — 첫 상태의 응력이 적은 값인지, 동적 이완 동안 글 이력이 나오는지, `dynain` 의 실제 꼴.

### 끝 코드(새 기능만)
0 됨 · 1 입력이 틀림 · 2 내부 오류 · 3 대상이 없음 · 4 한도를 넘거나 다루지 못해 거절 · 5 낸 것이 자체 검사에 걸림. 0 이 아니면 결과 덱을 남기지 않는다. 이미 있는 기능의 끝 코드는 바꾸지 않는다.

## 5. `prestress.manifest/1`

DynaForge 가 초기응력 파일 옆에 `<이름>.prestress.json` 으로 남긴다. 만든 시각은 넣지 않는다(같은 입력이면 같은 바이트).

| 칸 | 내용 |
|---|---|
| `schema` · `state` | `prestress.manifest/1` · `pressed` → `relaxed` → `applied` |
| `made_by` | 도구 이름 · KooRemapper 판 |
| `inputs` | 덱 · 설치 정보 · 설정 파일 · 부품 앱 파일마다 `{role, name, sha256}`. 설치 정보는 묶음을 다시 압축해도 같은 `json_sha256` 도 적는다. 뒤 걸음은 앞 걸음의 줄을 지우지 않고 더한다 — 관문이 설치 정보의 지문을 여기서 찾는다 |
| `materials[]` | `mid`, 카드 지문 `card_sha256`(주석 · 빈칸 · 카드 뒤에 덧붙은 글을 뺀 지문), 쓴 법칙(`modulus_MPa` 또는 곡선 지문), `verified` |
| `parts[]` | `pid`, `part_uid`(모르면 null), `method`(`stress` · `refgeom`), 요소 수, 자유 두께 · 누른 두께 · 풀린 두께(중앙값), 압력(최소 · 중앙 · 최대), 넓이, 법선 힘 |
| `mesh` | 초기응력을 가진 요소의 연결과 좌표 지문. 메시가 바뀌면 관문이 잡는다. 좌표를 몇 mm 까지 반올림해 견줬는지 `rounding_mm` 에 적는다. 셈하는 글은 요소 번호 차례의 `E eid n1 …` 줄과 절점 번호 차례의 `N nid x y z` 줄(좌표는 1e-6 mm 로 나눠 반올림한 정수)이고, `parts[]` 에 있고 초기응력이나 기준 형상을 가진 요소만 든다 |
| `outputs` | 낸 파일마다 `{name, sha256, lines_sha256}`. `lines_sha256` 은 줄 끝을 뺀 글의 지문이다 |
| `counts` | `written` · `in_deck` · `read_by_solver`(모르면 null) |
| `assumptions[]` | `{field, used, why, effect}` |
| `judge` | 이완 판정(`relaxjudge` 의 결과). 풀지 않았으면 null |
| `history[]` | 앞 걸음마다 그 도구(`made_by`)와 그때의 산출(`outputs`). `relaxjudge` · `statetransfer` 가 더한다 |

## 6. 관문이 막는 것
초기응력 요소 수가 이력과 다름(파일이 빠짐) · 재료 카드 지문이 다름 · 메시 지문이 다름 · 설치 정보의 지문이 다름(`stale`) · 같은 요소에 응력이 두 번 · 한 요소에 응력과 기준 형상이 함께 · 적분점 수와 요소 정식이 안 맞음 · 가정이 있는데 이력에 없음.

경고만 하고 막지 않는 것 — 요소 수가 같은데 초기응력 파일의 글이 다름(값을 손으로 고쳤을 수 있다) · `*INITIAL_STRESS_SOLID_SET` 으로 적힌 응력 · 이완 판정을 통과한 기록이 없는 상태를 옮긴 덱.

관문이 잡지 못하는 것 — 재질이 가리키는 `*DEFINE_CURVE` 의 점만 바뀐 경우. 재료 곡선을 고쳤으면 `pressmap` 부터 다시 한다.

## 7. 파일이 오가는 길
이미 있는 길만 쓴다. 부품 앱 → DynaForge 는 게이트웨이 `forge_deck_to_dynaforge`, StepForge → DynaForge 는 `artifact_to_dynaforge_session`. 새 길을 만들지 않는다.
