"""Tests for services/sponsor_coverage.py (D-142). Synthetic rows; plain asserts."""
from __future__ import annotations

import math

from trial_pos.services import sponsor_coverage as S

LINES = ["PFIZER INC:0000078003:", "ELI LILLY & Co:0000059478:", "ACME BIO: A UNIT:0000000005:",
         ":0001003197:", "GENERIC PHARMA INC:0000000001:", "GENERIC PHARMA CORP:0000000002:",
         "NOVARTIS AG:0001114448:", "AMGEN INC /DE/:0000318154:", "", "not a line at all"]


def _idx():
    entries, _, _ = S.parse_cik_lines(LINES)
    return S.cik_index(entries)


def test_name_keys_drop_legal_forms_state_tags_and_a_leading_the():
    assert S.name_key("Eli Lilly and Company") == S.name_key("ELI LILLY & Co") == "eli lilly"
    assert S.name_key("AMGEN INC /DE/") == "amgen"
    assert S.name_key("The Medicines Company") == "medicines"
    assert S.name_key("Laboratoires Théa") == "laboratoires thea"
    assert S.name_key(None) == "" and S.name_key("  ") == ""


def test_tier_b_also_drops_trailing_industry_words_and_tier_a_does_not():
    assert S.name_key("Novartis Pharmaceuticals") == "novartis pharmaceuticals"
    assert S.name_key("Novartis Pharmaceuticals", S.TIER_B) == "novartis"
    assert S.name_key("Pharma", S.TIER_B) == ""            # nothing left: never a key
    try:
        S.name_key("x", "C")
    except ValueError:
        pass
    else:
        raise AssertionError("an unknown tier was accepted")


def test_the_list_parses_colons_in_names_and_counts_what_it_skips():
    entries, audit, bad = S.parse_cik_lines(LINES)
    assert ("ACME BIO: A UNIT", "0000000005") in entries
    assert audit["entries"] == 7 and audit["lines without a name"] == 1
    assert audit["blank lines"] == 1 and audit["malformed lines"] == 1 and bad == ["not a line at all"]


def test_an_error_page_is_not_taken_for_the_list_and_the_list_is():
    _, html, _ = S.parse_cik_lines(["<html>", "<body>Undeclared Automated Tool</body>", "</html>"])
    assert S.check_parsed(html) == ["no NAME:CIK: line at all (an error page?)"]
    _, ok, _ = S.parse_cik_lines(LINES)
    assert S.check_parsed({"entries": 9990, "malformed lines": 11}) != []   # over 0.1%
    assert S.check_parsed({"entries": 9990, "malformed lines": 10}) == []   # exactly 0.1%
    assert S.check_parsed({"entries": 9999, "malformed lines": 1}) == []
    assert S.check_parsed(ok) != []                                         # 1 of 8 here


def test_a_name_naming_more_than_one_cik_is_refused_not_guessed():
    idx = _idx()
    assert S.match_name("Pfizer", idx, S.TIER_A) == (S.MATCHED, "0000078003")
    assert S.match_name("Generic Pharma", idx, S.TIER_A) == (S.AMBIGUOUS, None)
    assert S.match_name("Nobody Ltd", idx, S.TIER_A) == (S.UNMATCHED, None)
    assert idx.names["0000059478"] == ("ELI LILLY & Co",)


def test_only_lead_rows_count_and_agency_classes_are_normalised():
    rows = [{"nct_id": "N1", "lead_or_collaborator": "Lead", "name": " Pfizer ", "agency_class": "INDUSTRY"},
            {"nct_id": "N1", "lead_or_collaborator": "collaborator", "name": "Amgen", "agency_class": "INDUSTRY"},
            {"nct_id": "N2", "lead_or_collaborator": "lead", "name": "A University", "agency_class": "OTHER"}]
    assert S.lead_sponsors(rows) == {"N1": (("Pfizer", "industry"),), "N2": (("A University", "other"),)}


def test_a_trial_matches_through_an_industry_lead_and_refuses_conflicts():
    idx = _idx()
    m = S.match_trial((("Pfizer", "industry"),), idx)
    assert (m.status, m.cik) == (S.MATCHED, "0000078003")
    assert S.match_trial((("Pfizer", "other"),), idx).status == S.NOT_INDUSTRY
    assert S.match_trial((), idx).status == S.NO_LEAD
    assert S.match_trial((("Pfizer", "industry"), ("Amgen", "industry")), idx).status == S.CONFLICT
    assert S.match_trial((("Generic Pharma", "industry"),), idx).status == S.AMBIGUOUS
    both = S.match_trial((("Generic Pharma", "industry"), ("Novartis", "industry")), idx)
    assert (both.status, both.cik) == (S.MATCHED, "0001114448")       # the other lead decides
    assert S.match_trial((("Nobody", "industry"),), idx).status == S.UNMATCHED


def test_the_relative_era_rule_ignores_small_eras_and_reads_a_zero_as_infinite():
    shares = {"a": (100, 10), "b": (100, 25), "tiny": (5, 0)}
    assert S.era_ratio(shares) == 2.5
    assert S.era_ratio({"a": (100, 0), "b": (100, 5)}) == math.inf
    assert S.era_ratio({"a": (100, 10)}) is None
    assert S.era_ratio({"a": (100, 0), "b": (100, 0)}) is None


def test_each_coverage_rule_fails_when_it_should():
    lab = {1: (100, 50), 0: (100, 50)}
    assert S.verdict((300, 99), lab, 0.1, 1.5, 0.30)[0].startswith("ceiling")
    gap = S.verdict((300, 200), {1: (100, 80), 0: (100, 60)}, 0.1, 1.5, 0.30)
    assert len(gap) == 1 and gap[0].startswith("outcome-following"), gap
    assert S.verdict((300, 200), lab, 0.30, 1.5, 0.30)[0].startswith("era: the matched share swings")
    assert "times the lowest" in S.verdict((300, 200), lab, 0.1, 2.01, 0.30)[0]
    assert S.verdict((0, 0), lab, None, None, 0.30) == ["no training-side trials"]


def test_the_coverage_rules_leave_a_good_target_alone_at_their_bounds():
    lab = {1: (100, 60), 0: (100, 50)}                       # a gap of exactly 10 points
    assert S.verdict((300, 100), lab, 0.29, 2.0, 0.30) == []
    assert S.verdict((300, 100), lab, None, None, 0.30) == []


def test_split_gain_is_the_weighted_between_group_variance_with_its_interval():
    g = S.split_gain(1000, (200, 150), (300, 150))           # rates 0.75 and 0.50
    w = (200 / 500) * (300 / 500) * (500 / 1000)
    assert abs(g.diff - 0.25) < 1e-12 and abs(g.gain - w * 0.0625) < 1e-12
    se = math.sqrt(0.75 * 0.25 / 200 + 0.5 * 0.5 / 300)
    assert abs(g.diff_lo - (0.25 - S.Z95 * se)) < 1e-12
    assert abs(g.gain_hi - w * (0.25 + S.Z95 * se) ** 2) < 1e-12
    crossing = S.split_gain(1000, (20, 11), (30, 15))
    assert crossing.diff_lo < 0 < crossing.diff_hi and crossing.gain_lo == 0.0
    assert S.split_gain(1000, (0, 0), (30, 15)) is None


def test_the_review_sample_takes_the_top_and_a_seeded_draw_every_time():
    idx = _idx()
    matched = {(f"S{i:02d}", "0000078003"): 100 - i for i in range(40)}
    a = S.review_sample(matched, idx, top=5, n_random=10, seed=7)
    b = S.review_sample(matched, idx, top=5, n_random=10, seed=7)
    assert a == b and len(a) == 15
    assert [r["sponsor_name"] for r in a[:5]] == ["S00", "S01", "S02", "S03", "S04"]
    assert all(r["stratum"] == S.STRATUM_RANDOM for r in a[5:])
    assert a[0]["edgar_names"] == "PFIZER INC" and a[0]["correct"] == ""
    assert [r["row"] for r in a] == list(range(1, 16))
    assert set(a[0]) == set(S.SAMPLE_COLUMNS)


def test_the_score_weights_the_top_exactly_and_the_draw_for_the_rest():
    written = [(S.STRATUM_TOP, 100), (S.STRATUM_TOP, 50), (S.STRATUM_RANDOM, 10),
               (S.STRATUM_RANDOM, 30)]
    share, why = S.score_review(["y", "n", "n", "Y"], written, rest_trials=200)
    # top: 50 wrong of 150; random: 10 of 40 wrong (25%) stands for the 200 others
    assert abs(share - (50 + 0.25 * 200) / 350) < 1e-12 and why
    ok, none = S.score_review(["y", "y", "y", "yes"], written, rest_trials=200)
    assert ok == 0.0 and none == []


def test_the_score_refuses_a_blank_answer_or_a_changed_row_count():
    written = [(S.STRATUM_TOP, 1), (S.STRATUM_RANDOM, 1)]
    for answers in (["y", ""], ["y"], ["y", "maybe"]):
        try:
            S.score_review(answers, written, 1)
        except ValueError:
            continue
        raise AssertionError(f"{answers} was scored")


def test_a_contact_must_be_a_real_looking_email():
    assert S.contact_problem("owner@lab.org") is None
    for bad in ("", "owner", "owner@lab", "a@example.com", "two words@x.org"):
        assert S.contact_problem(bad) is not None, bad


def test_the_list_decodes_as_utf8_when_it_can_and_latin1_otherwise():
    assert S.decode_list("CAFÉ:0000000001:".encode("utf-8")) == ("CAFÉ:0000000001:", "utf-8")
    assert S.decode_list(b"CAF\xc9:0000000001:")[1] == "latin-1"
