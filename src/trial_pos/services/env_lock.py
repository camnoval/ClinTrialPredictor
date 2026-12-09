"""The environment lock (D-122, 2026-12-07): the project .venv, pinned.

numpy moved from 2.3.0 to 2.5.2 between the served training run and D-121's reproduction,
unrecorded. The lock file lists the Python version and every installed distribution with its
version; the gate compares the running .venv with it and is RED on any difference. Changing
the environment is then a deliberate act: rewrite the lock with scripts/lock_env.py --write
and log the decision.

The lock is written and read through importlib.metadata, never pip freeze: freeze leaves out
some distributions by default, so a lock from it would not match the check."""
from __future__ import annotations

import importlib.metadata as md
import platform
import re

LOCK_FILE = "requirements-lock.txt"
PYTHON_PREFIX = "# python "
# Not compared: the project itself (an editable install of this repo, versioned by git) and
# the installer (its upgrades change no result).
UNPINNED = frozenset({"trial-pos", "pip"})
_PIN = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)==([^\s;#]+)$")


class LockError(ValueError):
    """A lock line this module cannot read: fail closed rather than skip it."""


def normalize(name: str) -> str:
    """PEP 503: 'Jinja2', 'jinja_2' and 'jinja.2' are one distribution."""
    return re.sub(r"[-_.]+", "-", name).lower()


def parse_lock(text: str) -> tuple:
    """-> (python version or None, {normalized name: (name, version)})."""
    python, pins = None, {}
    for raw in text.splitlines():
        line = raw.strip().lstrip("\ufeff")
        if line.startswith(PYTHON_PREFIX):
            python = line[len(PYTHON_PREFIX):].strip()
        elif not line or line.startswith("#"):
            continue
        else:
            m = _PIN.match(line)
            if not m:
                raise LockError(f"unreadable lock line {line!r}")
            key = normalize(m.group(1))
            if key in pins:
                raise LockError(f"{m.group(1)} pinned twice")
            pins[key] = (m.group(1), m.group(2))
    return python, pins


def installed() -> dict:
    """{normalized name: (name, version)} of the running interpreter, without UNPINNED. A
    distribution installed twice is reported as two versions joined by ' + '."""
    out = {}
    for d in md.distributions():
        name = d.metadata["Name"]
        if not name or normalize(name) in UNPINNED:
            continue
        key = normalize(name)
        if key in out and out[key][1] != d.version:
            out[key] = (name, DOUBLE_INSTALL.join(sorted({out[key][1], d.version})))
        else:
            out[key] = (name, d.version)
    return out


DOUBLE_INSTALL = " + "


def double_installs(current: dict) -> list:
    """Distributions installed twice at different versions: which one imports depends on the
    path order, so the environment is ambiguous and no lock may be written from it."""
    return sorted(f"{n} {v}" for n, v in current.values() if DOUBLE_INSTALL in v)


def python_version() -> str:
    return platform.python_version()


def drift(lock_python, lock_pins: dict, python: str, current: dict) -> list:
    """-> sorted findings; empty when the environment matches the lock exactly."""
    out = []
    if lock_python != python:
        out.append(f"python {lock_python} in the lock, {python} running")
    for key in sorted(set(lock_pins) | set(current)):
        if key not in current:
            out.append(f"missing: {lock_pins[key][0]}=={lock_pins[key][1]}")
        elif key not in lock_pins:
            out.append(f"not in the lock: {current[key][0]}=={current[key][1]}")
        elif lock_pins[key][1] != current[key][1]:
            out.append(f"changed: {current[key][0]} {lock_pins[key][1]} -> {current[key][1]}")
    return out


def render(python: str, pins: dict, note: str) -> str:
    """The lock file's text: a header, the Python version, then name==version sorted.
    Raises LockError when a distribution is installed twice (fail closed)."""
    doubled = double_installs(pins)
    if doubled:
        raise LockError("installed twice, uninstall one copy first: " + "; ".join(doubled))
    lines = [f"# {LOCK_FILE}: the project .venv, pinned (D-122). Written by "
             "scripts/lock_env.py --write;", "# never edit by hand.", f"# {note}",
             f"{PYTHON_PREFIX}{python}"]
    lines += [f"{n}=={v}" for _, (n, v) in sorted(pins.items())]
    return "\n".join(lines) + "\n"


def gate_findings(venv_exists: bool, in_venv: bool, lock_text, python: str,
                  current: dict) -> tuple:
    """The gate's environment check -> (note to print, reasons the gate is RED).

    No project .venv (the sandbox): nothing to check, never RED. A .venv that the gate is NOT
    running in: RED, because a run under another interpreter (conda base, 2026-12-06) proves
    nothing about the locked one. In the .venv: RED on a missing lock or on any drift."""
    if not venv_exists:
        return "environment lock: no project .venv here; not checked", []
    if not in_venv:
        return ("environment lock: NOT the project .venv",
                [r"run the gate with the project interpreter: .venv\Scripts\python.exe "
                 r"scripts\run_checks.py"])
    if lock_text is None:
        return ("environment lock: none",
                [f"no {LOCK_FILE}: write it with scripts/lock_env.py --write"])
    lock_python, pins = parse_lock(lock_text)
    found = drift(lock_python, pins, python, current)
    note = f"environment lock: {len(pins)} pinned, python {lock_python}"
    return note, [f"environment differs from {LOCK_FILE}: " + "; ".join(found)] if found else []
