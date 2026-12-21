"""D-182 (2026-12-20): the verification sheet's logic and acceptance rules (services/market_verify.py)."""
from __future__ import annotations

import sys
from pathlib import Path

from trial_pos.services import market_verify as V

ROOT = Path(__file__).resolve().parent.parent


def _row(key, link="yes", outcome="met"):
    return {"key": key, V.Q_LINK: link, V.Q_OUTCOME: outcome}


def test_the_order_key_follows_the_pair_not_its_date_or_company():
    a, b = V.pair_key("NCT01", "https://x/1"), V.pair_key("NCT01", "https://x/2")
    assert a != b and len(a) == 64
    assert V.pair_key("NCT01", "https://x/1") == a


def test_result_sentences_pick_endpoint_sentences_not_in_the_opening_and_leave_others_alone():
    full = ("Acme announces data. The company is based in Boston. The trial met its primary endpoint with p<0.001. "
            "Revenue grew. Secondary endpoints were also achieved. Topline results follow. A fourth one met it.")
    got = V.result_sentences(full, shown="Acme announces data.")
    assert got[0].startswith("The trial met its primary endpoint")
    assert len(got) == V.MAX_SENTENCES
    assert not any("Boston" in s or "Revenue" in s for s in got)
    # a sentence already in the opening is not repeated
    assert V.result_sentences(full, shown=full)[:1] == ()
    assert all(len(s) <= 40 for s in V.result_sentences(full, "", chars=40))
    assert V.result_sentences("The company is based in Boston. Revenue grew.", "") == ()


def test_the_nct_number_is_found_through_spaces_and_case_and_not_otherwise():
    assert V.nct_named("see nct 0123 4567 here", "NCT01234567")
    assert not V.nct_named("see NCT01234568 here", "NCT01234567")
    assert not V.nct_named("", "NCT01234567")


def test_answers_are_read_fail_closed():
    assert V.normalise(" Yes ", V.LINK_ANSWERS) == "yes"
    assert V.normalise("y", V.LINK_ANSWERS) is None
    assert V.normalise("", V.OUTCOME_ANSWERS) is None
    assert V.normalise("MISSED", V.OUTCOME_ANSWERS) == "missed"


def test_earlier_answers_merge_agreeing_sources_and_never_prefill_a_conflict():
    got = V.earlier_answers([("sheet 2 (owner)", "N1", "u1", "yes"), ("D-169", "N1", "u1", "yes"),
                             ("sheet 3", "N2", "u2", "yes"), ("sheet 4", "N2", "u2", "no"),
                             ("sheet 4", "N3", "u3", "unsure")])
    assert got[("N1", "u1")] == ("yes", ("D-169", "sheet 2 (owner)"))
    assert got[("N2", "u2")][0] == V.CONFLICT
    assert ("N3", "u3") not in got


def test_the_spot_check_waits_for_every_answer_and_its_draw_follows_the_answers():
    rows = [_row(f"{i:04d}") for i in range(120)]
    k1 = V.spot_check_keys(rows)
    assert len(k1) == V.SPOT_N and set(k1) <= {r["key"] for r in rows}
    assert V.spot_check_keys(list(reversed(rows))) == k1            # the sheet's order does not matter
    rows2 = [dict(r) for r in rows]
    rows2[7][V.Q_OUTCOME] = "missed"
    assert V.spot_check_keys(rows2) != k1                           # a changed answer changes the draw
    rows2[3][V.Q_LINK] = ""
    try:
        V.spot_check_keys(rows2)
        raise AssertionError("an unanswered row must stop the draw")
    except ValueError:
        pass
    assert len(V.spot_check_keys(rows[:10])) == 10


def test_the_assistant_s_labels_stand_at_47_of_50_and_not_below():
    assert V.labels_stand(47, 50)
    assert not V.labels_stand(46, 50)
    assert not V.labels_stand(47, 49)                               # every row of the check answered


def test_the_release_outcome_is_used_only_at_90_percent_agreement_unclear_apart():
    nine = [("met", "met")] * 6 + [("not met", "missed")] * 3 + [("met", "missed")]
    assert V.outcome_agreement(nine) == (9, 10, 0, True)
    eight = nine[:8] + [("met", "missed"), ("not met", "met")]
    assert V.outcome_agreement(eight)[3] is False
    assert V.outcome_agreement([("met", "unclear"), ("met", "")]) == (0, 0, 1, False)


def test_the_sheet_carries_no_return_price_prediction_size_or_label_column():
    sys.path.insert(0, str(ROOT / "audit"))
    sys.path.insert(0, str(ROOT / "scripts"))
    import build_verify_sheet as B
    cols = " ".join(B.COLUMNS).lower()
    for word in ("return", "announcement", "price", "predict", "ticker", "symbol", "size", "band", "label",
                 "probability", "group", "value", "run-up"):
        assert word not in cols.replace("announcement?", ""), word
    assert V.Q_LINK in B.COLUMNS and V.Q_OUTCOME in B.COLUMNS


def test_the_spot_check_is_read_by_row_order_and_fails_closed_on_a_wrong_trial():
    keys = ["k1", "k2", "k3"]
    mine = {"k1": ("yes", "met"), "k2": ("no", "unclear"), "k3": ("yes", "missed")}
    nct = {"k1": "NCT1", "k2": "NCT2", "k3": "NCT3"}
    owner = [{"nct_id": "NCT1", V.Q_LINK: "Yes", V.Q_OUTCOME: "met"},
             {"nct_id": "NCT2", V.Q_LINK: "yes", V.Q_OUTCOME: ""},
             {"nct_id": "NCT9", V.Q_LINK: "yes", V.Q_OUTCOME: "missed"}]
    got = V.score_spot(owner, keys, mine, nct)
    assert (got["checked"], got["agree"], got["mismatched"]) == (2, 1, 1)
    assert (got["outcome_checked"], got["outcome_agree"]) == (1, 1)
    assert V.score_spot(owner[:1], keys, mine, nct)["checked"] == 1            # a short sheet: the rest unanswered


def test_the_label_is_the_registry_s_and_the_release_fills_only_when_usable():
    assert V.combine_label("not met", "met", True) == "not met"
    assert V.combine_label(None, "met", True) == "met"
    assert V.combine_label(None, "missed", True) == "not met"
    assert V.combine_label(None, "met", False) is None
    assert V.combine_label(None, "unclear", True) is None


def test_events_needed_follow_the_square_of_spread_over_ceiling():
    z = V.z_one_sided()
    assert 2.48 < z < 2.49                                                     # 1.645 + 0.842
    base = V.events_needed(5.0, z, 0.55, 0.12)
    assert abs(V.events_needed(5.0, z, 0.55, 0.24) - base / 4) < 1e-9
    assert V.events_needed(5.0, z, 0.55, 0.0) != V.events_needed(5.0, z, 0.55, 0.0)   # nan
    assert V.events_needed(5.0, z, 0.55, -0.1) != V.events_needed(5.0, z, 0.55, -0.1)


def test_the_dilution_check_and_the_interval_check():
    assert V.wrong_links_carry_signal(0.30, 0.60) is True
    assert V.wrong_links_carry_signal(0.29, 0.60) is False
    assert V.wrong_links_carry_signal(0.1, -0.2) is None
    assert V.interval_excludes_zero((0.01, 0.2)) is True
    assert V.interval_excludes_zero((-0.2, -0.01)) is True
    assert V.interval_excludes_zero((-0.1, 0.2)) is False
    assert V.interval_excludes_zero((float("nan"), 0.2)) is None


def test_a_fresh_draw_leaves_out_the_rows_already_checked():
    rows = [_row(f"{i:04d}") for i in range(120)]
    first = V.spot_check_keys(rows)
    fresh = V.spot_check_keys(rows, exclude=first)
    assert len(fresh) == V.SPOT_N and not set(fresh) & set(first)
    assert V.spot_check_keys(rows, exclude=first) == fresh                       # same answers, same draw
    assert len(V.spot_check_keys(rows[:60], exclude=first)) <= 60


def test_final_calls_overwrite_the_blind_answers_and_fail_closed():
    owner = [{"nct_id": "NCT1", V.Q_LINK: "yes", V.Q_OUTCOME: "met"},
             {"nct_id": "NCT2", V.Q_LINK: "yes", V.Q_OUTCOME: "no"}]
    adj = [{"spot_row": "1", "nct_id": "NCT1", "question": "link", "final_answer": "No"},
           {"spot_row": "2", "nct_id": "nct2", "question": "outcome", "final_answer": "missed"}]
    got = V.apply_finals(owner, adj)
    assert got[0][V.Q_LINK] == "no" and got[1][V.Q_OUTCOME] == "missed"
    assert owner[0][V.Q_LINK] == "yes"                                           # the blind answers kept apart
    for bad in ({"spot_row": "1", "nct_id": "NCT2", "question": "link", "final_answer": "no"},
                {"spot_row": "1", "nct_id": "NCT1", "question": "phase", "final_answer": "no"},
                {"spot_row": "1", "nct_id": "NCT1", "question": "link", "final_answer": ""},
                {"spot_row": "9", "nct_id": "NCT1", "question": "link", "final_answer": "no"}):
        try:
            V.apply_finals(owner, [bad])
            raise AssertionError(f"accepted {bad}")
        except ValueError:
            pass
