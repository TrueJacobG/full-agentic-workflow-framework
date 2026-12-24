import json
from pathlib import Path
from typing import Any
from urllib.error import HTTPError

import pytest

from scripts import jenkins

BASE = "https://ci.example.com/jenkins"


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        (f"{BASE}/job/app/job/main/12/", "/job/app/job/main/12"),
        (f"{BASE}/job/app/job/PR-7/3/display/redirect", "/job/app/job/PR-7/3"),
        (f"{BASE}/job/app/lastBuild/console", "/job/app/lastBuild"),
        (f"{BASE}/job/app/job/feature%252Fx/3/", "/job/app/job/feature%252Fx/3"),
        (
            f"{BASE}/blue/organizations/jenkins/team%2Fapp/detail/PR-7/3/pipeline",
            "/job/team/job/app/job/PR-7/3",
        ),
        (
            f"{BASE}/blue/organizations/jenkins/app/detail/feature%2Fx/3/pipeline",
            "/job/app/job/feature%252Fx/3",
        ),
        (f"{BASE}/blue/organizations/jenkins/app/detail/app/3/", "/job/app/3"),
    ],
)
def test_given_a_link_from_a_check_then_the_build_is_found(
    given: str, expected: str
) -> None:
    assert jenkins.build_url(BASE, given) == BASE + expected


@pytest.mark.parametrize(
    "url",
    [
        "http://ci.example.com/jenkins/job/app/1/",
        "https://ci.example.com.evil.test/jenkins/job/app/1/",
        "https://user@ci.example.com/jenkins/job/app/1/",
        "https://ci.example.com/other/job/app/1/",
        f"{BASE}/job/app/1/../../../script",
        f"{BASE}/script",
        f"{BASE}/job/app/build",
        f"{BASE}/job/app/configure",
        f"{BASE}/credentials/store/system/1/",
        f"{BASE}/job/..%2f..%2fscript/1/",
    ],
)
def test_given_anything_but_a_build_then_refused(url: str) -> None:
    with pytest.raises(ValueError):
        jenkins.build_url(BASE, url)


def test_given_a_log_with_secrets_then_they_are_hidden() -> None:
    log = "\n".join(
        [
            "\x1b[8mha:////4AbCdEf==\x1b[0m\x1b[31mFAILED\x1b[0m test",
            "password=hunter2 next",
            'api_key: "abc123"',
            "Authorization: Bearer abc.def",
            "clone https://bob:pw@git.example.com/x",
            "jwt eyJhbGciOiJI.eyJzdWIiOiIx.c2lnbmF0dXJl",
            "mail jane.doe@example.com",
            "AKIAABCDEFGHIJKLMNOP",
        ]
    )
    clean = jenkins.clean(log)
    assert clean.splitlines()[0] == "FAILED test"
    for secret in ("hunter2", "abc123", "abc.def", "bob", "eyJ", "jane", "AKIA"):
        assert secret not in clean


class Reply:
    def __init__(self, body: bytes) -> None:
        self.body = body

    def __enter__(self) -> "Reply":
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def read(self, size: int = -1) -> bytes:
        size = len(self.body) if size < 0 else size
        part, self.body = self.body[:size], self.body[size:]
        return part


def server(replies: dict[str, Any], seen: list[Any]) -> Any:
    def open_(request: Any, timeout: float) -> Reply:
        seen.append(request)
        for ending, body in replies.items():
            if ending in request.full_url:
                return Reply(
                    body if isinstance(body, bytes) else json.dumps(body).encode()
                )
        raise HTTPError(request.full_url, 404, "missing", {}, None)  # type: ignore[arg-type]

    return open_


def client(replies: dict[str, Any], seen: list[Any]) -> jenkins.Client:
    return jenkins.Client(BASE, "reader", "top-secret", server(replies, seen))


def test_given_a_failed_build_then_its_status_names_stages_and_tests() -> None:
    seen: list[Any] = []
    text = client(
        {
            "/12/api/json": {"result": "FAILURE", "building": False},
            "/12/wfapi/describe": {
                "stages": [
                    {"name": "Build", "status": "SUCCESS"},
                    {"name": "Test", "status": "FAILED"},
                ]
            },
            "/12/testReport/api/json": {
                "suites": [
                    {
                        "cases": [
                            {"className": "a.B", "name": "ok", "status": "PASSED"},
                            {
                                "className": "a.B",
                                "name": "breaks",
                                "status": "REGRESSION",
                                "errorDetails": "expected 1 token=abc",
                            },
                        ]
                    }
                ]
            },
        },
        seen,
    ).status(f"{BASE}/job/app/12")
    assert "FAILURE" in text
    assert "Failed stage: Test" in text and "stage: Build" not in text
    assert "a.B breaks: expected 1 token=[hidden]" in text and "a.B ok" not in text
    assert all(request.get_method() == "GET" for request in seen)
    assert "top-secret" not in text


def test_given_a_running_build_without_reports_then_still_answered() -> None:
    replies = {"/12/api/json": {"result": None, "building": True}}
    assert "still running" in client(replies, []).status(f"{BASE}/job/app/12")


def test_given_a_long_log_then_only_its_end_or_the_matches_are_shown() -> None:
    body = "\n".join(f"line {i}" for i in range(5000)).encode()
    reader = client({"/consoleText": body}, [])
    tail = reader.log(f"{BASE}/job/app/12", 3, "")
    assert tail.splitlines()[-3:] == ["line 4997", "line 4998", "line 4999"]
    reader = client({"/consoleText": body}, [])
    found = reader.log(f"{BASE}/job/app/12", 50, "line 77")
    assert "line 77" in found and "line 100\n" not in found


def test_given_a_huge_log_then_memory_stays_bounded() -> None:
    body = b"x" * 100 + b"\n" + b"y" * (jenkins.KEPT + 500)
    kept = client({"/consoleText": body}, []).fetch(f"{BASE}/job/app/12/consoleText")
    assert len(kept) <= jenkins.KEPT + jenkins.CHUNK


def test_given_a_redirect_then_the_token_is_not_sent_on() -> None:
    handler = jenkins.NoRedirect()
    with pytest.raises(ValueError, match="redirect"):
        handler.redirect_request(None, None, 302, "", {}, "https://evil.test")


@pytest.mark.parametrize(
    ("packs", "level"), [([], "allow"), (["jenkins"], "block"), (["jenkins"], "ask")]
)
def test_given_no_permission_then_nothing_is_read(packs: list[str], level: str) -> None:
    profile = {"packs": packs, "permissions": {"jenkins.view": level}}
    with pytest.raises(ValueError, match="jenkins.view"):
        jenkins.require(profile)
    jenkins.require({"packs": ["jenkins"], "permissions": {"jenkins.view": "allow"}})


def test_given_no_terminal_then_setup_refuses(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="yourself"):
        jenkins.setup(tmp_path, lambda _: "x", interactive=False)


def test_given_setup_then_the_token_never_passes_through_ff(tmp_path: Path) -> None:
    calls: list[list[str]] = []
    answers = iter([BASE + "/", "reader"])
    jenkins.setup(tmp_path, lambda _: next(answers), interactive=True, run=calls.append)
    saved = json.loads((tmp_path / "local/jenkins.json").read_text())
    assert saved == {"url": BASE, "user": "reader"}
    assert calls[0][-1] == "-w"
