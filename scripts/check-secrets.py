"""Check Git history and publishable working files without reading ignored secrets."""

import os
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
FLAGS = ["--config", str(ROOT / ".gitleaks.toml"), "--redact=100", "--no-banner"]


def main():
    tracked = subprocess.check_output(
        ["git", "ls-files", "-z", "-c", "-o", "--exclude-standard"], cwd=ROOT,
    ).split(b"\0")
    history = subprocess.run(
        ["gitleaks", "git", "--log-opts=--all", *FLAGS, "."], cwd=ROOT, check=False,
    )
    with TemporaryDirectory(prefix="weather-secret-scan-") as directory:
        snapshot = Path(directory)
        for raw in sorted(set(tracked) - {b""}):
            relative = Path(os.fsdecode(raw))
            source = ROOT / relative
            if source.is_symlink() or not source.is_file():
                continue
            target = snapshot / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
        working = subprocess.run(["gitleaks", "dir", *FLAGS, str(snapshot)], cwd=ROOT, check=False)
    return history.returncode or working.returncode


if __name__ == "__main__":
    raise SystemExit(main())
