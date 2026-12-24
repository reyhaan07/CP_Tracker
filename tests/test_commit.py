"""commit.sh against real git repositories."""

import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "commit.sh"


def git(folder, *args):
    return subprocess.run(["git", "-C", str(folder), *args], check=True, text=True,
                          capture_output=True).stdout.strip()


@pytest.fixture
def repos(tmp_path, monkeypatch):
    for who in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{who}_NAME", "t")
        monkeypatch.setenv(f"GIT_{who}_EMAIL", "t@example.com")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    remote, runner, laptop = (tmp_path / n for n in ("remote.git", "runner", "laptop"))
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(remote))
    git(tmp_path, "clone", "-q", str(remote), str(laptop))
    git(laptop, "checkout", "-q", "-b", "main")
    (laptop / "README.md").write_text("hi")
    git(laptop, "add", ".")
    git(laptop, "commit", "-qm", "first")
    git(laptop, "push", "-q", "-u", "origin", "main")
    git(tmp_path, "clone", "-q", "--depth", "1", f"file://{remote}", str(runner))  # as actions/checkout does
    return remote, runner, laptop


def run(folder):
    return subprocess.run(["bash", str(SCRIPT)], cwd=folder, text=True, capture_output=True,
                          env=os.environ | {"FOLDER": "cp-tracker", "MESSAGE": "Log 1 solved problem"})


def test_nothing_new_makes_no_commit(repos):
    remote, runner, _ = repos
    assert "Nothing new" in run(runner).stdout
    assert git(remote, "rev-list", "--count", "main") == "1"


def test_a_push_from_the_laptop_in_the_meantime_is_no_conflict(repos):
    remote, runner, laptop = repos
    (laptop / "README.md").write_text("changed while the tracker ran")
    git(laptop, "commit", "-qam", "laptop")
    git(laptop, "push", "-q")

    (runner / "cp-tracker").mkdir()
    (runner / "cp-tracker" / "solved.csv").write_text("row\n")
    (runner / "unrelated.txt").write_text("not ours to commit")
    result = run(runner)

    assert result.returncode == 0, result.stdout + result.stderr
    assert git(remote, "log", "--format=%s", "main").splitlines() == ["Log 1 solved problem", "laptop", "first"]
    assert git(remote, "show", "--format=", "--name-only", "main") == "cp-tracker/solved.csv"


def test_a_refused_push_names_the_missing_permission(repos):
    remote, runner, _ = repos
    hook = remote / "hooks" / "pre-receive"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text("#!/bin/sh\nexit 1\n")
    hook.chmod(0o755)
    (runner / "cp-tracker").mkdir()
    (runner / "cp-tracker" / "solved.csv").write_text("row\n")
    result = run(runner)
    assert result.returncode == 1
    assert "contents: write" in result.stdout
