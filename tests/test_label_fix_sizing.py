"""D-118 B sizing: the matching rules and the counts."""
from __future__ import annotations

from trial_pos.services import label_fix_sizing as Z
from trial_pos.services.drug_resolution import AGENT_RESOLVED, AGENT_UNRESOLVED
from trial_pos.services.market_label import REASON_TESTED_UNRESOLVED


def _a(nct, name, status=AGENT_RESOLVED):
    return {"nct_id": nct, "name_used": name, "agent_status": status}


def test_exact_patterns_do_not_match_inside_longer_names():
    soc = [p for f in Z.FIXES if f.fix_id == "soc" for p in f.patterns]
    assert Z.matches("SOC", soc) and Z.matches("s.o.c.", soc)
    assert not Z.matches("associated care", soc) and not Z.matches("socs3", soc)


def test_contains_patterns_survive_punctuation_and_case():
    g = [p for f in Z.FIXES if f.fix_id == "generic_protein" for p in f.patterns]
    assert Z.matches("Granulocyte Colony-Stimulating Factor", g)
    assert Z.matches("G-CSF", g) and Z.matches("rhTPO", g)
    assert not Z.matches("granulocyte-macrophage colony-stimulating factor", g)


def test_size_counts_agents_trials_and_current_labels():
    agents = [_a("N1", "Gralise"), _a("N1", "gralise"), _a("N2", "GRALISE"), _a("N3", "SOC"),
              _a("N4", "tβ4"), _a("N5", "IL"), _a("N6", "x", AGENT_UNRESOLVED)]
    label_of = {"N1": "1", "N2": "", "N3": "0", "N4": "1", "N5": "0"}
    got = {s.fix_id: s for s in Z.size_fixes(agents, label_of)}
    assert (got["gralise"].agents, got["gralise"].trials) == (3, 2)
    assert got["gralise"].labels == {"": 1, "1": 1}
    assert got["soc"].labels == {"0": 1}
    assert got["non_ascii"].trials == 1                    # 'tβ4'
    # 'tβ4' counts too: compact makes it 't4', the same bug seen from the other side
    assert {n for n, _ in got["short_alias"].top_names} == {"SOC", "IL", "tβ4"}


def test_unresolved_by_year_counts_trials_with_a_verdict():
    targets = [{"nct_id": "N1", "readout_date": "2019-05-01", "r": REASON_TESTED_UNRESOLVED},
               {"nct_id": "N2", "readout_date": "2019-07-01", "r": "approved"},
               {"nct_id": "N3", "readout_date": "2019-08-01", "r": ""},
               {"nct_id": "N4", "readout_date": "2020-01-01", "r": REASON_TESTED_UNRESOLVED}]
    agents = [_a("N1", "abc-123", AGENT_UNRESOLVED), _a("N4", "abc-123", AGENT_UNRESOLVED)]
    got = Z.unresolved_by_year(targets, agents, "r", (2019, 2020))
    assert got == [(2019, 2, 1, [("abc-123", 1)]), (2020, 1, 1, [("abc-123", 1)])]


def test_label_transitions_count_every_pair_and_the_trials_on_one_side():
    old = [{"nct_id": "A", "c": "0"}, {"nct_id": "B", "c": "1"}, {"nct_id": "C", "c": ""}]
    new = [{"nct_id": "A", "c": "1"}, {"nct_id": "B", "c": "1"}, {"nct_id": "D", "c": "0"}]
    pairs, only_old, only_new = Z.label_transitions(old, new, "c")
    assert pairs == {("0", "1"): 1, ("1", "1"): 1} and (only_old, only_new) == (1, 1)
