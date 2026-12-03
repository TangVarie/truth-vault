"""Offline CLI regressions for the review merge gate; no GitHub calls or credentials.

The token cases put a fake `curl` first on PATH (it records its argv and what came in on stdin, and on request
fails while echoing all of it back, the worst a real curl could do) and use a synthetic canary token.
"""
from __future__ import annotations

import io
import json
import os
import sys
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import codex_gate as gate

HEAD = "a" * 40
STATE = {"commit_sha": HEAD, "status": "completed", "has_unresolved_findings": False}
TOKEN = "ghp_" + "CANARYGATETOKEN0123456789"     # synthetic; split so no token-shaped string sits in the source
OTHER = "github_pat_" + "CANARYOTHERTOKEN0123"
OLD_ARGV = ["--fail", "--silent", "--show-error", "--max-time", "30", "-H", "Accept: application/vnd.github+json"]
FAKE_CURL = '''#!%s
import json, os, sys
d = os.environ["FAKE_CURL_DIR"]
data = sys.stdin.read() if "@-" in sys.argv else ""   # only read stdin when told to (else it is the caller's)
n = len([p for p in os.listdir(d) if p.startswith("call")])
with open(os.path.join(d, "call%%03d.json" %% n), "w") as fh:
    json.dump({"argv": sys.argv[1:], "stdin": data}, fh)
if os.environ.get("FAKE_CURL_FAIL"):
    sys.stdout.write(data)
    sys.stderr.write("curl: (22) 401 " + " ".join(sys.argv) + " " + data)
    sys.exit(22)
if "/pulls/" in sys.argv[-1]:
    print(json.dumps({"head": {"sha": "%s"}}))
else:
    print(json.dumps([json.loads(os.environ["FAKE_CURL_COMMENT"])]))
''' % (sys.executable, HEAD)


def comment(state=STATE, *, login=gate.CODEX, kind="Bot"):
    return {"user": {"login": login, "type": kind},
            "body": "<!-- codex-review-state:v1 " + json.dumps({"code_review": state}) + " -->"}


def run(pages, *, head=HEAD, fail=False):
    def request(repo, path):
        if fail:
            raise ValueError("invalid JSON response")
        if path.startswith("pulls/"):
            return {"head": {"sha": head}}
        return pages[int(path.rsplit("=", 1)[1]) - 1]
    output = io.StringIO()
    with patch.object(gate, "gh", side_effect=request), redirect_stdout(output):
        code = gate.main(["example/repo", "1"])
    return code, output.getvalue()


def run_curl(tokens: dict, *, fail=False):
    """main() through the real gh() / subprocess with the fake curl; only the token variables in `tokens` are set.
    Returns (exit code, everything printed, [{"argv", "stdin"} per curl call])."""
    with tempfile.TemporaryDirectory() as tmp:
        bindir = Path(tmp) / "bin"
        bindir.mkdir()
        (bindir / "curl").write_text(FAKE_CURL, encoding="utf-8")
        (bindir / "curl").chmod(0o755)
        env = {k: v for k, v in os.environ.items() if k not in gate.TOKEN_ENV}
        env.update(tokens, PATH=f"{bindir}{os.pathsep}{os.environ.get('PATH', '')}", FAKE_CURL_DIR=tmp,
                   FAKE_CURL_COMMENT=json.dumps(comment()))
        if fail:
            env["FAKE_CURL_FAIL"] = "1"
        output = io.StringIO()
        with patch.dict(os.environ, env, clear=True), redirect_stdout(output), redirect_stderr(output):
            code = gate.main(["example/repo", "1"])
        calls = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(Path(tmp).glob("call*.json"))]
    return code, output.getvalue(), calls


def token_cases() -> int:
    url_pr = "https://api.github.com/repos/example/repo/pulls/1"
    # No token: exactly the old anonymous request, nothing on stdin, no Authorization anywhere.
    code, text, calls = run_curl({})
    assert code == 0 and text.startswith("PASS") and len(calls) == 2, (code, text, calls)
    assert calls[0]["argv"] == OLD_ARGV + [url_pr], calls[0]["argv"]
    assert all("@-" not in c["argv"] and c["stdin"] == "" and "Authorization" not in json.dumps(c) for c in calls), calls
    for name in ("GH_TOKEN", "GITHUB_TOKEN"):
        assert run_curl({name: "  \n"})[2][0]["stdin"] == "", f"blank {name} counts as unset"
    # A token from either variable goes in as one header line on stdin; never in argv, never printed.
    for tokens, want in (({"GH_TOKEN": TOKEN}, TOKEN), ({"GITHUB_TOKEN": TOKEN}, TOKEN),
                         ({"GH_TOKEN": TOKEN, "GITHUB_TOKEN": OTHER}, TOKEN),   # GH_TOKEN wins
                         ({"GH_TOKEN": " ", "GITHUB_TOKEN": OTHER}, OTHER),     # blank GH_TOKEN falls through
                         ({"GH_TOKEN": f"  {TOKEN}\n"}, TOKEN)):                # surrounding whitespace dropped
        code, text, calls = run_curl(tokens)
        assert code == 0 and text.startswith("PASS") and len(calls) == 2, (tokens.keys(), code, text)
        for c in calls:
            assert c["argv"][:len(OLD_ARGV)] == OLD_ARGV and c["argv"][len(OLD_ARGV):-1] == ["-H", "@-"], c["argv"]
            assert c["stdin"] == f"Authorization: Bearer {want}\n", "header on stdin, one line"
            assert not any(t in a for a in c["argv"] for t in (TOKEN, OTHER)), "token must not be on curl's argv"
        assert TOKEN not in text and OTHER not in text, text
    # curl fails and echoes everything it got (argv, stdin) on stdout and stderr: WAIT, token still not printed.
    for tokens in ({"GH_TOKEN": TOKEN}, {"GITHUB_TOKEN": TOKEN}, {}):
        code, text, calls = run_curl(tokens, fail=True)
        assert code == 2 and text.startswith("WAIT could not verify") and len(calls) == 1, (code, text)
        assert TOKEN not in text and "Bearer" not in text, text
        assert ("sent GH_TOKEN" in text) == ("GH_TOKEN" in tokens) and ("no token" in text) == (not tokens), text
    # A value that cannot be one header line: WAIT before any request, names the variable, never shows the value.
    for bad in (f"{TOKEN}\nX-Injected: 1", f"{TOKEN} x", f"Bearer {TOKEN}", f"{TOKEN}:x"):
        for name in ("GH_TOKEN", "GITHUB_TOKEN"):
            code, text, calls = run_curl({name: bad})
            assert code == 2 and text.startswith(f"WAIT {name} is set but is not a plain token") and calls == [], (code, text)
            assert TOKEN not in text and "Injected" not in text, text
    return 1 + 2 + 5 + 3 + 8


def main():
    cases = 0
    # The production false positive: completed + null used to exit 0 / PASS.
    for unknown in (None, "false", 0, [], {}):
        code, text = run([[comment({**STATE, "has_unresolved_findings": unknown})]])
        assert code == 2 and text.startswith("WAIT"), (unknown, code, text)
        cases += 1
    missing = deepcopy(STATE)
    missing.pop("has_unresolved_findings")
    assert run([[comment(missing)]])[0] == 2
    assert run([[comment()]])[0] == 0
    assert run([[comment({**STATE, "has_unresolved_findings": True})]])[0] == 1
    assert run([[comment({**STATE, "commit_sha": "b" * 40})]])[0] == 2
    assert run([[comment({**STATE, "status": "running"})]])[0] == 2
    assert run([[comment(login="someone-else")]])[0] == 2
    assert run([[comment(kind="User")]])[0] == 2
    assert run([[comment(None)]])[0] == 2
    assert run([[comment(), {**comment(), "body": "<!-- codex-review-state:v1 invalid -->"}]])[0] == 2
    assert run([[comment(), comment(login="someone-else")]])[0] == 0
    assert run([[{}] * 100, [comment()]])[0] == 0
    assert run([{"message": "API failed"}])[0] == 2
    assert run([[]], fail=True)[0] == 2
    assert run([[comment()]], head="")[0] == 2
    cases += 14
    tokens = token_cases()
    print(f"review gate: {cases} offline cases passed (unknown findings never pass); "
          f"{tokens} token cases passed (GH_TOKEN / GITHUB_TOKEN via stdin, never on argv or in output)")


if __name__ == "__main__":
    main()
