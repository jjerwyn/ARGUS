"""#73: capture_px4_stall.sh with stub px4-* commands and a fake px4 process."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "capture_px4_stall.sh"

pytestmark = pytest.mark.skipif(
    not Path("/proc/self/task").is_dir() or sys.platform == "win32",
    reason="needs /proc",
)


def stub(bin_dir: Path, name: str, body: str) -> None:
    path = bin_dir / name
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(0o755)


@pytest.fixture
def env(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    stub(bin_dir, "px4-listener", 'echo "battery $*"')
    stub(bin_dir, "px4-work_queue", "echo wq-ok; exit 1")  # a failing probe
    stub(bin_dir, "px4-perf", "echo perf-ok")
    sleeper = shutil.which("sleep")
    assert sleeper
    (bin_dir / "px4").symlink_to(sleeper)  # a process whose comm is "px4"
    return {
        **os.environ,
        "ARGUS_DEPS": str(tmp_path / "no-deps"),
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
    }, bin_dir


def run(env, tmp_path, *args):
    return subprocess.run(
        ["bash", str(SCRIPT), *args], env=env, capture_output=True, text=True, timeout=60
    )


def test_captures_all_probes_and_proc_stat(env, tmp_path):
    env, bin_dir = env
    fake = subprocess.Popen([str(bin_dir / "px4"), "30"])
    try:
        result = run(env, tmp_path, str(tmp_path / "run"))
    finally:
        fake.kill()
        fake.wait()
    assert result.returncode == 0, result.stderr
    (out,) = (tmp_path / "run").glob("stall-*")
    assert (out / "battery_status.txt").read_text().startswith("battery battery_status")
    assert "perf-ok" in (out / "perf.txt").read_text()
    # a failing probe is noted and does not stop the others
    wq = (out / "work_queue.txt").read_text()
    assert "wq-ok" in wq and "failed (exit 1)" in wq
    stat = (out / "proc-stat.txt").read_text()
    assert stat.startswith(f"{fake.pid} (px4)")


def test_no_px4_process_still_writes_probes(env, tmp_path):
    env, _ = env
    result = run(env, tmp_path, str(tmp_path / "run"))
    assert result.returncode == 0, result.stderr
    (out,) = (tmp_path / "run").glob("stall-*")
    assert "no px4 process" in (out / "proc-stat.txt").read_text()
    assert "perf-ok" in (out / "perf.txt").read_text()


def test_requires_run_dir(env, tmp_path):
    env, _ = env
    assert run(env, tmp_path).returncode != 0
