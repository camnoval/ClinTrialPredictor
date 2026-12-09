"""D-122 (2026-12-07): the project .venv is locked; any drift turns the gate RED."""
from __future__ import annotations

from trial_pos.services import env_lock as E

PINS = {"numpy": ("numpy", "2.5.2"), "scikit-learn": ("scikit-learn", "1.9.0"),
        "jinja2": ("Jinja2", "3.1.6")}


def test_render_and_parse_round_trip():
    text = E.render("3.13.0", PINS, "first lock")
    assert E.parse_lock(text) == ("3.13.0", PINS)
    assert text.index("Jinja2==") < text.index("numpy==") < text.index("scikit-learn==")


def test_names_compare_by_pep_503():
    assert E.normalize("Jinja2") == E.normalize("jinja2")
    assert E.normalize("scikit_learn") == E.normalize("Scikit.Learn") == "scikit-learn"
    assert "trial-pos" in E.UNPINNED and E.normalize("trial_pos") == "trial-pos"


def test_drift_names_every_difference():
    assert E.drift("3.13.0", PINS, "3.13.0", dict(PINS)) == []
    now = {**PINS, "numpy": ("numpy", "2.6.0"), "tabpfn": ("tabpfn", "2.1.0")}
    del now["jinja2"]
    assert E.drift("3.13.0", PINS, "3.13.1", now) == [
        "python 3.13.0 in the lock, 3.13.1 running", "missing: Jinja2==3.1.6",
        "changed: numpy 2.5.2 -> 2.6.0", "not in the lock: tabpfn==2.1.0"]


def test_an_unreadable_or_doubled_lock_line_fails_closed():
    for bad in ("numpy>=2\n", "-e git+https://x#egg=y\n", "numpy==1\nNumPy==2\n"):
        try:
            E.parse_lock(bad)
        except E.LockError:
            continue
        raise AssertionError(bad)


def test_gate_findings_by_situation():
    lock = E.render("3.13.0", PINS, "n")
    note, red = E.gate_findings(False, False, None, "3.12.3", {})
    assert red == [] and "not checked" in note                 # the sandbox
    assert E.gate_findings(True, False, lock, "3.13.0", PINS)[1]     # wrong interpreter
    assert E.gate_findings(True, True, None, "3.13.0", PINS)[1]      # no lock
    assert E.gate_findings(True, True, lock, "3.13.0", dict(PINS))[1] == []
    drifted = {**PINS, "numpy": ("numpy", "2.6.0")}
    assert "numpy" in E.gate_findings(True, True, lock, "3.13.0", drifted)[1][0]


def test_installed_reads_this_interpreter_without_the_unpinned():
    got = E.installed()
    assert not set(got) & E.UNPINNED
    assert all(isinstance(v, str) and v for _, v in got.values())


def test_a_double_install_blocks_the_lock_and_shows_as_drift():
    doubled = {**PINS, "blinker": ("blinker", "1.7.0" + E.DOUBLE_INSTALL + "1.9.0")}
    assert E.double_installs(doubled) == ["blinker 1.7.0 + 1.9.0"]
    try:
        E.render("3.13.0", doubled, "n")
    except E.LockError as e:
        assert "blinker" in str(e)
    else:
        raise AssertionError("a lock must not be written from an ambiguous environment")
    lock = E.render("3.13.0", {**PINS, "blinker": ("blinker", "1.9.0")}, "n")
    assert E.gate_findings(True, True, lock, "3.13.0", doubled)[1]
