#!/usr/bin/env python3
"""Learned-code co-occurrence probe, before market training (Handoff section 6, section 7 step
3, D-71). READ-ONLY: writes nothing, changes no label.

A learned code (data/labels/learned_codes.csv, resolver v10's pass 2) cannot be its learned
drug's alias in a trial that lists the code as one intervention and that drug as another.
The rule and every reading of it are in services/code_cooccurrence.py and D-71, fixed
before this runs. This script reads files and prints:
  1. the learned codes and the pass-2 agents that used one (compare the count with
     resolve_trial_drugs_20261001_v10.txt's "agents resolved through a learned code");
  2. every code contradicted, with the arm relation, its pass-2 agents, the headline market
     labels resting on it, and example trials;
  3. the labelled trials touched: market W=5 (the rule), W=3 (D-36's sensitivity, printed
     only), and, for every target, how many D-69 prior_fda_approval values would change;
  4. the verdict of section 7's rule.

Usage (PowerShell), one line:
  python audit\\probe_code_cooccurrence.py | Out-File -Encoding utf8 probe_code_cooccurrence_20261001.txt
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "src", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from audit_posting_bias import read_csv  # noqa: E402
from build_features import LABEL_COLUMN, SUBMITTED  # noqa: E402
from build_targets import OUT_TARGETS, market_columns  # noqa: E402
from match_form_approvals import OUT_APPROVALS  # noqa: E402
from pull_aact_fields import OUT_FIELDS  # noqa: E402
from resolve_trial_drugs import (  # noqa: E402
    DC_MANIFEST, DC_NEED, FDA_APPLICATIONS, FDA_PRODUCTS, OUT_AGENTS, OUT_LEARNED,
    PURPLEBOOK_FILE, load_fda, read_rows,
)
from trial_pos.services import code_cooccurrence as C  # noqa: E402
from trial_pos.services import training_design as D  # noqa: E402
from trial_pos.services.aact_rows import file_name  # noqa: E402
from trial_pos.services.drug_dictionary import (  # noqa: E402
    HIT_NONE, SRC_LEARNED_CODE, DrugDictionary, build_dictionary, parse_struct_id,
)
from trial_pos.services.drug_resolution import (  # noqa: E402
    AGENT_RESOLVED, DRUG_SEP, resolve_one_name,
)
from trial_pos.services.form_approval import parse_approval_row  # noqa: E402
from trial_pos.services.population import parse_date  # noqa: E402
from trial_pos.services.purplebook import read_purplebook  # noqa: E402
from trial_pos.services.trial_features import (  # noqa: E402
    TARGET_MARKET, TARGETS, prior_approval,
)

csv.field_size_limit(10 ** 9)

EXAMPLES_PER_CODE = 3
# The cases that motivated the probe (D-50's 2026-10-19 correction). Printed, never counted:
# the probe is suspect if it misses the first, and the second is a different mechanism
# (the learned drug never appears as its own intervention) that it is not built to catch.
KNOWN_WRONG_CODES = (
    ("shr1210", "is camrelizumab; learned as apatinib, its partner"),
    ("mk8507", "is ulonivirine; learned as clofedanol"),
)
INTERVENTION_NEED = ("nct_id", "id", "name")
LINK_NEED = ("nct_id", "design_group_id", "intervention_id")


def _rule(t: str) -> None:
    print("\n" + "=" * 78 + f"\n{t}\n" + "=" * 78, flush=True)


def _pct(n, d) -> str:
    return "undefined" if not d else f"{100.0 * n / d:.2f}%"


def _int(raw, where: str) -> int:
    s = (raw or "").strip()
    if not s.lstrip("-").isdigit():
        raise SystemExit(f"!! {where}: {raw!r} is not an integer. Nothing concluded.")
    return int(s)


def _drugs(raw, where: str) -> frozenset:
    out = frozenset(_int(x, where) for x in (raw or "").split(DRUG_SEP) if x.strip())
    if not out:
        raise SystemExit(f"!! {where}: no drug in {raw!r}. Nothing concluded.")
    return out


def main() -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--aact-dir", type=Path, default=Path("data") / "aact")
    ap.add_argument("--dc-dir", type=Path, default=Path("data") / "drugcentral")
    ap.add_argument("--fda-dir", type=Path, default=Path("data") / "drugsatfda")
    ap.add_argument("--labels-dir", type=Path, default=Path("data") / "labels")
    ap.add_argument("--purplebook", type=Path,
                    default=Path("data") / "purplebook" / PURPLEBOOK_FILE)
    args = ap.parse_args()
    a, lab = args.aact_dir, args.labels_dir
    paths = {"interventions": a / file_name("interventions"),
             "links": a / file_name("design_group_interventions"),
             "fields": a / OUT_FIELDS, "learned": lab / OUT_LEARNED,
             "agents": lab / OUT_AGENTS, "targets": lab / OUT_TARGETS,
             "approvals": lab / OUT_APPROVALS, "dc_manifest": args.dc_dir / DC_MANIFEST,
             "purplebook": args.purplebook}
    for p in paths.values():
        if not p.exists():
            raise SystemExit(f"!! {p} not found. Nothing concluded.")
    w_head, w_sens = D.MARKET_HEADLINE_WINDOW_YEARS, D.MARKET_SENSITIVITY_WINDOW_YEARS
    head_col = LABEL_COLUMN[TARGET_MARKET]
    sens_col = market_columns(w_sens)[2]
    if head_col != market_columns(w_head)[2]:
        raise SystemExit(f"!! market label column {head_col} is not W={w_head}'s")

    _rule("SETTINGS")
    print(f"  rule (section 7): headline market labels touched under "
          f"{100 * C.MAX_LABEL_SHARE:.0f}% -> limitation, else fix | headline {head_col} | "
          f"sensitivity {sens_col} (printed only)")
    print("  a code is contradicted by ONE trial listing it as a whole-name intervention and "
          "its learned drugs as another intervention (no placebo-type name on either side); "
          "the arm relation is printed, never counted")

    # ---- 1. learned codes and the dictionaries ----------------------------------------------
    learned, learned_trials = {}, {}
    for r in read_rows(paths["learned"], ("code", "drugs", "trials")):
        c = (r["code"] or "").strip()
        if not c or c in learned:
            raise SystemExit(f"!! {OUT_LEARNED}: blank or repeated code {r['code']!r}")
        learned[c] = _drugs(r["drugs"], f"{OUT_LEARNED} {c}")
        learned_trials[c] = _int(r["trials"], f"{OUT_LEARNED} {c} trials")

    m = json.loads(paths["dc_manifest"].read_text(encoding="utf-8"))
    dc = {t: list(read_rows(args.dc_dir / m["tables"][t]["file"], n)) for t, n in DC_NEED.items()}
    with paths["purplebook"].open(encoding="utf-8", newline="") as f:
        pb_rows, _pb = read_purplebook(csv.DictReader(f))
    d = build_dictionary(dc["synonyms"], dc["structures"], dc["struct2parent"],
                         dc["ob_product"], dc["struct2obprod"],
                         load_fda(args.fda_dir, FDA_PRODUCTS),
                         load_fda(args.fda_dir, FDA_APPLICATIONS), pb_rows)
    name_of = {parse_struct_id(r["id"]): r["name"] for r in dc["structures"]}
    name_of.update(d.pb_names)
    resolving = sorted(c for c in learned if d.resolve(c)[0].status != HIT_NONE)
    if resolving:
        raise SystemExit(f"!! {len(resolving)} learned codes resolve without being learned "
                         f"({resolving[:5]}): this dictionary is not the resolver's. Nothing "
                         "concluded.")
    # A learned-codes-only dictionary finds every name that could resolve WHOLE through a
    # code: pass 2 can only hit a code at a variant where this one hits it too.
    only = DrugDictionary({})
    for c in sorted(learned):
        only.add(SRC_LEARNED_CODE, c, learned[c])

    _rule("1. LEARNED CODES AND THE PASS-2 AGENTS THAT USED ONE")
    agent_sets, used_by, by_status = [], Counter(), Counter()
    for r in read_csv(paths["agents"]):
        if not C.is_source(r["source"], SRC_LEARNED_CODE):
            continue
        codes = C.agent_codes(r["source"], r["matched_key"], learned)
        iid = _int(r["intervention_id"], f"{OUT_AGENTS} {r['nct_id']}")
        agent_sets.append((r["nct_id"], iid, codes))
        by_status[r["agent_status"]] += 1
        for c in codes or (C.UNIDENTIFIED,):
            used_by[c] += 1
    print(f"  learned codes in {OUT_LEARNED}: {len(learned)}")
    print(f"  tested agents whose deciding source includes a learned code: {len(agent_sets)}; "
          f"of them resolved {by_status[AGENT_RESOLVED]} (compare with the resolver's v10 "
          f"line 'agents resolved through a learned code in pass 2'), other statuses "
          f"{len(agent_sets) - by_status[AGENT_RESOLVED]}")
    print(f"  code not identified from the matched key: {used_by[C.UNIDENTIFIED]} (counted "
          "as touched: fail closed)")
    print(f"  codes used by at least one agent: {sum(1 for c in learned if used_by[c])}")

    # ---- 2. co-occurrence --------------------------------------------------------------------
    ivs = defaultdict(list)
    for r in read_rows(paths["interventions"], INTERVENTION_NEED):
        ivs[r["nct_id"]].append((_int(r["id"], "interventions id"), r["name"] or ""))
    names = sorted({n for v in ivs.values() for _i, n in v}, key=lambda s: s.encode("utf-8"))
    hit_only = {n for n in names
                if C.is_whole_hit(resolve_one_name(only, n, whole_intervention_name=True))}
    cand = sorted((n for n, v in ivs.items() if any(nm in hit_only for _i, nm in v)),
                  key=lambda s: s.encode("utf-8"))
    cand_names = sorted({nm for n in cand for _i, nm in ivs[n]}, key=lambda s: s.encode())
    pass1 = {nm: resolve_one_name(d, nm, whole_intervention_name=True) for nm in cand_names}
    for c in sorted(learned):
        d.add(SRC_LEARNED_CODE, c, learned[c])
    code_by_name = {nm: C.code_of(resolve_one_name(d, nm, whole_intervention_name=True),
                                  learned) for nm in sorted(hit_only, key=lambda s: s.encode())}
    arms = defaultdict(set)
    cand_set = set(cand)
    for r in read_rows(paths["links"], LINK_NEED):
        if r["nct_id"] in cand_set:
            arms[(r["nct_id"], _int(r["intervention_id"], "links"))].add(
                _int(r["design_group_id"], "links"))
    trials = {n: [C.Item(i, code_by_name.get(nm), C.drugs_without_codes(pass1[nm]),
                         frozenset(arms.get((n, i), ())), C.mentions_placebo(nm))
                  for i, nm in ivs[n]] for n in cand}
    bad = C.contradictions(trials, learned)
    n_code_iv = sum(1 for v in trials.values() for it in v if it.code)
    print(f"\n  interventions read {sum(len(v) for v in ivs.values())} in {len(ivs)} trials; "
          f"distinct names {len(names)}")
    print(f"  names a code could decide {len(hit_only)}; of them decided by a code in pass 2 "
          f"{sum(1 for v in code_by_name.values() if v)} (the rest resolve first through "
          "another source)")
    print(f"  trials listing a learned code as a whole intervention "
          f"{sum(1 for v in trials.values() if any(it.code for it in v))}; such interventions "
          f"{n_code_iv}")
    by_rel = Counter(min(v.values(), key=C.RELATIONS.index) for v in bad.values())
    print(f"  codes CONTRADICTED {len(bad)} of {len(learned)}; by their closest relation: "
          + ", ".join(f"{k} {by_rel[k]}" for k in C.RELATIONS))
    print("  the motivating cases:")
    for c, why in KNOWN_WRONG_CODES:
        state = ("not a learned code" if c not in learned else
                 f"CONTRADICTED in {len(bad[c])} trials" if c in bad else "NOT caught")
        print(f"    {c:12s} ({why}): {state}")

    # ---- labels and features touched -----------------------------------------------------------
    touched = C.touched_trials(agent_sets, bad)
    label = {t: {} for t in TARGETS}
    sens = {}
    for r in read_csv(paths["targets"]):
        for t in TARGETS:
            if r[LABEL_COLUMN[t]] != "":
                label[t][r["nct_id"]] = int(r[LABEL_COLUMN[t]])
        if r[sens_col] != "":
            sens[r["nct_id"]] = int(r[sens_col])
    head = label[TARGET_MARKET]
    per_code = Counter()
    for nct, _iid, codes in agent_sets:
        if nct in head:
            for c in (codes or frozenset()) & frozenset(bad):
                per_code[(c, nct)] = 1
    labels_by_code = Counter(c for c, _n in per_code)

    def names_of(s):
        return " + ".join(sorted(str(name_of.get(x, x)) for x in s))

    _rule("2. EVERY CONTRADICTED CODE (code | learned drugs | trials it was learned from | "
          "contradicting trials by relation | pass-2 agents | W=5 labels resting on it | "
          "examples)")
    for c in sorted(bad, key=lambda k: (-labels_by_code[k], -len(bad[k]), k)):
        rel = Counter(bad[c].values())
        ex = list(bad[c])[:EXAMPLES_PER_CODE]
        print(f"  {c:14s} {names_of(learned[c])[:36]:36s} {learned_trials[c]:4d}  "
              + " ".join(f"{rel[k]:3d}" for k in C.RELATIONS)
              + f"  {used_by[c]:4d}  {labels_by_code[c]:4d}  {', '.join(ex)}")
    print("  (relation columns: " + " | ".join(C.RELATIONS) + ")")
    clean = [c for c in learned if c not in bad]
    print(f"\n  not contradicted: {len(clean)} codes, used by "
          f"{sum(used_by[c] for c in clean)} pass-2 agents")

    _rule("3. LABELLED TRIALS TOUCHED (a tested agent resolved through a contradicted code, "
          "or through a code that could not be identified)")
    for name, lab_ in ((f"market W={w_head} (HEADLINE, the rule)", head),
                       (f"market W={w_sens} (D-36 sensitivity, printed only)", sens)):
        t_ = [n for n in touched if n in lab_]
        split = Counter(lab_[n] for n in t_)
        print(f"  {name:44s} {len(t_):5d} of {len(lab_):6d} ({_pct(len(t_), len(lab_))}); "
              f"label 1: {split[1]}, label 0: {split[0]}")
    registered = {r["nct_id"]: parse_date(r.get(SUBMITTED)) for r in read_csv(paths["fields"])}
    rows = []
    for r in read_csv(paths["approvals"]):
        x = parse_approval_row(r)
        rows.append((r["nct_id"], _int(r["intervention_id"], OUT_APPROVALS),
                     tuple(x.loose_dates) + ((x.dc_fda_first,) if x.dc_fda_first else ())))
    flips = C.prior_approval_flips(rows, touched, registered, prior_approval)
    print("\n  D-69 prior_fda_approval values that would change, by target's labelled trials "
          "(features, not labels; endpoint met's served model is fitted on the current ones):")
    for t in TARGETS:
        k = sum(1 for n in flips if n in label[t])
        print(f"    {t:16s} {k:5d} of {len(label[t]):6d} ({_pct(k, len(label[t]))})")

    _rule("4. VERDICT (section 7, rule fixed before the run: D-71)")
    n_t = sum(1 for n in touched if n in head)
    v = C.verdict(n_t, len(head))
    if v is None:
        raise SystemExit("!! no headline market label to judge. Nothing concluded.")
    print(f"  headline market labels touched {n_t} of {len(head)} "
          f"({_pct(n_t, len(head))}); threshold {100 * C.MAX_LABEL_SHARE:.0f}%")
    print(f"  {v}")
    print("  touched bounds moved from above: an agent that loses its code can only become "
          "unresolved, which removes a label or leaves it")
    return 0


if __name__ == "__main__":
    sys.exit(main())
