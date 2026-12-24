"""Read a build's result and log from Jenkins. It can only send GET requests."""

import argparse
import base64
import json
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote, unquote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .install import approved, write
from .policy import decision

SERVICE = "ff-jenkins"
CHUNK = 65_536
KEPT = 4_000_000
LONGEST_LINE = 500
BUILD = re.compile(
    r"((?:/job/[^/]+)+/(?:\d+|lastBuild|lastCompletedBuild|lastFailedBuild|lastUnsuccessfulBuild))"
    r"(?:/(?:console|consoleText|consoleFull|display/redirect|testReport|pipeline-overview)?/?)?"
)
BLUE = re.compile(
    r"/blue/organizations/[^/]+/([^/]+)/detail/([^/]+)/(\d+)(?:/[\w/-]*)?"
)
HIDDEN = "[hidden]"
CLEANUPS = (
    (re.compile(r"\x1b\[8m.*?\x1b\[0m", re.DOTALL), ""),
    (re.compile(r"\x1b\[[0-9;?]*[A-Za-z]"), ""),
    (
        re.compile(
            r"-----BEGIN [^-]*PRIVATE KEY-----.*?(?:-----END [^-]*-----|\Z)", re.DOTALL
        ),
        HIDDEN,
    ),
    (re.compile(r"(?i)(authorization\s*[:=]\s*)[^\n]+"), r"\1" + HIDDEN),
    (
        re.compile(
            r"(?i)([\w.-]*(?:password|passwd|pwd|secret|token|api[_-]?key|credential)[\w.-]*[\"']?\s*[:=]\s*)"
            r"(?:\"[^\"\n]*\"|'[^'\n]*'|[^\s,;&]+)"
        ),
        r"\1" + HIDDEN,
    ),
    (re.compile(r"://[^/\s:@]+:[^/\s@]+@"), f"://{HIDDEN}@"),
    (re.compile(r"\beyJ[\w-]+\.[\w-]+\.[\w-]*"), HIDDEN),
    (re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"), HIDDEN),
    (re.compile(r"\bgh[pousr]_\w{20,}"), HIDDEN),
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[email]"),
)


def clean(text: str) -> str:
    """Drop terminal codes, and hide what looks like a secret or an email."""
    for pattern, replacement in CLEANUPS:
        text = pattern.sub(replacement, text)
    return text


def build_url(base: str, url: str) -> str:
    """The build a link points at. Anything else on the server is refused."""
    root, link = urlsplit(base), urlsplit(url)
    if (
        link.scheme != "https"
        or (link.scheme, link.netloc) != (root.scheme, root.netloc)
        or not link.path.startswith(root.path + "/")
        or ".." in unquote(unquote(link.path))
    ):
        raise ValueError("This link is not on your Jenkins server")
    path = link.path[len(root.path) :]
    if blue := BLUE.fullmatch(path):
        names = unquote(blue[1]).split("/")
        branch = unquote(blue[2])
        if branch != names[-1]:
            names.append(quote(branch, safe=""))
        path = "".join("/job/" + quote(name, safe="") for name in names) + "/" + blue[3]
    build = BUILD.fullmatch(path)
    if not build:
        raise ValueError("This link does not point at a build")
    return base + build[1]


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *_: Any) -> None:
        raise ValueError(
            "Jenkins answered with a redirect, usually to a login page. Check the address and the token"
        )


class Client:
    def __init__(
        self, base: str, user: str, token: str, open_: Callable[..., Any] | None = None
    ) -> None:
        self.base = base
        self.header = "Basic " + base64.b64encode(f"{user}:{token}".encode()).decode()
        self.open = open_ or build_opener(NoRedirect()).open

    def fetch(self, url: str) -> bytes:
        """The end of the answer, so a huge log does not fill the memory."""
        request = Request(url, headers={"Authorization": self.header}, method="GET")
        kept = b""
        with self.open(request, timeout=30) as reply:
            while chunk := reply.read(CHUNK):
                kept = (kept + chunk)[-KEPT:]
        return kept

    def report(self, url: str) -> dict[str, Any]:
        """A report that a build may not have."""
        try:
            data = json.loads(self.fetch(url))
        except HTTPError as error:
            if error.code == 404:
                return {}
            raise
        except json.JSONDecodeError:
            return {}
        return data if isinstance(data, dict) else {}

    def status(self, build: str) -> str:
        data = json.loads(self.fetch(build + "/api/json?tree=result,building"))
        result = "still running" if data.get("building") else data.get("result")
        lines = [f"Build: {result}"]
        for stage in self.report(build + "/wfapi/describe").get("stages", []):
            if stage.get("status") not in {"SUCCESS", "NOT_EXECUTED", "IN_PROGRESS"}:
                lines.append(f"Failed stage: {stage.get('name')}")
        tree = "?tree=suites[cases[className,name,status,errorDetails]]"
        report = self.report(build + "/testReport/api/json" + tree)
        for case in (c for s in report.get("suites", []) for c in s.get("cases", [])):
            if case.get("status") in {"FAILED", "REGRESSION"}:
                why = " ".join((case.get("errorDetails") or "no message").split())
                lines.append(
                    f"Failed test: {case.get('className')} {case.get('name')}: {why[:LONGEST_LINE]}"
                )
        return clean("\n".join(lines))

    def log(self, build: str, lines: int, search: str) -> str:
        text = clean(self.fetch(build + "/consoleText").decode(errors="replace"))
        rows = [row[:LONGEST_LINE] for row in text.splitlines()]
        if search:
            near = sorted(
                {
                    j
                    for i, row in enumerate(rows)
                    if search.casefold() in row.casefold()
                    for j in range(max(0, i - 3), min(len(rows), i + 8))
                }
            )
            rows = [rows[i] for i in near]
        return "\n".join(rows[-lines:])


def require(profile: dict[str, Any]) -> None:
    if (
        "jenkins" not in profile.get("packs", [])
        or decision(profile["permissions"], "jenkins.view") != "allow"
    ):
        raise ValueError("The applied policy does not allow jenkins.view")


def keychain_token(user: str) -> str:
    found = subprocess.run(
        ["security", "find-generic-password", "-s", SERVICE, "-a", user, "-w"],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    if found.returncode:
        raise ValueError("No Jenkins token in the Keychain. Run the setup yourself")
    return found.stdout.strip()


def setup(
    repo: Path,
    ask: Callable[[str], str],
    interactive: bool,
    run: Callable[[list[str]], object] = lambda command: subprocess.run(
        command, check=True
    ),
) -> None:
    if not interactive:
        raise ValueError("Run this yourself in a terminal. It asks for your token")
    base = (
        ask("Address of Jenkins, such as https://ci.example.com: ").strip().rstrip("/")
    )
    link = urlsplit(base)
    if link.scheme != "https" or not link.hostname or link.username or link.query:
        raise ValueError("Expected a plain https address")
    user = ask("Jenkins user, best a separate one that can only read: ").strip()
    if not user or not user.isprintable():
        raise ValueError("Expected a user name")
    print("In Jenkins open your user, then Security, and add an API token.")
    print("macOS now asks for it and keeps it in the Keychain. FF never sees it here.")
    run(["security", "add-generic-password", "-U", "-s", SERVICE, "-a", user, "-w"])
    write(repo / "local/jenkins.json", json.dumps({"url": base, "user": user}) + "\n")
    print("Saved. Try it with: python3 -m scripts.jenkins status BUILD_LINK")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("setup", help="save the address and your token, run by you")
    status = commands.add_parser("status", help="result, failed stages, failed tests")
    log = commands.add_parser("log", help="the end of the log, or lines near a word")
    for command in (status, log):
        command.add_argument("url", help="link to the build, as shown on the check")
    log.add_argument("--lines", type=int, default=150)
    log.add_argument("--search", default="")
    args = parser.parse_args()
    repo = Path(__file__).resolve().parent.parent
    if args.action == "setup":
        setup(repo, input, sys.stdin.isatty())
        return
    require(approved(Path.home()))
    path = repo / "local/jenkins.json"
    if not path.is_file():
        raise ValueError("Jenkins is not set up. Run the setup yourself")
    saved = json.loads(path.read_text())
    build = build_url(saved["url"], args.url)
    client = Client(saved["url"], saved["user"], keychain_token(saved["user"]))
    if args.action == "status":
        print(client.status(build))
    else:
        print(client.log(build, max(1, min(args.lines, 1000)), args.search))


if __name__ == "__main__":
    try:
        main()
    except HTTPError as error:
        sys.exit(f"Stopped. Jenkins answered {error.code}.")
    except URLError as error:
        sys.exit(f"Stopped. Could not reach Jenkins: {error.reason}")
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        sys.exit(f"Stopped. {error}")
