# update-all 3.5g — 공용 GLM 관문(에이전트 서버 LLM_GATE, docs/token-saving TS-18)이 off 면 ○ 로 남기고 env 킷에 주석 손잡이가 있는지 실물 스크립트로
"""스위치는 기본 off 이고 켜는 것은 사람이다 — 에이전트 서버 .env 의 LLM_GATE(off · shadow · on). update-all 은 고쳐 쓰지 않고 off 일 때만 ○ 를 남긴다
(즉시 + 끝 요약 — 안 켠 기능도 로그에). 그 구획을 임시 박스에서 **실제로 돌린다**(실물 .env 는 읽지 않는다)."""
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
UA = (ROOT / "infra/scripts/update-all.sh").read_text(encoding="utf-8")
KIT = (ROOT / "infra/env-kits/agent-server.env").read_text(encoding="utf-8")
LEDGER_LIB = ROOT / "infra/scripts/lib/skip-ledger.sh"
NAME = "공용 GLM 관문(LLM_GATE — 역할별 한도 · 우선순위)"


def _fn(name: str) -> str:
    m = re.search(rf"(?ms)^{name}\(\) \{{[^\n]*\n.*?^\}}\n", UA)
    assert m, name
    return m.group(0)


def _block() -> str:
    i = UA.index("# ── 3.5g) 공용 GLM 관문")
    return UA[i:UA.index("# ── 3.5i) 상호작용 기록", i)]


def _run(tmp_path: Path, agent: str | None, *, agent_env: bool = True) -> tuple[str, list[str]]:
    a = tmp_path / "agent.env"
    if agent is not None:
        a.write_text(agent, encoding="utf-8")
    led = tmp_path / "ledger"
    led.write_text("")
    script = (f"set -uo pipefail\n{_fn('_envfile_value')}. '{LEDGER_LIB}'\nHWAX_SKIP_LEDGER='{led}'\n"
              f"AGENT_ENV='{a if agent_env else ''}'\n{_block()}\necho '-- 요약'\nhwax_skip_summary\n")
    r = subprocess.run(["bash", "-c", script], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout, [ln.split("\t")[0] for ln in led.read_text(encoding="utf-8").splitlines()]


@pytest.mark.parametrize("agent", ["VLLM_BASE_URL=http://x/v1\n", "LLM_GATE=off\n", "LLM_GATE=always\n", "LLM_GATE=\n", None])
def test_off_거나_모르는_값이면_안_켠_줄로_남긴다(tmp_path, agent):
    out, led = _run(tmp_path, agent)
    assert led == [NAME]
    head, summary = out.split("-- 요약")
    assert NAME in head and NAME in summary, "즉시 한 줄 + 끝 요약에 다시"
    assert "켜려면:" in head and "LLM_GATE=shadow" in head and "TS-18" in head


@pytest.mark.parametrize("line", ["LLM_GATE=shadow", "LLM_GATE=on", 'export LLM_GATE="On"   # 켬', "LLM_GATE=off\nLLM_GATE=SHADOW"])
def test_shadow_나_on_이면_말하지_않는다(tmp_path, line):
    out, led = _run(tmp_path, line + "\n")
    assert led == [] and NAME not in out


def test_에이전트_서버_리포가_없으면_건너뛴다(tmp_path):
    out, led = _run(tmp_path, None, agent_env=False)
    assert led == [] and NAME not in out


def test_두_옆_구획의_시험이_떼는_자리에_섞이지_않는다():
    i, j, k = (UA.index(h) for h in ("# ── 3.5g) 공용 GLM 관문", "# ── 3.5i) 상호작용 기록", "# ── 3.5e) 서버 LLM 에 일 맡기기"))
    assert i < j < k, "3.5i 는 3.5e 머리까지, 3.5e 는 §4 머리까지 떼어 돌린다 — 3.5g 는 그 앞에 있어야 두 시험의 ○ 수가 그대로다"


def test_env_킷에_주석_손잡이_넷이_있고_심지_않는다():
    for knob in ("LLM_GATE=off", "LLM_GATE_TOTAL=", "LLM_GATE_LIMITS=", "LLM_GATE_WAIT_S=120"):
        assert re.search(rf"(?m)^# {re.escape(knob)}$", KIT), knob
        assert not re.search(rf"(?m)^{re.escape(knob.split('=')[0])}=", KIT), "킷은 이 손잡이를 대상 .env 에 심지 않는다"
    assert "shadow" in KIT and "3.5g" in KIT


def test_킷의_기다림_기본값이_에이전트_서버_코드와_같다():
    src = ROOT.parent / "HWAXAgentServer" / "llm_gate.py"
    if not src.is_file():
        pytest.skip("형제 리포 HWAXAgentServer 가 없다")
    m = re.search(r"(?m)^WAIT_DEFAULT = ([0-9.]+)", src.read_text(encoding="utf-8"))
    assert m and float(m.group(1)) == 120.0
    m2 = re.search(r"(?m)^PRIORITY = \(([^)]*)\)", src.read_text(encoding="utf-8"))
    order = [x.strip().strip('"') for x in m2.group(1).split(",")]
    assert " > ".join(order) in KIT, "킷이 적은 차례가 코드의 차례와 같다"
