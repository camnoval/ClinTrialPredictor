"""The gate runs pytest when it is installed (the owner's machine) and tests/_run_stdlib.py
when it is not (the assistant's sandbox). pytest collects EVERY callable whose name starts with
'test', imported ones included; the stdlib runner only 'test_*' functions defined in the file.
A helper named 'tested_...' imported into a test module passed in the sandbox and errored
under pytest (2026-11-16). This test makes the stdlib gate fail on the same thing."""
from __future__ import annotations

import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
PYTEST_FUNCTION_PREFIX, PYTEST_CLASS_PREFIX, RUNNER_PREFIX = "test", "Test", "test_"


def collection_mismatches(path: Path) -> list:
    """Names in a test module that pytest would collect and the stdlib runner would not."""
    spec = importlib.util.spec_from_file_location(f"_collect_{path.stem}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    out = []
    for name, obj in vars(mod).items():
        own = getattr(obj, "__module__", None) == mod.__name__
        if isinstance(obj, type) and name.startswith(PYTEST_CLASS_PREFIX):
            out.append(name)
        elif (callable(obj) and name.startswith(PYTEST_FUNCTION_PREFIX)
              and not (name.startswith(RUNNER_PREFIX) and own)):
            out.append(name)
    return sorted(out)


def test_every_test_module_collects_the_same_under_pytest_and_the_stdlib_runner():
    bad = {p.name: collection_mismatches(p) for p in sorted(HERE.glob("test_*.py"))
           if p.name != Path(__file__).name}
    assert not any(bad.values()), {k: v for k, v in bad.items() if v}
