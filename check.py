#!/usr/bin/env python3
"""The tests of your STUDENT blocks, from any folder.

    python3 check.py 1.3                                   in the folder of the lab
    ros2 run ohm_kalman_localization check.py 1.3          anywhere, after colcon build --symlink-install

    check.py 1.3     the tests of block 1.3, with what went wrong
    check.py 1       every block of task 1: empty, passes or fails
    check.py         every block of the lab
"""
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

PACKAGE = "ohm_kalman_localization"
TESTS = os.path.join("test", "test_filter.py")
EMPTY = re.compile(r'raise NotImplementedError\("STUDENT ([\dZ]+\.\d+)"\)')
NAME = re.compile(r"test_task([\dZ]+)_(\d+)?")


def find_root() -> str:
    """The folder of the lab: next to this file (also via the symlink in install/), else in src/ of the workspace."""
    here = os.path.dirname(os.path.realpath(__file__))
    if os.path.exists(os.path.join(here, TESTS)):
        return here
    try:                                       # ros2 run without --symlink-install: install/<package> -> src/
        from ament_index_python.packages import get_package_prefix
        workspace = os.path.dirname(os.path.dirname(get_package_prefix(PACKAGE)))
        for folder, dirs, files in os.walk(os.path.join(workspace, "src")):
            dirs[:] = [d for d in dirs if not d.startswith(".") and folder.count(os.sep) - workspace.count(os.sep) < 3]
            if "COLCON_IGNORE" in files:
                dirs[:] = []
            elif "package.xml" in files and os.path.exists(os.path.join(folder, TESTS)):
                with open(os.path.join(folder, "package.xml"), encoding="utf-8") as handle:
                    if f"<name>{PACKAGE}</name>" in handle.read():
                        return folder
    except Exception:
        pass
    sys.exit(f"The folder of the lab is not found. Run  python3 check.py  in the folder {PACKAGE}, or build it\n"
             f"(colcon build --symlink-install --packages-select {PACKAGE}) and source install/setup.bash.")


def empty_blocks(root: str) -> dict:
    """{block: 'file:line'} of every block that still has its raise NotImplementedError."""
    found = {}
    folder = os.path.join(root, "student")
    for name in sorted(os.listdir(folder)):
        if name.endswith(".py"):
            with open(os.path.join(folder, name), encoding="utf-8") as handle:
                for number, line in enumerate(handle, 1):
                    match = EMPTY.search(line)
                    if match:
                        found[match[1]] = f"student/{name}:{number}"
    return found


def pytest(root: str, keyword: str, *extra) -> int:
    command = [sys.executable, "-m", "pytest", TESTS, "-q", "-p", "no:cacheprovider", "-k", keyword, *extra]
    return subprocess.run(command, cwd=root).returncode


def results(root: str) -> list:
    """(test name, 'passed' | 'failed' | 'skipped') of every test in TESTS."""
    with tempfile.TemporaryDirectory() as tmp:
        report = os.path.join(tmp, "report.xml")
        subprocess.run([sys.executable, "-m", "pytest", TESTS, "-q", "-p", "no:cacheprovider",
                        f"--junitxml={report}"], cwd=root, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if not os.path.exists(report):
            return []
        out = []
        for case in ET.parse(report).iter("testcase"):
            state = "passed"
            for child in case:
                if child.tag in ("failure", "error"):
                    state = "failed"
                elif child.tag == "skipped" and state == "passed":
                    state = "skipped"
            out.append((case.get("name"), state))
        return out


def overview(root: str, task: str = None) -> int:
    """One line per block (and per task, for the tests of all blocks together)."""
    empty = empty_blocks(root)
    groups = {}
    for name, state in results(root):
        match = NAME.match(name)
        if not match:
            continue
        key = f"{match[1]}.{match[2]}" if match[2] else f"task {match[1]}"
        groups.setdefault(key, []).append(state)
    for block in empty:
        groups.setdefault(block, [])
    keys = [k for k in groups if task is None or k.split(".")[0] == task or k == f"task {task}"]
    if not keys:
        print(f"No block of task {task}.")
        return 0
    order = lambda k: (k.replace("task ", "").split(".")[0], k.startswith("task"), k)   # noqa: E731
    print(f"{'STUDENT':9s}{'state':10s}tests")
    ok = True
    for key in sorted(keys, key=order):
        states = groups[key]
        passed, skipped = states.count("passed"), states.count("skipped")
        if key in empty:
            state, note = "empty", f"raise NotImplementedError in {empty[key]}"
        elif skipped and passed + skipped == len(states):
            state, note = "skipped", f"{skipped} need ROS 2: source install/setup.bash"
        elif passed == len(states):
            state, note = "passes", f"{passed} of {len(states)}"
        else:
            state, note = "fails", f"{passed} of {len(states)} pass"
        ok = ok and state in ("passes", "skipped")
        print(f"{key:9s}{state:10s}{note}" + ("   (all blocks together)" if key.startswith("task") else ""))
    if not ok:
        print("\nDetails of one block:  python3 check.py 1.3   (or ros2 run "
              f"{PACKAGE} check.py 1.3)")
    return 0


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    root = find_root()
    if not args:
        return overview(root)
    what = args[0].removeprefix("STUDENT").strip().upper()
    if re.fullmatch(r"[\dZ]+", what):
        return overview(root, what)
    if not re.fullmatch(r"[\dZ]+\.\d+", what):
        sys.exit(f"Which block? e.g.  python3 check.py 1.3  or a whole task:  python3 check.py 1  (not '{args[0]}')")
    empty = empty_blocks(root)
    if what in empty:
        print(f"STUDENT {what} is still empty: {empty[what]} still has its raise NotImplementedError.\n"
              f"Put your code in its place, then check again. Stuck?  python3 hint.py {what}")
        return 0
    task, number = what.split(".")
    code = pytest(root, f"task{task}_{number}", "--tb=short")
    if code == 5:
        print(f"STUDENT {what} has no test of its own: the handout says how to check it.")
        return 0
    verdict = "all tests pass." if code == 0 else \
        f"not yet. The lines with E say what is wrong; python3 hint.py {what} helps."
    print(f"\nSTUDENT {what}: {verdict}")
    return 0                                   # 0 also for a failing test: ros2 run would add a message of its own


if __name__ == "__main__":
    sys.exit(main())
