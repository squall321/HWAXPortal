# 승인한 CAD 개정의 해석 모델을 DynaForge로 나르는 길

판 **0.2 초안**(2027-01-02, DynaForge의 답으로 받는 주소와 서명을 고침). HousingForge 같은 부품 앱에서 CAD를 고쳐 승인하면 StepForge 원장에 새 개정이 생기고, 그 개정에서 해석 모델(`model.json`, `model.k`)을 뽑는다. 이 문서는 그 두 파일을 DynaForge 세션에 넣는 길만 정한다. 부품의 상세를 세트에 켜고 끄는 일은 [contract.md](contract.md)이고 이것과 따로다.

아직 짓지 않았다. StepForge의 승인 원장이 공용 main에 들어간 뒤에 짓는다.

## 정한 것

1. **게이트웨이가 나른다.** 앱끼리 직접 부르지 않는다. 앱 사이 파일은 허브가 옮긴다는 결정(`docs/cad-revision-loop` RL-D2)과 `step_forge_set_to_dynaforge`가 이미 이 꼴이다.
2. **부르는 사람의 자격으로 한다.** StepForge에서 그 개정을 읽을 수 없거나 DynaForge 세션에 쓸 수 없으면 거기서 거절된다.
3. **견줄 기준은 StepForge 원장에서 따로 읽는다.** DynaForge는 받은 덱이 승인한 개정의 것인지 부품마다 대조한다. 그 기준값을 `model.json`에서 다시 꺼내면 대조가 아니므로, 원장이 내준 값을 나른다. 사람이나 모델이 적어 넣는 칸으로 두지 않는다.
4. **한 승인에 세션 하나.** 이 전달만 쓰는 비공개 세션을 만들고 다른 파일을 섞지 않는다. 같은 승인을 다시 부르면 앞의 세션을 돌려준다.
5. **웹 챗에서는 늘 확인 카드를 거친다.**

## StepForge가 내줄 것(읽기)

| 주소 | 주는 것 |
|---|---|
| `GET /api/cad-reviews/{review_id}/receipt` | 아래 JSON |
| `GET /api/cad-reviews/{review_id}/model/model.json` | 명세의 바이트 그대로 |
| `GET /api/cad-reviews/{review_id}/model/model.k` | 덱의 바이트 그대로 |

```jsonc
{
  "schema": "cadreceipt/1",
  "review_id": "…",
  "project_id": "…", "revision_id": "…",
  "approved_sha256": "…",          // 반출을 승인한 model.json의 지문
  "deck_sha256": "…",
  "is_current": true,              // 지금도 현재판인가
  "targets": {"1": {…}, "2": {…}}  // 부품 번호마다 원장이 발급한 target 그대로
}
```

- 반출을 승인하기 전이면 셋 다 거절한다. 까닭은 지금 코드의 이름(`approval_required`)을 쓴다.
- `targets`의 값은 `Receiver.source`가 새 개정에서 낸 것이다. 열쇠는 JSON이라 글자이고, DynaForge가 정수로 바꿔 읽는다.
- 물성 연결이 그 뒤에 바뀌었으면(`matnexus.check_current`) 여기서 거절한다. 나른 뒤에는 DynaForge가 원장을 볼 수 없다.

## DynaForge가 받을 것(쓰기)

`POST /api/v1/approved-models`. 본문은 multipart이고 칸은 `receipt`(위의 JSON), `model`(`model.json`), `deck`(`model.k`), 없어도 되는 `name`(새 세션의 이름)이다.

- 세션 번호를 주소에 두지 않는다. 세션을 만든 응답을 잃으면 다음 부름이 빈 세션을 또 만들기 때문이다. 부른 사람의 세션 가운데 승인 지문이 같은 것이 있으면 200으로 그 세션을, 없으면 비공개 세션을 만들어 201로 돌려준다.
- `app/modules/sessions/receipt.py`의 `receiver`를 지난다. 명세를 먼저, 덱을 나중에 저장한다.
- 거절은 `data.error`에 까닭의 이름을 싣는다. `cad_target_mismatch`, `material_mismatch`, `approval_mismatch`, `session_conflict`, `storage_mismatch`, `stale_revision`(409, `is_current`가 거짓), `receipt_proof`(403), `bad_receipt`(422), `too_large`(413, 파일 하나 512 MB).
- 과제와 개정은 파일의 출처 칸에 남기고 세션의 `linked_cad`에는 적지 않는다. 적으면 허브의 서비스 계정이 비공개 세션의 파일을 읽을 수 있다.

### 원장에서 온 것인지 가르는 서명

위임 토큰은 누구인가만 말하고, 사람이 손으로 쓴 `receipt`도 같은 토큰으로 들어올 수 있다. 그래서 게이트웨이가 `receipt`에 서명한다.

- 머리는 `X-Heax-Receipt-Proof`, 값은 `v1.<exp>.<hmac>`, 키는 지금 쓰는 DynaForge 공유 비밀이다. 소속 증명(`_aff_proof`)과 같은 꼴이고 수명도 같다.
- 서명할 글은 `v1|receipt|<소문자 이메일>|<receipt 칸 바이트의 sha256>|<exp>`이다.
- 게이트웨이는 새 도구가 StepForge 원장에서 `receipt`를 직접 읽었을 때만 서명한다. REST 프록시는 사람이 실어 보낸 같은 이름의 머리를 지운다(`_NEVER_FORWARD`).
- 서명이 없으면 받되 「원장과 대조하지 않음」으로 남긴다. 서명이 있는데 틀리거나 지났으면 `receipt_proof`로 거절한다.
- 서명 없이 먼저 만든 세션에 같은 승인이 서명과 함께 오면, 저장된 두 파일을 서명된 `targets`로 다시 대조한다. 맞으면 표시를 「원장과 대조함」으로 바꾸고, 다르면 거절하고 표시를 그대로 둔다. 반대로 서명된 세션에 서명 없는 부름이 와도 표시는 내려가지 않는다.

## 게이트웨이 도구

`step_forge_approved_model_to_dynaforge(review_id, session_name="")`. 명세와 덱을 흘려 나르고(메모리에 통째로 올리지 않는다) 두 지문을 받는 도중에 잰다. 하나라도 `receipt`와 다르거나 현재판이 아니면 DynaForge에 보내지 않는다. 덱이 크면 DynaForge의 검사가 몇 분 걸리므로, 시간이 넘으면 같은 부름을 다시 하라고 답한다. DynaForge에 받는 주소가 있는 판일 때만 목록에 나온다.

## 아직 정하지 않은 것

- StepForge의 승인 원장이 어느 저장소로 main에 들어가는지. 지금은 격리 사본의 비공개 SQLite다. 경로 이름은 StepForge가 바꿔도 된다.
- 원장의 `project_id`가 StepForge main의 과제 번호와 같은지.
