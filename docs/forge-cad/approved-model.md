# 승인한 CAD 개정의 해석 모델을 DynaForge로 나르는 길

판 **0.8 초안**(2027-01-02. 0.2에서 DynaForge의 답으로 받는 주소와 서명을, 0.3에서 StepForge의 답으로 읽는 주소와 보관하는 표를 고침. 0.4에서 승인한 모델의 목록 도구와 서명의 수명을 정함. 0.5에서 승인 원장을 부품 앱이 갖고 결과만 StepForge로 보내기로 하고, 받는 주소 둘을 정함. 0.6에서 개정을 받는 주소의 칸과 답, 거절의 이름을 StepForge가 지은 대로 적음. 0.7에서 DynaForge가 지은 크기 한도와 세션을 지웠을 때의 동작을 적음. 0.8에서 읽는 주소가 거절하는 까닭을 바로잡고, 개정의 앞뒤를 정하는 규칙과 어긋난 물성의 처리를 적음). HousingForge 같은 부품 앱에서 CAD를 고쳐 승인하면 StepForge 원장에 새 개정이 생기고, 그 개정에서 해석 모델(`model.json`, `model.k`)을 뽑는다. 이 문서는 그 두 파일을 DynaForge 세션에 넣는 길만 정한다. 부품의 상세를 세트에 켜고 끄는 일은 [contract.md](contract.md)이고 이것과 따로다.

**세트 전체의 낙하 덱은 이 길이 아니다.** 여기서 나르는 것은 고른 부품과 이웃만 담은 모델이다. 세트 덱은 이미 있는 개정 이월(`docs/cad-revision-loop/contract.md` 5절)이 만든다. 승인한 개정이 StepForge 과제의 새 개정이 되면 이월이 저절로 걸리고, DynaForge가 바뀐 파트만 다시 나눈 새 세션을 짓는다. 지금 비어 있는 것은 그 앞의 한 걸음, 곧 승인 원장의 개정을 과제의 새 개정으로 올리는 일이다. 이것을 먼저 짓고 이 문서의 길은 그다음이다.

받는 쪽(DynaForge `receipt-0102`)과 나르는 쪽(게이트웨이 · 에이전트 서버 가지 `feat/approved-model-0102`)은 지었고 게시하지 않았다. StepForge의 읽는 주소와 목록 도구는 가지 `feat-0102-models`에서 짓는 중이다.

## 정한 것

1. **게이트웨이가 나른다.** 앱끼리 직접 부르지 않는다. 앱 사이 파일은 허브가 옮긴다는 결정(`docs/cad-revision-loop` RL-D2)과 `step_forge_set_to_dynaforge`가 이미 이 꼴이다.
2. **부르는 사람의 자격으로 한다.** StepForge에서 그 개정을 읽을 수 없거나 DynaForge 세션에 쓸 수 없으면 거기서 거절된다.
3. **견줄 기준은 StepForge 원장에서 따로 읽는다.** DynaForge는 받은 덱이 승인한 개정의 것인지 부품마다 대조한다. 그 기준값을 `model.json`에서 다시 꺼내면 대조가 아니므로, 원장이 내준 값을 나른다. 사람이나 모델이 적어 넣는 칸으로 두지 않는다.
4. **한 승인에 세션 하나.** 이 전달만 쓰는 비공개 세션을 만들고 다른 파일을 섞지 않는다. 같은 승인을 다시 부르면 앞의 세션을 돌려준다.
5. **웹 챗에서는 늘 확인 카드를 거친다.**

## StepForge가 내줄 것(읽기)

### 부품 앱이 StepForge로 보내는 것(쓰기)

검토와 승인의 원장은 HousingForge와 DropForge가 각자 갖는다(PackageForge는 세트 전체를 승인하는 단계가 없어 이 길을 쓰지 않는다). StepForge 서버는 그 파일을 읽지 못하고, 두 앱은 StepForge의 과제에 손대지 못한다. 그래서 사람이 고른 결과만 StepForge로 보낸다(FC-59). 포털 중계를 지나 부른 사람의 단언으로 들어간다.

| 주소 | 보내는 것 | StepForge가 하는 일 |
|---|---|---|
| `POST /api/projects/{앞 판 과제}/cad-revisions` | 승인하고 고른 세트 STEP, 앞 판 STEP의 지문, 개정 이름 | 과제의 새 개정을 만든다. 과제를 만드는 일은 잡으로 돌리고 바로 답한다 |
| `POST /api/cad-reviews/{review_id}/models` | `model.json`, `model.k`, 부품마다의 `target` | 반출을 승인한 모델로 보관한다 |

- **앱이 적은 값을 그대로 믿지 않는다.** `source_sha256`은 받은 STEP의 지문과 같아야 하고, `part_sha256`과 `placement`는 받은 STEP에서 다시 내어 견준다. DynaForge의 「원장과 대조함」 표시가 이 값에 기댄다.
- 개정이 먼저, 모델이 다음이다. 아직 과제로 올라가지 않은 개정의 모델은 `revision_required`로 거절한다.
- 현재판인지는 StepForge의 과제 계보로 정한다. 앞 판이 이미 다른 개정으로 바뀌었으면 `stale_revision`으로 거절하고 덮지 않는다.
- 앞 판 과제에 사람이 정한 개정(과제코드와 개정 이름)이 없으면 `revision_undecided`로 거절한다. StepForge에서 앞 판의 개정을 먼저 정해야 한다.
- 같은 것을 다시 보내면 앞의 것을 돌려준다. 개정은 앞 판 과제와 STEP 지문으로, 모델은 `approved_sha256`으로 찾는다.
- 물성 연결은 StepForge가 다시 낼 수 없다. 보낸 앱, 사람, 시각을 함께 적어 앱이 말한 값임을 남긴다.
- 파일 하나는 512 MB까지다(추천값. StepForge가 정한다).

#### 개정 올리기의 칸과 답(StepForge가 지은 대로, 게시 전)

`POST /api/projects/{앞 판 과제}/cad-revisions`는 멀티파트다.

| 칸 | 뜻 |
|---|---|
| `file` | 승인한 **세트** STEP 전체. 512 MB까지 |
| `previous_sha256` | 그 STEP이 대신할, 앞 판 과제에 든 STEP의 지문 |
| `rev_label` | 새 개정의 이름. 사람이 정한다 |
| `app` | 보낸 앱의 이름 |
| `review_id`, `note` | 없어도 된다 |

올린 사람은 칸으로 받지 않고 단언에서 읽는다. 상태는 `GET /api/projects/{앞 판 과제}/cad-revisions?sha256=<보낸 STEP의 지문>`으로 본다.

- **답은 둘이 같다.** `state`, `sha256`, `previous_project_id`, `step_project_id`, `name`, `rev_label`, `job_id`, `error`, `detail`이고 늘 모두 있다. HTTP 상태는 이미 있는 개정이면 200, 새로 걸었거나 짓는 중이면 202다.
- `state`는 `none`, `building`, `built`, `failed`다. `built`면 `step_project_id`가 새 과제의 번호다. 그 과제를 읽는 일과 이월은 그 뒤에 이어서 돈다.
- `failed`면 `error`가 까닭의 이름이고 `detail`이 화면에 그대로 보일 한 줄이다. 같은 POST를 다시 보내면 다시 짓는다.
- **거절**은 `{"error": 이름, "detail": 한 줄}`이다. 400은 `invalid_request`, `invalid_step`. 413은 `too_large`. 409는 `revision_undecided`, `not_parsed`, `step_file_mismatch`, `unchanged`, `stale_revision`, `label_taken`. 잡이 돌다 `failed`로 남기는 이름은 `invalid_step`(받은 STEP을 세트로 읽지 못함), `parts_differ`, `file_missing`, `canceled`, `interrupted`, `build_failed`이고, 그사이 사정이 바뀌면 409의 이름도 여기에 나온다. 사람의 단언이 없으면 401, 서비스 단언이면 403이다.
- **새 개정은 초안으로 선다.** 현재판으로 삼는 것은 StepForge에서 사람이 정한다. 자동 이월은 초안에도 걸린다.
- **개정의 앞뒤.** 현재판이 다른 줄기에 있으면 올릴 때 `stale_revision`으로 거절한다. 사람이 지난 것으로 돌린 초안은 이어진 개정으로 세지 않는다. 가운데 초안 과제를 지워도 그 뒤의 개정은 그대로 현재 것으로 본다.
- **부품 하나의 STEP은 받지 않는다**(`parts_differ`). 세트 전체여야 하고 부품의 경로와 자리가 앞 판과 같아야 한다.
- 원장 라이브러리에는 보낼 값을 모으는 `Receiver.raise_input(actor, project_id)`와, `built` 뒤에 새 과제 번호를 적는 `Receiver.record_step_project(actor, project_id, revision_id, step_project_id)`가 생긴다. 적고 나면 `revision()`의 답에 `step_project_id`가 나온다.

### 먼저 필요한 것 — 반출을 승인한 모델의 표

지금의 원장에는 모델도 반출 승인도 남지 않는다. 뽑는 함수는 바이트를 돌려주고, 내보내는 함수는 부른 쪽의 폴더에 쓴다. 그래서 명세를 승인할 때 두 파일과 그 지문, 승인한 사람, 시각, 부품 번호마다의 `target`을 함께 남기는 표가 먼저다.

### 주소

한 승인 개정에서 요소 크기, 종류, 부품, 물성을 바꿔 모델을 여러 번 뽑을 수 있다. `review_id`만으로는 모델이 정해지지 않으므로 주소에 명세 지문을 함께 쓴다.

| 주소 | 주는 것 |
|---|---|
| `GET /api/cad-reviews/{review_id}/models/{approved_sha256}/receipt` | 아래 JSON |
| `GET /api/cad-reviews/{review_id}/models/{approved_sha256}/model.json` | 명세의 바이트 그대로 |
| `GET /api/cad-reviews/{review_id}/models/{approved_sha256}/model.k` | 덱의 바이트 그대로 |

```jsonc
{
  "schema": "cadreceipt/1",
  "review_id": "…",
  "project_id": "…", "revision_id": "…",
  "approved_sha256": "…",          // 반출을 승인한 model.json의 지문
  "deck_sha256": "…",
  "targets": {"1": {…}, "2": {…}}  // 부품 번호마다의 target
}
```

- **읽을 수 있는 사람은 그 과제를 읽을 수 있는 사람이다.** 승인과 선택은 전처럼 승인한 본인만 한다. StepForge에 들어온 사람은 모든 과제를 본다는 결정(FC-32)을 따른다.
- `targets`의 번호는 명세에서, 값은 원장에서 온다. 원장은 부품 경로만 알고 덱의 번호는 모른다. 명세의 번호와 경로 짝을 쓰되, 견줄 값은 원장이 새 개정에서 낸 것을 그대로 싣는다. 열쇠는 JSON이라 글자이고, DynaForge가 정수로 바꿔 읽는다.
- 그 개정이 지난 것이면 셋 다 `stale_revision`으로 거절한다. 다른 개정이 이미 이어졌거나 현재판이 다른 줄기에 있는 때다. 올린 초안의 모델은 현재판이 그 앞 판이면 내준다. 그래서 영수증에 현재판인지 적는 칸은 두지 않는다.
- 물성 연결이 바뀌었는지는 StepForge가 알 수 없다. 그 기록은 부품 앱의 장부에 있다. 부품 앱이 `hand_over`로 넘기기 전에 거절하고, 물성을 바꾼 모델은 명세의 지문이 달라 새로 승인해 보낸다.
- 반출을 승인하지 않은 지문이면 `approval_required`로 거절한다.

### 부품 앱의 장부가 물성을 다시 읽다 실패했을 때(FC-60)

| 무슨 일 | 장부 | 앞 연결로 만든 모델 |
|---|---|---|
| MatNexus가 답하지 않음, 취소, 온도가 범위 밖 | 그대로 | 나간다 |
| 새 리비전이 나왔는데 확인 전이거나 항목이 빠짐 | 그대로 | 나간다. 앞 연결은 앞 리비전에 고정되어 있다 |
| **고정한 그 리비전의 내용이 달라짐**(적용한 값이 바뀌거나 사라지거나 확인이 취소됨) | 연결은 그대로 두고 「어긋남」을 따로 적음 | **막는다**(`material_disputed`). 다시 읽어 맞거나, 새 연결을 이으면 풀린다 |

### 목록 도구

MCP 읽기 도구 `list_approved_models(project_id="")`. 반출을 승인한 모델을 한 줄씩 낸다. 줄에는 `review_id`, `approved_sha256`, `project_id`, `revision_id`, 부품 이름, 승인한 시각, 지금 현재판인지가 있다. 게이트웨이 도구에 줄 두 값이 여기서 나온다. 게이트웨이는 이 도구가 보일 때만 나르는 도구를 목록에 낸다.

## DynaForge가 받을 것(쓰기)

`POST /api/v1/approved-models`. 본문은 multipart이고 칸은 `receipt`(위의 JSON), `model`(`model.json`), `deck`(`model.k`), 없어도 되는 `name`(새 세션의 이름)이다. 앞의 셋은 모두 파일 칸이다. `receipt`도 읽은 바이트를 그대로 보낸다. JSON을 다시 쓰면 지문과 서명이 달라진다. `receipt`는 1 MB, 명세는 32 MB, 덱은 512 MB까지다.

- 세션 번호를 주소에 두지 않는다. 세션을 만든 응답을 잃으면 다음 부름이 빈 세션을 또 만들기 때문이다. 부른 사람의 세션 가운데 승인 지문이 같은 것이 있으면 200으로 그 세션을, 없으면 비공개 세션을 만들어 201로 돌려준다.
- `app/modules/sessions/receipt.py`의 `receiver`를 지난다. 명세를 먼저, 덱을 나중에 저장한다.
- 거절은 `data.error`에 까닭의 이름을 싣는다. `cad_target_mismatch`, `material_mismatch`, `approval_mismatch`, `session_conflict`, `storage_mismatch`, `receipt_proof`(403), `bad_receipt`(422), `too_large`(413). 409로 거절할 때 `data.session_id`에 걸린 세션이 오면, 그 세션을 지운 뒤 같은 부름을 다시 하면 새로 받는다.
- 과제와 개정은 파일의 출처 칸에 남기고 세션의 `linked_cad`에는 적지 않는다. 적으면 허브의 서비스 계정이 비공개 세션의 파일을 읽을 수 있다.

### 원장에서 온 것인지 가르는 서명

위임 토큰은 누구인가만 말하고, 사람이 손으로 쓴 `receipt`도 같은 토큰으로 들어올 수 있다. 그래서 게이트웨이가 `receipt`에 서명한다.

- 머리는 `X-Heax-Receipt-Proof`, 값은 `v1.<exp>.<hmac>`, 키는 지금 쓰는 DynaForge 공유 비밀이다. 소속 증명(`_aff_proof`)과 같은 꼴이다. 수명은 15분이다. DynaForge가 덱을 다 받은 뒤에 보므로 소속 증명의 2분이면 큰 덱을 보내는 동안 지날 수 있다.
- 서명할 글은 `v1|receipt|<소문자 이메일>|<receipt 칸 바이트의 sha256>|<exp>`이다.
- 게이트웨이는 새 도구가 StepForge 원장에서 `receipt`를 직접 읽었을 때만 서명한다. REST 프록시는 사람이 실어 보낸 같은 이름의 머리를 지운다(`_NEVER_FORWARD`).
- 서명이 없으면 받되 「원장과 대조하지 않음」으로 남긴다. 서명이 있는데 틀리거나 지났으면 `receipt_proof`로 거절한다.
- 서명 없이 먼저 만든 세션에 같은 승인이 서명과 함께 오면, 저장된 두 파일을 서명된 `targets`로 다시 대조한다. 맞으면 표시를 「원장과 대조함」으로 바꾸고, 다르면 거절하고 표시를 그대로 둔다. 반대로 서명된 세션에 서명 없는 부름이 와도 표시는 내려가지 않는다.

## 게이트웨이 도구

`step_forge_approved_model_to_dynaforge(review_id, model_sha256, session_name="")`. 명세와 덱을 흘려 나르고(메모리에 통째로 올리지 않는다) 두 지문을 받는 도중에 잰다. 하나라도 `receipt`와 다르면 DynaForge에 보내지 않는다. 덱이 크면 DynaForge의 검사가 몇 분 걸리므로, 시간이 넘으면 같은 부름을 다시 하라고 답한다. DynaForge에 받는 주소가 있는 판일 때만 목록에 나온다.

나르는 동안 원장이 바뀔 수 있다. DynaForge에 저장된 뒤 `receipt`를 한 번 더 읽어 처음과 같은지 본다. 거절되거나 다르면 세션은 지우지 않고, 「나르는 사이에 더 새로운 개정이 선택됐습니다」라고 세션 번호와 함께 알린다.

## 아직 정하지 않은 것

- 부품 앱 원장의 `project_id`와 StepForge의 과제 번호를 잇는 칸의 이름. `receipt`에 `step_project_id`를 더하는 안이 있다. DynaForge는 모르는 칸을 무시한다.
