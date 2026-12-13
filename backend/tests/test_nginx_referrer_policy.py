# 포털 정문 nginx 의 Referrer-Policy — 뒤쪽 앱이 우리 값보다 엄격하거나 같은 값을 내면 덧붙이지 않는다(docs/access-control D-11)
"""왜 —
포털 nginx 가 서버 단 add_header 로 Referrer-Policy strict-origin-when-cross-origin 을 붙였고, nginx 는 그 줄을 뒤쪽 응답 머리 **뒤에** 단다.
머리가 두 줄이면 브라우저는 마지막 값을 쓴다 — DynaForge 큰 판이 콘솔에 단 same-origin 이 허브 길에서 우리 값에 덮였다(그쪽 두 브라우저 실측 ·
DynaForge 세션 12-13 알림). 엄격한 값 넷(no-referrer · same-origin · strict-origin · 우리 값과 같은 것)은 앱 값만 남기고, 더 느슨한 값 · 목록 ·
대소문자가 다른 값은 지금처럼 우리 값을 뒤에 붙여 우리 값이 이긴다 — 어떤 경우에도 우리 값보다 느슨해지지 않는다.

생성기를 임시 리포에서 실제로 돌린다(test_request_1123_nginx 와 같은 하네스). 띄운 nginx 시험은 nginx SIF 가 있는 박스에서만 돈다.
"""
import http.server
import os
import re
import shutil
import socket
import ssl
import subprocess
import threading
import time
import urllib.error
import urllib.request

import pytest

from tests.test_request_1123_nginx import ROOT, _apptainer, _directives, _generate

OURS = "strict-origin-when-cross-origin"
_POLICIES = {"no-referrer", "no-referrer-when-downgrade", "same-origin", "origin", "strict-origin", "origin-when-cross-origin",
             "strict-origin-when-cross-origin", "unsafe-url"}


def _effective(values: list[str]) -> str | None:
    """브라우저가 쓰는 값 — Referrer Policy 명세 §8.1: 모든 줄을 쉼표로 쪼개 알아보는 낱말 가운데 **마지막**."""
    pol = None
    for v in values:
        for tok in v.split(","):
            if tok.strip() in _POLICIES:
                pol = tok.strip()
    return pol


@pytest.mark.parametrize("tls", [False, True], ids=["http", "tls"])
def test_서버마다_변수를_쓰고_map_은_http_단에_하나(tmp_path, tls):
    _repo, conf, _out = _generate(tmp_path, tls=tls)
    body = _directives(conf)
    servers = re.split(r"^    server \{\n", body, flags=re.M)[1:]
    assert len(servers) == (2 if tls else 1)
    for srv in servers:
        assert re.findall(r"^        add_header Referrer-Policy (.+);$", srv, re.M) == ["$hwax_referrer_policy always"], "평문 · TLS 서버 둘 다"
    assert OURS + '" always' not in body, "글자 그대로 박힌 줄이 남으면 앱 값을 다시 덮는다"
    maps = re.findall(r"^    map \$upstream_http_referrer_policy \$hwax_referrer_policy \{\n(.*?)^    \}\n", body, re.S | re.M)
    assert maps == [f'        default "{OURS}";\n'
                    '        "~^(no-referrer|same-origin|strict-origin|strict-origin-when-cross-origin)$" "";\n'], maps


@pytest.mark.skipif(not (ROOT / "infra/apptainer/nginx.sif").is_file() or not _apptainer(), reason="nginx SIF · apptainer 없음")
def test_띄운_nginx_가_엄격한_앱_값은_두고_나머지는_우리_값으로_끝낸다(tmp_path):
    """생성한 conf 로 nginx 를 실제로 띄운다 — /apps/ 자리에 경로 끝 낱말을 Referrer-Policy 로 돌려주는 가짜를 둔다('none' 이면 머리 없음)."""
    if not shutil.which("openssl"):
        pytest.skip("openssl 없음 — TLS 블록용 임시 인증서를 못 만든다")
    ports = []
    for _ in range(2):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0)); ports.append(s.getsockname()[1])

    class Up(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            val = self.path.rsplit("/", 1)[-1].replace("%20", " ").replace("%2C", ",")
            self.send_response(200)
            if val != "none":
                self.send_header("Referrer-Policy", val)
            self.end_headers(); self.wfile.write(b"UPSTREAM")

        def log_message(self, *a):
            pass
    up = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Up)
    threading.Thread(target=up.serve_forever, daemon=True).start()
    repo, _conf, _out = _generate(tmp_path, tls=True)
    (repo / "infra/.env").write_text((repo / "infra/.env").read_text().replace(
        "HTTP_PORT=8088\n", f"HTTP_PORT={ports[0]}\nHTTPS_PORT={ports[1]}\n"))
    r = subprocess.run(["bash", str(repo / "infra/scripts/gen-nginx-conf.sh")], capture_output=True, text=True, timeout=60,
                       env={"PATH": os.environ["PATH"], "HOME": str(tmp_path)})
    assert r.returncode == 0, r.stdout + r.stderr
    conf_p = repo / "infra/nginx/hwax.conf"
    conf = conf_p.read_text(encoding="utf-8")
    assert conf.count("proxy_pass http://127.0.0.1:4040/apps/;") == 2
    conf_p.write_text(conf.replace("proxy_pass http://127.0.0.1:4040/apps/;", f"proxy_pass http://127.0.0.1:{up.server_address[1]}/apps/;"))
    (repo / "infra/tls").mkdir()
    (repo / "infra/data").mkdir(exist_ok=True)
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1", "-subj", "/CN=hwax.example",
                    "-keyout", str(repo / "infra/tls/hwax.key"), "-out", str(repo / "infra/tls/hwax.crt")],
                   check=True, capture_output=True, timeout=60)
    scratch_tmp = tmp_path / "nginx-tmp"
    scratch_tmp.mkdir()
    ng = subprocess.Popen([_apptainer(), "exec", "--bind", f"{repo}:/workspace", "--bind", f"{scratch_tmp}:/tmp",
                           str(ROOT / "infra/apptainer/nginx.sif"), "nginx", "-c", "/workspace/infra/nginx/hwax.conf",
                           "-g", "daemon off;"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    ctx = ssl.create_default_context()
    ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=ctx))

    def get(url: str):
        try:
            with opener.open(url, timeout=10) as resp:
                return resp.status, resp.headers, resp.read()
        except urllib.error.HTTPError as e:
            return e.code, e.headers, e.read()
    # (경로 끝 낱말, 응답의 Referrer-Policy 줄들) — 앞 넷은 앱 값만, 나머지는 앱 값 뒤에 우리 값
    cases = [("same-origin", ["same-origin"]), ("no-referrer", ["no-referrer"]), ("strict-origin", ["strict-origin"]),
             (OURS, [OURS]), ("none", [OURS]),
             ("unsafe-url", ["unsafe-url", OURS]), ("origin", ["origin", OURS]),
             ("no-referrer-when-downgrade", ["no-referrer-when-downgrade", OURS]),
             ("no-referrer%2C%20unsafe-url", ["no-referrer, unsafe-url", OURS]),     # 목록 — 마지막 낱말이 느슨하다
             ("Same-Origin", ["Same-Origin", OURS])]                                  # 대소문자 — 양보하지 않는다(어느 쪽이든 우리 값 이하로 안 내려간다)
    try:
        bases = (f"http://127.0.0.1:{ports[0]}", f"https://127.0.0.1:{ports[1]}")
        for _ in range(100):
            if ng.poll() is not None:
                pytest.fail("nginx 가 뜨지 못했다: " + ng.stderr.read().decode("utf-8", "replace"))
            try:
                get(bases[0] + "/apps/rp/none")
                break
            except OSError:
                time.sleep(0.2)
        strict = {"no-referrer": 0, "same-origin": 1, "strict-origin": 1, OURS: 2}
        for base in bases:
            for word, want in cases:
                code, hdrs, body = get(f"{base}/apps/rp/{word}")
                assert code == 200 and body == b"UPSTREAM", (base, word, code)
                got = hdrs.get_all("Referrer-Policy") or []
                assert got == want, (base, word, got)
                assert strict.get(_effective(got), 9) <= strict[OURS], (base, word, got, "우리 값보다 느슨해졌다")
                assert hdrs.get_all("X-Content-Type-Options") == ["nosniff"], (base, word)
            code, hdrs, _body = get(base + "/mcp-gw/health")              # nginx 가 스스로 낸 404 — 뒤쪽 머리가 없으니 우리 값
            assert code == 404 and hdrs.get_all("Referrer-Policy") == [OURS], (base, code, hdrs.get_all("Referrer-Policy"))
    finally:
        ng.terminate()
        try:
            ng.wait(timeout=10)
        except subprocess.TimeoutExpired:
            ng.kill()
        up.shutdown()
