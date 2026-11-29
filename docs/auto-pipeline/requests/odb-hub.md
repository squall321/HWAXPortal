# ODB 허브 요청 — 자동 파이프라인 열충격 입력(2026-11-27)

> ODB 허브는 cae00 전용이라 dev 세션이 없다 — 사람이 운영 쪽에 보낸다. 정본 계약 [../contract.md](../contract.md) v1.1.

열충격 해석(ThermalShock)의 입력은 ODB 허브의 `get_part_detail` · `get_interposer_result` 응답이다. 자동 파이프라인이 과제 · 차수마다 이 입력을 사람
없이 얻으려면 아래 가운데 하나가 필요하다(ThermalShock 요청 TS-AP4 와 함께 정한다).

- **OH-AP1 원천** — 새 보드(ODB++)가 들어오면 계약 §1 `auto_changes` 로 알린다(`subject` 의 허브 key · 개발 단계 · 입력 sha256).
- **OH-AP2 추출 단계** — 계약 §2 의 다섯으로 「열충격 입력 추출」을 해석 단계처럼 갖춘다(`sync: true`). 포털이 그 결과를 `upstream` 으로 ThermalShock 에
  넘긴다. 포털은 앞 단계 봉투를 판독한 꼴로 넘겨 `artifacts` 는 `{kind, location}` 글만 남는다 — 그래서 **수치는 결과 봉투의 `metrics[{name, unit, value}]`
  에 아래 이름 · 단위로** 싣는다(ThermalShock `925c6b2` 가 읽는 꼴 — 정본은 ThermalShockMCP README 「앞 단계(ODB 추출)가 실을 꼴」, 11-29).

  | name | unit | 뜻 |
  |---|---|---|
  | `ap_cx` · `ap_cy` · `pkg_cx` · `pkg_cy` | `mm` | AP · PKG 부품 원점(같은 보드 파일의 좌표계) |
  | `pkg_x` · `pkg_y` | `mm` | PKG 크기(보드 X/Y) — 회전 ±90° 비정사각처럼 못 읽으면 싣지 않는다(사람 값으로 간다) |
  | `ap_x` · `ap_y` | `mm` | AP 크기(선택) |
  | `pad_size` | `um` | PKG 핀 원형 패드 지름 |
  | `interposer_count` | `개` | 인터포저 수 — 0 보다 크면 board_type INT |

  읽는 규칙(회전 · 패드 심볼 · 인터포저)은 ThermalShock `sed_sample_from_odb` 와 같게 ODB 쪽이 적용한다. 단위가 다르면 ThermalShock 은 바꿔 짐작하지 않고
  그 칸을 `missing: input` 으로 돌린다. 볼 크기 · 패키지 종류는 ODB 에 없어 늘 사람 값이다(ThermalShock 이 과제 · 차수마다 보관 — AP-D9).
  v1 은 과제 · 차수마다 AP · PKG 한 쌍이다(PKG 가 여럿이면 쌍 id 를 열쇠에 더해야 한다 — 그때 다시 정한다).
- 서비스 신원 — ODB 허브는 서비스 토큰을 쓴다(10-31 정리 B6). 허용 목록 이름은 운영 박스의 백엔드 키 기준 `<키>:auto_*`.
