"""D-144 / D-147 (2026-12-15): the research split for newer trials and its rules.

Train = outcome known before LATE_BOUNDARY (D-59's rule with the boundary moved, as D-67's
rolling diagnostic does); late test = started on or after it. Report-only: nothing here
chooses a served model.

NO LATE-TEST LABEL IS PARSED. `load_presence` reads which trials carry a label (the cell is
not empty), their readout and start, assigns sides at the boundary, and parses the label cell
of late TRAINING trials only; every other labelled trial keeps UNREAD (None) as its value.

The rules, fixed before the run (D-144 as signed by D-146; D-147 fixes what it left open):
- a target whose late test holds fewer than MIN_LATE_TEST labelled trials stops there;
- a feature covering fewer than MIN_COVERED_TRAINING late-training trials is not good;
- across readout eras WITHIN the late training side (era_probe.YEAR_BINS; eras of
  ERA_MIN_TRIALS or more trials), a covered share that swings ERA_SWING_MAX or more, or whose
  highest era is over ERA_RATIO_MAX times the lowest, is not good.
"""
from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Iterable, Mapping, Optional

from trial_pos.services import era_probe as E
from trial_pos.services import genetic_support as G
from trial_pos.services import run_inputs as I
from trial_pos.services import sponsor_coverage as S
from trial_pos.services import training_side as TS
from trial_pos.services.population import parse_date
from trial_pos.services.trial_features import TARGET_ADVANCEMENT, TARGET_ENDPOINT_MET

LATE_BOUNDARY = date(2020, 1, 1)                 # D-144, signed by D-146
LATE_TARGETS = (TARGET_ENDPOINT_MET, TARGET_ADVANCEMENT)   # market's window is still open
MIN_LATE_TEST = 1000                             # D-144: fewer and the target stops
MIN_COVERED_TRAINING = G.MIN_SUPPORTED_TRAINING  # D-138's (b), 100
ERA_SWING_MAX = E.ERA_SWING_MAX                  # 0.30
ERA_RATIO_MAX = S.ERA_RATIO_MAX                  # 2.0, D-141
# D-147: both era rules read only eras with at least this many late-training trials (D-142's
# floor): a share from a handful of trials swings by chance.
ERA_MIN_TRIALS = S.ERA_MIN_TRIALS_FOR_RATIO      # 50
UNREAD = None
VERDICT_PASS = "passes"


def load_presence(targets_path: Path, fields_path: Path, features_path: Path,
                  label_column: str, target: str, boundary: date = LATE_BOUNDARY):
    """-> run_inputs.Labelled whose `label` maps EVERY labelled trial to its 0/1 value if it
    is on the training side at `boundary`, and to UNREAD otherwise. Three passes: presence and
    readout, start dates and features rows, then the labels of training trials only."""
    present, readout = set(), {}
    for r in I.read_rows(targets_path, (I.NCT, I.READOUT, label_column)):
        if r[label_column] != "":
            present.add(r[I.NCT])
            readout[r[I.NCT]] = parse_date(r[I.READOUT])
    start = {}
    for r in I.read_rows(fields_path, (I.NCT, I.START_COLUMN, I.START_TYPE_COLUMN)):
        if r[I.NCT] in present:
            start[r[I.NCT]] = (parse_date(r[I.START_COLUMN]), r[I.START_TYPE_COLUMN])
    rows = {r[I.NCT]: r for r in I.read_rows(features_path, (I.NCT,)) if r[I.NCT] in present}
    sides = TS.split_sides(target, present, readout, start, rows, boundary)
    train = set(sides.train)
    label = {n: UNREAD for n in present}
    for r in I.read_rows(targets_path, (I.NCT, label_column)):
        if r[I.NCT] in train:
            label[r[I.NCT]] = int(r[label_column])
    return I.Labelled(label, readout, start, rows)


def era_of(readout: Optional[date]) -> Optional[str]:
    return E.year_bin(readout.year) if readout else None


def era_shares(ids: Iterable, readout: Mapping, covered) -> dict:
    """{era: (n, covered)} over ids, in era_probe's order, eras with trials only."""
    ids = list(ids)
    out = {}
    for e in E.bin_labels():
        members = [n for n in ids if era_of(readout.get(n)) == e]
        if members:
            out[e] = (len(members), sum(1 for n in members if covered(n)))
    return out


def era_rules(shares: Mapping, min_trials: int = ERA_MIN_TRIALS) -> tuple:
    """-> (swing or None, ratio or None) over eras with at least min_trials trials."""
    big = {e: v for e, v in shares.items() if v[0] >= min_trials}
    vals = [k / n for n, k in big.values()]
    swing = max(vals) - min(vals) if len(vals) >= 2 else None
    return swing, S.era_ratio(big, min_trials)


def size_verdict(late_test: int) -> list:
    if late_test < MIN_LATE_TEST:
        return [f"late test {late_test:,} labelled trials, under {MIN_LATE_TEST:,}: the target "
                f"stops here (D-144)"]
    return []


def coverage_verdict(covered_train: int, swing: Optional[float], ratio: Optional[float]) -> list:
    """A feature on the late training side -> reasons it is not good (empty = passes)."""
    why = []
    if covered_train < MIN_COVERED_TRAINING:
        why.append(f"covers {covered_train:,} late-training trials, under {MIN_COVERED_TRAINING}")
    if swing is not None and swing >= ERA_SWING_MAX:
        why.append(f"era: the covered share swings {swing:.3f} (limit {ERA_SWING_MAX:.2f})")
    if ratio is not None and ratio > ERA_RATIO_MAX:
        why.append(f"era: the highest era's share is {ratio:.2f} times the lowest "
                   f"(limit {ERA_RATIO_MAX:.1f})")
    return why


# ---- shared by the 2a probe and the 2d comparison (D-148) ---------------------------------------
def verified_manifest(root: Path, path: Path) -> list:
    """A pinned group's manifest -> its file entries, every file verified (size, then SHA-256)."""
    import json
    from trial_pos.services import data_registry as R
    if not Path(path).exists():
        raise I.MissingInput(f"{path} not found: run scripts\\download_late_sources.py")
    m = json.loads(Path(path).read_text(encoding="utf-8"))
    for f in m["files"]:
        status = R.verify_file(Path(root) / f["path"], f["bytes"], f["sha256"])
        if status != R.STATUS_VERIFIED:
            raise I.MissingInput(f"{f['path']}: {status} against {Path(path).name}")
    return m["files"]


def cik_index(root: Path) -> tuple:
    """SEC's pinned CIK list (D-142), verified -> (sponsor_coverage.CikIndex, its manifest)."""
    import json
    from trial_pos.services import data_registry as R
    folder = Path(root) / S.LOCAL_DIR
    m = json.loads((folder / S.MANIFEST).read_text(encoding="utf-8"))
    if R.verify_file(Path(root) / m["path"], m["bytes"], m["sha256"]) != R.STATUS_VERIFIED:
        raise I.MissingInput(f"{m['path']}: not verified against {S.MANIFEST}")
    text, _ = S.decode_list((Path(root) / m["path"]).read_bytes())
    entries, audit, _ = S.parse_cik_lines(text.splitlines())
    if S.check_parsed(audit):
        raise I.MissingInput(f"{m['path']}: {S.check_parsed(audit)}")
    return S.cik_index(entries), m


def periodic_from_indexes(root: Path, files: Iterable[Mapping], ciks: Iterable[int]) -> tuple:
    """The pinned form indexes -> ({cik: sorted periodic filing dates}, {year: Counter of forms},
    the parse audit). Every row's form is checked here too (D-147 RESULT: never trust the
    parser's filter alone)."""
    from collections import Counter, defaultdict
    from trial_pos.services import sec_filings as SEC
    want = set(ciks)
    periodic, by_year, audit = defaultdict(list), defaultdict(Counter), Counter()
    for f in sorted((f for f in files if f["group"] == "sec_index"), key=lambda f: f["label"]):
        text = SEC.decode_index((Path(root) / f["path"]).read_bytes())
        rows, a = SEC.parse_form_index(text.splitlines(), SEC.PERIODIC_FORMS)
        audit.update(a)
        for r in rows:
            if r.cik in want and r.form in SEC.PERIODIC_FORMS:
                periodic[r.cik].append(r.filed)
                by_year[r.filed.year][r.form] += 1
    return {k: sorted(v) for k, v in periodic.items()}, by_year, audit


def sponsor_public(ids: Iterable, matches: Mapping, periodic: Mapping,
                   registered: Mapping) -> dict:
    """{trial: "1" | "0" | ""}: "1" the tier-A matched lead sponsor had filed a periodic report
    strictly before registration, "0" matched without one, "" unmatched or no registration."""
    from trial_pos.services import sec_filings as SEC
    out = {}
    for n in ids:
        m = matches.get(n)
        if m is None or m.status != S.MATCHED:
            out[n] = SEC.UNKNOWN
        else:
            out[n] = SEC.sponsor_public(periodic.get(int(m.cik)), registered.get(n))
    return out


def control_of(value: str) -> str:
    """A tri-state feature's coverage-only control: the same missingness, no information."""
    return "" if value == "" else "0"


# ---- 2d: selection on the late training side's own slices (D-144, D-143's rule) -----------------
LOOKS = ("valid", "early")
V0, V1, VC = "V0 served", "V1 +feature", "VC +control"
# D-144: the mean prediction may move by at most this much per COVERAGE_UNIT of scored trials
# covered (D-143's flat 0.01 was set for a feature covering about 5%).
MEAN_SHIFT_PER_UNIT = 0.01
COVERAGE_UNIT = 0.05


def mean_shift_limit(covered_share: float) -> float:
    return MEAN_SHIFT_PER_UNIT * covered_share / COVERAGE_UNIT


def selection_verdict(brier: Mapping, means: Mapping, covered: Mapping,
                      families: Iterable[str]) -> tuple:
    """brier {(family, variant): {look: Brier}}; means {(family, variant, look): mean};
    covered {look: share of scored trials covered}. -> (adopted, reasons it is not).
    ADOPTED only if V1 beats V0 AND VC on both looks in both families, and V1's mean moves
    from V0's by no more than mean_shift_limit on every look and family."""
    why = []
    for f in families:
        for other, what in ((V0, "the served features"), (VC, "its coverage-only control")):
            for look in LOOKS:
                b1, b0 = brier[(f, V1)][look], brier[(f, other)][look]
                if not b1 < b0:
                    why.append(f"{f}, {look}: V1 {b1:.4f} does not beat {what} {b0:.4f}")
        for look in LOOKS:
            d = means[(f, V1, look)] - means[(f, V0, look)]
            lim = mean_shift_limit(covered[look])
            if abs(d) > lim:
                why.append(f"{f}, {look}: V1 moves the mean prediction by {d:+.4f} "
                           f"(limit {lim:.4f} at {covered[look]:.1%} covered)")
    return (not why), why


# ---- D-149: the derived sponsor signals' inputs and the comparison's pieces -------------------
def filings_from_indexes(root: Path, files: Iterable[Mapping], ciks: Iterable[int],
                         groups: Optional[Mapping] = None) -> tuple:
    """The pinned form indexes -> ({cik: {group: sorted dates}} for every wanted CIK (an empty
    dict when it filed none of the groups' forms), {(year, group): count}, the parse audit).
    One pass; each row's form is checked against its group (D-147 RESULT)."""
    from collections import Counter, defaultdict
    from trial_pos.services import sec_filings as SEC
    groups = dict(groups or SEC.FORM_GROUPS)
    group_of = {f: g for g, forms in groups.items() for f in forms}
    want = set(ciks)
    out = {c: defaultdict(list) for c in want}
    counts, audit = Counter(), Counter()
    for f in sorted((f for f in files if f["group"] == "sec_index"), key=lambda f: f["label"]):
        text = SEC.decode_index((Path(root) / f["path"]).read_bytes())
        rows, a = SEC.parse_form_index(text.splitlines(), frozenset(group_of))
        audit.update(a)
        for r in rows:
            g = group_of.get(r.form)
            if g is not None and r.cik in want:
                out[r.cik][g].append(r.filed)
                counts[(r.filed.year, g)] += 1
    return ({c: {g: sorted(v) for g, v in d.items()} for c, d in out.items()}, counts, audit)


def financials_for(root: Path, files: Iterable[Mapping], cik_of: Mapping,
                   registered: Mapping) -> tuple:
    """{trial: cik} and registration dates -> ({trial: sec_filings.Financials or None}, audit):
    the last periodic filing in the data sets before registration and within STALE_DAYS of it,
    at its own period end (D-147's rules). Two passes over the data sets: sub.txt, then num.txt
    for the chosen filings only."""
    import io
    import zipfile
    from collections import Counter, defaultdict
    from trial_pos.services import sec_filings as SEC
    zips = sorted((f for f in files if f["group"] == "sec_fsds"), key=lambda f: f["label"])
    ciks = set(cik_of.values())
    subs, audit = defaultdict(list), Counter()
    for f in zips:
        with zipfile.ZipFile(Path(root) / f["path"]) as z, z.open("sub.txt") as h:
            got, n, bad = SEC.parse_sub(io.TextIOWrapper(h, encoding="utf-8", errors="replace"), ciks)
        audit.update(sub_rows=n, sub_malformed=bad, periodic_filings=len(got))
        for x in got:
            subs[x.cik].append(x)
    chosen = {}
    for n, c in cik_of.items():
        x = SEC.choose_filing(subs.get(c, ()), registered.get(n))
        if x is not None:
            chosen[n] = x
    wanted = {x.adsh: x.period for x in chosen.values()}
    values = {}
    for f in zips:
        with zipfile.ZipFile(Path(root) / f["path"]) as z, z.open("num.txt") as h:
            values.update(SEC.parse_num(io.TextIOWrapper(h, encoding="utf-8", errors="replace"),
                                        wanted))
    audit.update(chosen=len(chosen))
    return {n: SEC.financials(values.get(x.adsh, {})) for n, x in chosen.items()}, audit


def slices_and_looks(target: str, train: Iterable, readout: Mapping,
                     boundary: date = LATE_BOUNDARY) -> tuple:
    """-> (training_side.Slices, ((look, fitted on, scored), ...)) as D-143's looks."""
    sl = TS.training_slices(target, train, readout, boundary)
    return sl, (("valid", list(sl.inner), list(sl.valid)),
                ("early", list(sl.inner_before_early), list(sl.early)))

