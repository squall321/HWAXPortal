# PartManager 포털 편입

파트 과제·회의·TF 관리를 포털 타일에서 바로 열고, 운영 서버에서는 포털과 함께 업데이트한다.

1. 타일과 권한을 등록한다. 별도 시험용 계정으로 타일 노출과 진입 토큰을 확인한다.
2. nginx 에서 `/partmanager/` 접두를 뗀다. 본 화면과 TF 화면, API 가 같은 서버에 닿게 한다.
3. dev 의 빌드와 cae00 의 설치·업데이트를 PartManager 배포 스크립트에 연결한다. 공용 서버에 반영하기 전에 격리된 환경에서 검증한다.

[체크리스트](checklist.md) · [결정 기록](context-notes.md) · [설치와 확인](server-setup.md)
