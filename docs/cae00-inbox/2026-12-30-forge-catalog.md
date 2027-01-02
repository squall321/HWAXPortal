# 포지 네 종의 포털 연결 확인

포털 백엔드와 화면을 같은 판으로 반영한다. 이 변경은 기존 사용자에게 권한을 부여하거나 독립 서버를 자동으로 실행하지 않는다. 앱을 표시할 수 있는지와 실행할 수 있는지를 구분한다.

| 이름 | 열리는 곳 | 확인 조건 |
|---|---|---|
| LayoutForge | `/housingforge/?layout=1` | HousingForge의 프록시 경로와 StepForge 권한이 필요하다. 같은 계정으로 기구 설계와 배치 화면을 오간다. |
| DocForge | `/?docforge=1` | 업로드·DocForge·Report Archive 권한이 모두 필요하다. 포털에서 지원하는 문서를 고른 후 정밀 변환을 확인한다. 게이트웨이가 정밀 변환을 제시하지 않는 경우에는 일반 목적지 선택 화면을 유지한다. |
| SceneForge | `/sceneforge-view` | SceneForge 권한으로 PC의 C-11 결과 폴더를 연다. `render_result.json`과 같은 폴더의 영상·이미지를 로컬에서 검증한다. 이 화면은 렌더링을 요청하지 않는다. |
| HumanForge | `/humanforge/` | 별도의 HumanForge 권한을 사용한다. 인증 진입점이 연결되기 전에는 준비 중으로 표시한다. |

## 배포 확인

1. HousingForge가 보이지 않으면 포털 저장소에서 `backend/.venv/bin/python -B infra/scripts/check-housingforge.py`로 설치판과 직접 응답, 포털 경유 응답, 경로, 타일, 권한표를 대조한다. 성공은 사용자별 권한이나 외부 HTTPS 경로까지 보증하지 않는다. StepForge 허가 계정과 비허가 계정으로 목록을 대조한다.
2. HumanForge는 해당 저장소의 포털용 설명에 따라 빌드하고 `portal:app`을 루프백 전용으로 띄운다. `/api/health`의 서비스 이름과 미인증 `/api/example` 거부를 확인한 후에만 `backend/config/routes.local.env`에 예를 들어 `humanforge=http://127.0.0.1:18761/`을 추가한다. 개인용 `server:app`은 연결하지 않는다.
3. 기존 포털 배포 절차로 프록시와 카탈로그를 함께 갱신한다. 요청 시 계정의 개별 권한으로 타일이 제한되는지, HumanForge에서 견본과 선택한 STEP의 단면이 열리는지 대조한다. 무권한자는 주소를 직접 열어도 자료를 받을 수 없어야 한다.
4. 장애 시 추가한 HumanForge 경로만 제거하고 기존 프록시 설정을 복원한다. 네 타일의 변경을 되돌릴 때는 포털 백엔드와 화면을 함께 직전 판으로 복원한다. 개인 설계나 대화는 삭제하지 않는다.
