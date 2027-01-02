# 2027-01-02 — 설계 연구에서 조심할 것 둘(전처리 이미지 v147과 그 앞)

> 받을 것도 설치할 것도 없다. **설계 연구를 한 번도 돌리지 않았으면 Q1에 「없음」으로 답하고 끝낸다.**
> 설계 연구는 `KooChainRun study`로 후보를 여럿 풀어 기준에 맞는 것을 고르는 일이다. 전각도 낙하 해석 자체와 그 리포트는 해당하지 않는다.

하나는 「통과」가 틀릴 수 있다는 것이고, 하나는 연구가 중간에 멈출 수 있다는 것이다(끝의 절).

## 「통과」가 틀릴 수 있다

후보 하나를 여러 각도로 풀었는데 그중 몇 개의 후처리가 실패하면, 연구는 남은 각도의 값만으로 기준을 판정한다. 빠진 각도가 있다는 말은 하지 않는다. 그래서 가장 나쁜 각도가 빠진 후보가 「통과」로 나올 수 있다.
안전율, 응력, 변형률처럼 각도 가운데 가장 나쁜 값을 쓰는 지표가 모두 그렇다. pyKooCAE가 각도 넷 가운데 셋이 빠진 경우를 만들어 확인했다. 고친 판은 아직 없다.

## 물음

| 번호 | 받는 곳 | 무엇 | 돌려받을 것 |
|---|---|---|---|
| Q1 | 해석하는 사람 | 설계 연구를 돌린 적이 있는지 | 없음 · 있음이면 연구의 수 |
| Q2 | 해석하는 사람 | 있으면 아래 명령을 연구 폴더마다 돌린 결과 | 끝의 「빠진 것이 있는 평가」 수 |

## 확인하는 법 — 읽기만 한다

연구 폴더(`study.json`이 있는 곳)를 하나씩 넣는다.

```bash
python3 - <연구 폴더> <<'PY'
import json, os, sys
bad = n = 0
for line in open(os.path.join(sys.argv[1], "evaluations.jsonl"), encoding="utf-8"):
    row = json.loads(line) if line.strip() else {}
    ev = row.get("evaluation") or {}
    if row.get("kind") != "eval" or ev.get("status") != "done":
        continue
    runs = [r.get("ref") or "" for r in ev.get("runs") or []]
    if runs and not any(os.path.isabs(r) for r in runs):
        continue   # DynaForge 작업으로 푼 평가 — 이 결함과 상관없다
    lost = [r for r in runs if not os.path.isfile(os.path.join(r, "Output", "report", "report.brief.json"))]
    n += 1
    bad += bool(lost)
    if lost:
        print(f"후보 {ev.get('candidate')}: 각도 {len(runs)}개 가운데 {len(lost)}개의 후처리 결과가 없다")
print(f"끝난 평가 {n}개 가운데 빠진 것이 있는 평가 {bad}개")
PY
```

- 빠진 것이 있는 후보는 「통과」로 보지 않는다. 그 각도의 후처리를 다시 한 뒤 값을 직접 견준다.
- 결과 폴더를 이미 지웠으면 모두 「없다」로 나온다. 그때는 판정할 수 없다고 답한다.
- **0개라고 나와도 다 잡은 것은 아니다.** 파일은 있는데 그 파트의 값만 빈 경우는 이 명령으로 알 수 없다. 기준에 쓴 파트의 값이 각도마다 있는지는 `report.brief.json`에서 본다.

## 하나 더 — 변수의 경계를 긴 소수로 적으면 연구가 멈춘다

연구는 값을 유효숫자 6자리로 자른 뒤 경계와 견준다. 경계가 `9.424777961`처럼 더 길면 그 경계 값 자체를 「경계 밖」이라며 거절한다. 가장 좋은 값이 경계에 있으면 최적화 방식 `bo`가 여기서 멈추고, 다시 불러도 같은 자리에서 멈춘다. 격자 표본(`grid`)은 처음부터 거절된다. 틀린 값이 나가지는 않는다.

개발 쪽에서 가짜 평가로 돌려 확인했다. 긴 경계로는 `bo` 연구 12번이 모두 첫 표본 뒤에 멈췄고, 6자리로 줄인 경계로는 모두 끝까지 돌았다.

- **새 연구는 경계를 안쪽으로 접어 6자리로 적는다.** 아래 경계는 올리고 위 경계는 내린다. `[1.8518517, 9.424777961]`이면 `[1.85186, 9.42477]`이다. StepForge의 `hotspot_proposals`가 준 변수도 긴 소수일 수 있으니 보고 줄인다.
- **이미 만든 연구의 경계는 고칠 수 없다.** 폴더를 새로 만들어 줄인 경계로 다시 시작한다.
- 오류에 「경계 [..] 밖이다」가 나오고 그 값이 경계와 같아 보이면 이것이다.

아래는 연구 폴더의 경계를 보고 줄일 것을 말한다. 읽기만 한다.

```bash
python3 - <연구 폴더> <<'PY'
import json, os, sys
study = json.load(open(os.path.join(sys.argv[1], "study.json"), encoding="utf-8"))["study"]
long = [v["name"] for v in study["variables"] if not v.get("integer")
        and any(float("%.6g" % b) != b for b in v.get("bounds") or [])]
print("줄일 변수: " + (", ".join(long) or "없음"))
PY
```
