# PartManager 첫 설치 후 운영 확인

| 번호 | 받는 곳 | 확인할 것 | 돌려받을 것 |
|---|---|---|---|
| Q1 | 운영 담당 | 포털 경로와 TF 응답 | 두 상태와 타일 확인 결과 |

## Q1. 포털과 PartManager가 연결됐는가

첫 설치 전에는 설정이 없는 앱을 일괄 업데이트에서 건너뛴다. [최초 설치와 운영 안내](../partmanager/server-setup.md)를 참고한다.
아래는 설치된 서버에서 포털 저장소 루트 기준으로 읽기만 하는 확인 명령이다.

```bash
../PartManager/deploy/hwax/status.sh
curl --noproxy '*' -fsS http://127.0.0.1:8088/partmanager/api/health
curl --noproxy '*' -fsS http://127.0.0.1:8088/partmanager/tf/api/health
```

첫 응답의 `tf` 는 `true`, 둘째의 `app` 은 `crossaxtf` 여야 한다. 허용된 계정에서 타일로 홈과 TF가 열리는지도 확인한다.
결과만 전한다. 계정이나 비밀값은 답에 넣지 않는다.
