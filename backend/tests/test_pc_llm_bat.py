# 토큰 화면의 「Claude Code 를 사내 GLM 으로」 배치(hwax-glm 실행기) — 생성기를 실제로 돌려 산출물을 검사한다(docs/local-workspace PLAN §3.4)
#
# test_setup_bat.py 와 같은 길이다 — frontend/src/lib/setupBat.ts 만 tsc 로 컴파일해 node 로 진짜 .bat 을 만든다. cmd.exe 를 돌릴 수는 없으므로
# 구조(라벨 · 이스케이프 · 토큰 노출)와, 배치가 `>>파일 echo` 로 쓸 실행기 본문을 cmd 의 규칙(% 겹침 → 따옴표 밖 ^ 벗기기)대로 되살려 계약을 본다.
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FE = ROOT / "frontend"
LIB = FE / "src/lib/setupBat.ts"
TSC = FE / "node_modules/.bin/tsc"
TOKEN = "eyJhbGciOiJSUzI1NiJ9.eyJzdWIiOiJ4In0.sig-TESTTOKEN_abcd1234"
PEM = "-----BEGIN CERTIFICATE-----\\nQUJD\\n-----END CERTIFICATE-----"
ORIGIN = "https://hwax.example.net"
BUNDLE = r"%USERPROFILE%\.hwax\hwax-ca-bundle.pem"
MODEL_VARS = ("ANTHROPIC_MODEL", "ANTHROPIC_DEFAULT_OPUS_MODEL", "ANTHROPIC_DEFAULT_SONNET_MODEL",
              "ANTHROPIC_DEFAULT_HAIKU_MODEL", "ANTHROPIC_SMALL_FAST_MODEL")

pytestmark = pytest.mark.skipif(
    not TSC.exists() or not shutil.which("node"),
    reason="frontend node_modules(tsc) 또는 node 가 없다 — 생성기를 컴파일할 수 없다",
)


@pytest.fixture(scope="module")
def gen(tmp_path_factory):
    out = tmp_path_factory.mktemp("glmbat")
    r = subprocess.run([str(TSC), str(LIB), "--outDir", str(out), "--module", "commonjs",
                        "--target", "es2019", "--skipLibCheck"], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr
    drv = out / "drive.cjs"
    drv.write_text(
        "const { makeSnippets } = require('./setupBat.js');\n"
        "const [origin, what, arg, name] = process.argv.slice(2);\n"
        "const s = makeSnippets(origin);\n"
        f"const pem = arg === 'pem' ? '{PEM}' : null;\n"
        f"process.stdout.write(what === 'shell' ? s.glmShellSnippet('{TOKEN}', arg === 'cert')\n"
        f"  : what === 'setup' ? s.buildSetupBat('{TOKEN}', 'n', pem, null)\n"
        f"  : s.buildGlmBat('{TOKEN}', name || '내 노트북', pem));\n", encoding="utf-8")

    def run(what="bat", origin=ORIGIN, arg="pem", name=""):
        # ⚠ text=True 는 CRLF 를 LF 로 바꾼다 — 바이트로 받아 직접 푼다(test_setup_bat 과 같은 까닭)
        r = subprocess.run(["node", str(drv), origin, what, arg, name], capture_output=True, timeout=120, cwd=str(out))
        assert r.returncode == 0, r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")
        return r.stdout.decode("utf-8")
    return run


def _lines(bat: str) -> list[str]:
    return bat.lstrip("﻿").split("\r\n")


def _cmd_writes(arg: str) -> str:
    """배치 안의 `echo <arg>` 가 파일에 쓰는 글 — % 단계(배치에서 %% → %)를 먼저, 그다음 따옴표 밖의 ^ 를 벗긴다(따옴표 안의 ^ 는 글자다)."""
    s = arg.replace("%%", "\0")
    assert "%" not in s, f"홑 % 는 배치가 쓰는 순간 풀린다 — 실행기에 글자로 남기려면 겹쳐야 한다: {arg}"
    s = s.replace("\0", "%")
    out, quoted, i = [], False, 0
    while i < len(s):
        c = s[i]
        if c == '"':
            quoted = not quoted
        elif c == "^" and not quoted and i + 1 < len(s):
            i += 1
            c = s[i]
        out.append(c)
        i += 1
    return "".join(out)


def _launcher(bat: str) -> list[str]:
    pre = '>>"%HWAX_GLM_TMP%" echo '
    return [_cmd_writes(l[len(pre):]) for l in _lines(bat) if l.startswith(pre)]


def _labels_and_targets(ls: list[str]) -> tuple[list[str], set[str]]:
    labels = [l.strip()[1:] for l in ls if re.fullmatch(r":[A-Za-z_][A-Za-z0-9_]*", l.strip())]
    targets = {m.group(1) for l in ls for m in [re.search(r"\bgoto\s+:?([A-Za-z_][A-Za-z0-9_]*)", l)] if m}
    return labels, targets


# ── 설치 배치의 구조 — 설정 배치와 같은 규약 ─────────────────────────────────────────────
@pytest.mark.parametrize("arg", ["pem", "nopem"])
def test_structure_bom_crlf_sacrificial_first_line_and_labels(gen, arg):
    bat = gen(arg=arg)
    assert bat.startswith("﻿@rem "), "BOM 이 섞여 죽어도 무해한 첫 줄 — @echo off 가 죽으면 토큰이 콘솔에 찍힌다"
    assert _lines(bat)[1] == "@echo off"
    assert "\r\n" in bat and "\n" not in bat.replace("\r\n", ""), "CRLF 만"
    labels, targets = _labels_and_targets([l for l in _lines(bat) if not l.startswith(">>")])
    assert len(labels) == len(set(labels)), sorted(labels)
    assert targets <= set(labels), sorted(targets - set(labels))


@pytest.mark.parametrize("arg", ["pem", "nopem"])
def test_the_token_never_reaches_the_console_or_a_command_line(gen, arg):
    ls = _lines(gen(arg=arg))
    for l in ls:
        t = l.strip()
        if re.match(r"^(@?echo|echo\.)\b", t) or (t.startswith("if ") and " echo " in t):
            assert TOKEN not in t, l
    holders = [l for l in ls if TOKEN in l]
    # 토큰은 실행기 파일에 쓰는 줄과 환경변수 한 줄(연결 확인용)에만 — node · powershell 명령줄에 싣지 않는다(프로세스 목록에 남는다)
    assert all(l.startswith('>>"%HWAX_GLM_TMP%" echo ') or l == f'set "HWAX_AUTH={TOKEN}"' for l in holders), holders
    assert not any(l.startswith(("node ", "powershell ")) and TOKEN in l for l in ls)


@pytest.mark.parametrize("arg", ["pem", "nopem"])
def test_no_multiline_paren_blocks_and_console_echo_escapes(gen, arg):
    for l in _lines(gen(arg=arg)):
        t = l.strip()
        assert not (t.endswith("(") and not t.startswith(">>")), ("흐름은 goto 로만 만든다", l)
        if t.startswith("echo ") and not t.startswith(">>"):
            assert not set(re.sub(r"\^[&<>|^]", "", t)) & set("&<>|"), l


def test_a_name_with_cmd_metacharacters_is_escaped(gen):
    bat = gen(name="내 토큰 & 100%!")
    line = next(l for l in _lines(bat) if l.startswith("echo  토큰 이름: "))
    assert line == "echo  토큰 이름: 내 토큰 ^& 100%%", line


# ── 실행기 본문(배치가 쓰는 hwax-glm.cmd) ─────────────────────────────────────────────
@pytest.mark.parametrize("arg", ["pem", "nopem"])
def test_launcher_sets_the_environment_only_for_its_window_then_runs_claude(gen, arg):
    lc = _launcher(gen(arg=arg))
    assert lc[0] == "@echo off" and "setlocal" in lc, "setlocal — 실행기가 끝나면 그 창의 환경이 돌아온다(보통 claude 는 Claude)"
    assert f'set "ANTHROPIC_BASE_URL={ORIGIN}/agent/pc-llm"' in lc
    assert f'set "ANTHROPIC_AUTH_TOKEN={TOKEN}"' in lc
    assert 'set "ANTHROPIC_API_KEY="' in lc, "그 창에서 진짜 Anthropic 키를 지운다"
    for v in MODEL_VARS:
        assert f'set "{v}=hwax-glm"' in lc, v
    assert 'set "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1"' in lc
    assert f'if exist "{BUNDLE}" set "NODE_EXTRA_CA_CERTS={BUNDLE}"' in lc, "MCP 설정 배치가 심는 그 묶음"
    # NO_PROXY — 설정 배치 [0] 과 같은 덧붙이기 꼴(비었으면 새로, 있으면 끝에)
    np = "hwax.example.net,localhost,127.0.0.1"
    i = lc.index('set "_NP=%NO_PROXY%"')
    assert lc[i + 1:i + 4] == [f'if not defined _NP set "NO_PROXY={np}"', f'if defined _NP set "NO_PROXY=%_NP%,{np}"',
                               'set "no_proxy=%NO_PROXY%"']
    assert '"%HWAX_CLAUDE%" %* & exit /b' in lc and 'call "%HWAX_CLAUDE%" %* & exit /b' in lc, (
        "claude 를 부른 줄에서 끝낸다 — 도는 동안 실행기가 바뀌어도 새 파일의 엉뚱한 줄을 이어 읽지 않는다")
    assert any("%%~$PATH:X" in l and "claude.exe" in l for l in lc), "for 변수는 실행기(배치) 안이라 %% 로 남아야 한다"
    labels, targets = _labels_and_targets(lc)
    assert len(labels) == len(set(labels)) and targets <= set(labels), (labels, targets)
    assert lc[-1] == "exit /b 9009"


def test_launcher_is_ascii_and_carries_no_caret_or_bang(gen):
    """사람의 터미널은 보통 949 코드페이지 — 실행기에 UTF-8 한글이 있으면 깨지고, chcp 로 고치면 그 창에 남는다. 한글 안내는 base64 로 싣는다."""
    lc = _launcher(gen())
    body = "\r\n".join(lc)
    assert body.isascii(), [l for l in lc if not l.isascii()]
    assert "^" not in body and "!" not in body
    ps = next(l for l in lc if l.startswith("powershell "))
    import base64
    msg = base64.b64decode(re.search(r"FromBase64String\('([A-Za-z0-9+/=]+)'\)", ps).group(1)).decode("utf-8")
    assert "Claude Code(CLI)를 찾지 못했습니다" in msg and "install.ps1" in msg


@pytest.mark.parametrize("arg", ["pem", "nopem"])
def test_launcher_is_written_to_a_temp_file_verified_then_moved(gen, arg):
    ls = _lines(gen(arg=arg))
    assert 'set "HWAX_GLM=%USERPROFILE%\\.hwax\\hwax-glm.cmd"' in ls
    i_last = max(i for i, l in enumerate(ls) if l.startswith('>>"%HWAX_GLM_TMP%" echo '))
    assert ls[i_last + 1] == f'findstr /C:"{TOKEN[-8:]}" "%HWAX_GLM_TMP%" >nul 2>nul', "이 토큰으로 썼는지 되읽어 본다"
    assert ls[i_last + 2] == "if errorlevel 1 goto :glm_fail"
    assert ls[i_last + 3] == 'move /y "%HWAX_GLM_TMP%" "%HWAX_GLM%" >nul'
    assert ls.index('if exist "%HWAX_GLM_TMP%" del "%HWAX_GLM_TMP%" >nul 2>nul') < i_last, "앞서 남은 임시 파일을 먼저 지운다"


def test_with_a_portal_certificate_it_installs_the_same_files_as_the_setup_batch(gen):
    """인증서가 드는 포털 — MCP 설정 배치의 [1] 과 같은 줄(같은 자리 · 같은 묶음)을 심는다. 공개 루트에 닿는 포털이면 심지 않는다."""
    def block(bat: str) -> list[str]:
        ls = _lines(bat)
        return ls[ls.index("echo  [1] 포털 인증서 설치..."):ls.index(":ca_done") + 1]
    assert block(gen(arg="pem")) == block(gen(what="setup", arg="pem"))
    assert "echo  [1] 포털 인증서 설치..." not in gen(arg="nopem")


def test_path_is_added_to_the_user_scope_without_expanding_it(gen):
    ls = _lines(gen())
    ps = next(l for l in ls if l.startswith("powershell ") and "Environment" in l and "DoNotExpandEnvironmentNames" in l)
    assert "CurrentUser" in ps and "RegistryValueKind]::ExpandString" in ps, "사용자 PATH 를 REG_EXPAND_SZ 그대로 — %VAR% 를 풀린 글자로 굳히지 않는다"
    assert "$want='%%USERPROFILE%%\\.hwax'" in ps, "배치 안이라 %% — cmd 가 풀지 않고 %USERPROFILE% 글자로 넘긴다"
    assert "-ieq $full" in ps, "이미 있으면(풀어서 견준다) 건드리지 않는다"
    assert '"' not in ps[len('powershell -NoProfile -ExecutionPolicy Bypass -Command "'):-1], "cmd 의 \"…\" 안이라 큰따옴표를 쓰지 않는다"
    assert not any("setx" in l.lower() for l in ls), "setx PATH 는 시스템 PATH 를 섞어 넣고 1024자에서 자른다"


def test_connection_check_runs_with_node_on_count_tokens_and_maps_each_refusal(gen):
    ls = _lines(gen())
    i = ls.index("where node >nul 2>nul")
    assert ls[i + 1] == "if errorlevel 1 goto :glm_chk_skip", "Node 가 없으면 건너뛴다(네이티브 Claude Code 는 Node 없이 돈다)"
    assert f'set "HWAX_GLM_URL={ORIGIN}/agent/pc-llm/v1/messages/count_tokens"' in ls
    node = next(l for l in ls if l.startswith("node -e "))
    assert "process.env.HWAX_AUTH" in node and "process.env.HWAX_GLM_URL" in node
    assert '"' not in node[len('node -e "'):-1] and "%" not in node and "!" not in node
    for code, label, word in ((6, "glm_chk_net", "닿지 못했습니다"), (5, "glm_chk_other", "HTTP 코드"), (4, "glm_chk_off", "켜지 않았거나"),
                              (3, "glm_chk_perm", "권한"), (2, "glm_chk_tok", "토큰이 거부"), (1, "glm_chk_node", "18 미만")):
        assert f"if errorlevel {code} goto :{label}" in ls
        assert word in ls[ls.index(f":{label}") + 1], label
    # errorlevel N 은 'N 이상' — 큰 수부터 물어야 한다
    after = ls[ls.index(node) + 1:]
    order = [int(m.group(1)) for l in after for m in [re.match(r"if errorlevel (\d) goto :glm_chk_", l)] if m]
    assert order == [6, 5, 4, 3, 2, 1]


def test_plaintext_origin_warns_and_the_closing_lines_say_what_changes(gen):
    bat = gen(origin="http://hwax.lan:8080")
    assert "echo  [!] 경고: 이 포털에 http 로 접속했습니다." in bat
    assert "경고: 이 포털에 http" not in gen(origin="http://localhost:5283")
    tail = gen()
    for want in ("보통 claude 는 그대로 Claude 입니다", "Claude Desktop 은 모델을 바꿀 수 없어", "HWAX MCP 도구는 지금 등록 그대로"):
        assert want in tail, want


# ── macOS · Linux 셸 꼴 ─────────────────────────────────────────────────────────────
@pytest.mark.parametrize("cert", [True, False])
def test_shell_snippet_is_a_subshell_function_with_the_same_environment(gen, cert):
    sh = gen(what="shell", arg="cert" if cert else "nocert")
    ls = sh.split("\n")
    assert "hwax-glm() (" in ls and ls[-1] == ")", "몸통이 ( ) — 부른 셸의 환경은 그대로다"
    assert "  unset ANTHROPIC_API_KEY" in ls
    assert f"  export ANTHROPIC_BASE_URL='{ORIGIN}/agent/pc-llm'" in ls
    assert f"  export ANTHROPIC_AUTH_TOKEN='{TOKEN}'" in ls
    for v in MODEL_VARS:
        assert f"  export {v}=hwax-glm" in ls, v
    assert "  export CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1" in ls
    assert '  export NO_PROXY="${_np:+$_np,}hwax.example.net,localhost,127.0.0.1"' in ls
    assert ls[-2] == '  exec claude "$@"'
    assert any(l.startswith('  export NODE_EXTRA_CA_CERTS="$HOME/.hwax/hwax-portal.crt"') for l in ls) is cert
    if shutil.which("bash"):
        r = subprocess.run(["bash", "-n"], input=sh, capture_output=True, text=True, timeout=30)
        assert r.returncode == 0, r.stderr


# ── 화면 ──────────────────────────────────────────────────────────────────────────
def test_token_page_shows_the_section_only_for_an_enabled_box_and_an_entitled_person():
    page = (FE / "src/pages/TokenPage.tsx").read_text(encoding="utf-8")
    assert "{pcLlm?.enabled && pcLlm.eligible && (" in page
    assert "SNIP.buildGlmBat(created.token, created.name, await portalPem())" in page, "설정 배치와 같은 인증서를 심는다"
    assert "SNIP.glmShellSnippet(created.token, needsCa)" in page
    for want in ("Claude Code 를 사내 GLM 으로", "Claude Desktop 은 모델을 바꿀 수 없어", "보통 <code>claude</code> 는 그대로"):
        assert want in page, want
    api = (FE / "src/api/pat.api.ts").read_text(encoding="utf-8")
    assert "apiFetch('/auth/pat/pc-llm')" in api
    # 생성기 계약 — 브라우저 전역을 쓰지 않는다(이 시험이 가능한 조건 — test_setup_bat 과 같다)
    src = LIB.read_text(encoding="utf-8")
    assert "window." not in src and "document." not in src
    assert "const GLM_MODEL = 'hwax-glm';" in src, "모델 이름은 하나 — 다섯 자리를 다 채운다"
