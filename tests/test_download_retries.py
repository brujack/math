"""CI downloads must outlast a short outage of the server they come from.

GitHub's file server answered 503 for longer than pip's default 8 seconds and turned an
ai-config job red before any test ran (ai-config#449). Eight pip retries and six curl
retries each give up after about a minute. curl's `--retry` alone gives up at once on a
refused or dropped connection; `--retry-all-errors` covers those too.
"""

import re
import tempfile
import unittest
from pathlib import Path

import yaml

_REPO = Path(__file__).resolve().parents[1]
_CURL = "curl -fsSL --retry 6 --retry-all-errors "
_PIP = re.compile(r"(?<![\w.-])pip(?:3(?:\.\d+)?)?(?![\w./-])")

# The push gate in ai-config binds its exception for this pull_request_target workflow to
# the file's exact contents, so every edit needs the operator to approve it again. Add
# PIP_RETRIES the next time the file changes for another reason, and remove this entry.
_WITHOUT_PIP_RETRIES = {"mutation-gate-items.yml"}


def _ci_files(root: Path) -> list[Path]:
    """Every workflow and composite action under root's .github."""
    files = [*root.glob(".github/workflows/*"), *root.glob(".github/actions/**/*")]
    return sorted(f for f in files if f.suffix in {".yml", ".yaml"})


def _run_scripts(node: object) -> list[str]:
    """Every `run:` script of a workflow or a composite action."""
    if isinstance(node, list):
        return [script for item in node for script in _run_scripts(item)]
    if not isinstance(node, dict):
        return []
    scripts = [node["run"]] if isinstance(node.get("run"), str) else []
    return scripts + [s for value in node.values() for s in _run_scripts(value)]


def _commands(script: str) -> list[str]:
    """Each command of a script, continued lines joined and comments removed. apt-get
    commands are left out: they may name curl or pip as a package."""
    commands = [
        command.strip() + " "
        for line in script.replace("\\\n", " ").splitlines()
        for command in re.split(r"[;&|]+", re.sub(r"(^|\s)#.*", "", line))
    ]
    return [c for c in commands if not re.match(r"(sudo )?apt-get ", c)]


def _workflow_commands(text: str) -> list[str]:
    return [c for s in _run_scripts(yaml.safe_load(text)) for c in _commands(s)]


def _pip_without_retries(text: str) -> bool:
    """True if the workflow calls pip and does not set PIP_RETRIES exactly once, for all
    of its jobs."""
    env = yaml.safe_load(text).get("env") or {}
    once = len(re.findall(r"(?m)^[^#\n]*\bPIP_RETRIES\b", text)) == 1
    calls = [c for c in _workflow_commands(text) if _PIP.search(c)]
    return bool(calls) and not (once and env.get("PIP_RETRIES") == "8")


def _downloads_without_retries(commands: list[str]) -> list[str]:
    """Every use of wget, and of curl unless it starts with the retry flags."""
    return [
        re.sub(r"\s+", " ", command).strip()
        for command in commands
        if re.search(r"\bwget\b", command)
        or len(re.findall(r"\bcurl\b", command))
        != re.sub(r"\s+", " ", command).count(_CURL)
    ]


def _steps(run: str) -> str:
    return yaml.safe_dump({"jobs": {"a": {"steps": [{"run": run}]}}})


class DownloadRetriesTest(unittest.TestCase):
    def test_every_workflow_that_uses_pip_sets_its_retries(self) -> None:
        found = {
            path.name
            for path in _ci_files(_REPO)
            if _pip_without_retries(path.read_text(encoding="utf-8"))
        }
        self.assertEqual(found, _WITHOUT_PIP_RETRIES)

    def test_every_curl_download_in_ci_retries(self) -> None:
        downloads = 0
        for path in _ci_files(_REPO):
            commands = _workflow_commands(path.read_text(encoding="utf-8"))
            downloads += sum("curl" in c for c in commands)
            with self.subTest(path=path.name):
                self.assertEqual(_downloads_without_retries(commands), [])
        self.assertGreaterEqual(downloads, 4)

    def test_the_actionlint_installer_retries(self) -> None:
        text = (_REPO / "scripts/install-actionlint.sh").read_text(encoding="utf-8")
        commands = _commands(text)
        self.assertTrue(any(_CURL in c for c in commands))
        self.assertEqual(_downloads_without_retries(commands), [])

    def test_every_workflow_and_action_file_is_read(self) -> None:
        names = [
            ".github/actions/a/action.yml",
            ".github/actions/a/b/action.yaml",
            ".github/workflows/w.yaml",
            ".github/workflows/w.yml",
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in [*names, ".github/workflows/README.md", "other/x.yml"]:
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).touch()
            found = [str(f.relative_to(root)) for f in _ci_files(root)]
        self.assertEqual(sorted(found), sorted(names))

    def test_missing_pip_retries_are_found(self) -> None:
        pip = _steps("pip install a==1.0")
        right = "env: {PIP_RETRIES: '8'}\n"
        for text, missing in (
            (_steps("make  # not pip install"), False),
            (_steps("pip-audit --strict"), False),
            (_steps("echo python3-pip"), False),
            (_steps("sudo apt-get install -y python3-pip"), False),
            (pip + right, False),
            ("# PIP_RETRIES is explained here\n" + pip + right, False),
            (pip, True),
            (_steps("python3 -m pip install a==1.0"), True),
            (_steps("x && pip3 install a==1.0"), True),
            (_steps("pip --timeout 60 install a==1.0"), True),
            (_steps("pip download a==1.0"), True),
            (yaml.safe_dump({"runs": {"steps": [{"run": "pip install a"}]}}), True),
            (pip + "env: {PIP_RETRIES: '5'}\n", True),
            (pip + right + "x: {env: {PIP_RETRIES: '0'}}\n", True),
        ):
            with self.subTest(text=text):
                self.assertIs(_pip_without_retries(text), missing)

    def test_missing_download_retries_are_found(self) -> None:
        for script in (
            _CURL + "-o f u",
            _CURL + "\\\n  -o f u",
            "curl -fsSL \\\n  --retry 6 \\\n  --retry-all-errors -o f u",
            "# curl u",
            "sudo apt-get install -y curl jq",
        ):
            with self.subTest(script=script):
                self.assertEqual(_downloads_without_retries(_commands(script)), [])
        for script in (
            "curl -fsSL -o f u",
            "curl -fsSL \\\n  -o f u",
            "curl u | tar xz",
            "curl -fsSL --retry 6 -o f u",
            _CURL + "-o f u && curl u",
            _CURL + '-o f "$(curl u)"',
            _CURL + "-o f u; curl u",
            "apt-get update | curl u",
            "apt-get update; curl u",
            "sudo curl u",
            "wget u",
            "sudo apt-get install -y curl && curl u",
        ):
            with self.subTest(script=script):
                found = _downloads_without_retries(_commands(script))
                self.assertEqual(len(found), 1)


if __name__ == "__main__":
    unittest.main()
