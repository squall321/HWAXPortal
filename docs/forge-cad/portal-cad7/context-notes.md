# 포털 개발 판단 기록

2027-01-01 UTC. 요청은 기존 codex/forge-catalog-1230의 17dc674d에서 포털 구간만 검증하는 것이다. 인증된 사용자와 앱 권한을 확인하는 단계와 StepForge의 과제별 판정은 다르다. 포털에서 과제 권한을 임의로 정하거나 게이트웨이의 서명을 재구현하지 않는다. 운영·실자료·외부망·푸시·배포는 사용하지 않는다. 사용자별 토큰의 값은 기록하지 않는다.

## 2027-01-01 해석 모델 인계

사용자 요청으로 신규 인증 작업은 계획 단계에서 보류했다. 아래는 17dc674d의 코드와 기존 기록을 대조한 결과다. 운영 환경의 활성화 상태와 새 전송 성공 여부는 확인하지 않았다.

- [포털 중계](../../../backend/app/catalog/link.py)는 앱의 요청을 게이트웨이로 전달한다. 파일 전송 도구는 별도다. [단일 전송](../../forge-transfer/PLAN.md)은 STEP을 StepForge 과제로, LS-DYNA 덱을 DynaForge 세션으로 보낸다. 과제나 세션 ID와 실제 입력 파일을 함께 확인한다. [기존 시험 기록](../../forge-transfer/checklist.md)에는 각 다섯 건이 있고, 앱에서 내려받을 때는 시연 계정을 썼다.
- [규격 3.1절과 4.1절](../contract.md)은 StepForge 상세 등록의 새 건 201, 동일 건 200과 묶음 재조회를 정의한다. ZIP 속 setdetail.json 원본 바이트와 각 파일의 SHA-256을 대조한다. 상세 등록만으로 선택한 부품의 해석 덱 반영을 판정할 수 없다.
- [규격 7절](../contract.md)의 step_forge_set_to_dynaforge는 setconfig/1과 활성 자리의 묶음을 전달한다. 선택한 자리별로 세션의 주 덱과 포함 파일, setdeck/1 기록의 구성·개정·지문·교체 파트를 대조한다. cad_only와 refit은 그 자리의 메시가 유지된 경우다. choice_needed는 선택 대기, bundle_mismatch는 거절이다. 모두 끄면 원본과 같고 기록 파일이 없다. [기존 확인표](../checklist.md)에 실제 구성의 전체 연동은 남아 있다.
- [개정 이월](../../../backend/app/autopipe/revision.py)의 기본값은 off다. W1은 DynaForge에서 StepForge로 덱을 등록하며 성공 응답의 deck_id가 있어야 registered 또는 reused로 기록한다. W2는 StepForge에서 DynaForge로 이월 계획을 보낸 뒤 파생 세션 계보로 적용을 확인한다. applying은 처리 중이고 derived_draft는 검토가 남은 초안이다. derived는 적용 완료이며 해석 실행 결과는 별도로 확인한다.
