"""D-202: stage 1's pure parts (services/readout_time.py)."""
from datetime import date

from trial_pos.services import readout_time as RT


def test_trial_terms_keep_specific_names_and_drop_short_or_generic_ones():
    t = RT.trial_terms("NCT01234567", "ENVISION", "Drug-X | placebo | abc", "XYZ-301 | AB")
    srcs = [p.pattern for p in t]
    assert len(t) == 4                                    # the NCT, the acronym, the code, Drug-X
    assert any("NCT01234567" in s for s in srcs)
    text = "the xyz 301 study of DRUG X; envision; Envision; ENVISION"
    hits = [bool(p.search(text)) for p in t]
    assert hits == [False, True, True, True]              # acronym matched as written only
    assert not RT.trial_terms("not-an-nct", "ABC", "", "")  # nothing specific enough
    relief = RT.trial_terms("", "RELIEF", "", "")[0]
    assert relief.search("RELIEF met its endpoint") and not relief.search("rapid pain relief")   # as written only


def test_classify_finds_each_kind_and_only_near_statements():
    w = ("Topline data from the phase 3 trial are expected in the third quarter of 2019. Enrollment was "
         "completed in March. Interim results showed a trend.")
    k = RT.classify(w)
    assert set(k) == set(RT.KINDS)
    assert RT.classify("We expect to report topline results by year-end.") .keys() == {RT.KIND_TIMING}
    assert RT.classify("We anticipate reporting data in 2H 2020.").keys() == {RT.KIND_TIMING}
    assert RT.classify("The results were positive and the endpoint was met.") == {}
    assert RT.classify("We expect revenue to grow. Data were presented in 2019.") == {}   # not one sentence


def test_windows_merge_and_stay_near_the_mention():
    terms = RT.trial_terms("NCT01234567", "", "Drugzan", "")
    text = "x " * 500 + "Drugzan " + "y" * 60 + " NCT01234567 " + "z " * 500
    assert not RT.windows("xDrugzan", terms)                       # part of another word is no mention
    w = RT.windows(text, terms, near=50)
    assert len(w) == 1 and "Drugzan" in w[0] and "NCT01234567" in w[0] and len(w[0]) < 400
    assert RT.windows("nothing here", terms) == []
    assert len(RT.windows("Drugzan " + "y " * 100 + "NCT01234567", terms, near=50)) == 2   # far apart: two


def test_earliest_respects_the_lead_and_is_order_free():
    terms = RT.trial_terms("NCT01234567", "", "Drugzan", "")
    d0 = date(2020, 6, 30)
    note = "Drugzan topline data are expected in the second quarter of 2020."
    docs = [(date(2020, 6, 28), "u0", note),                      # inside the week: S11's own window
            (date(2020, 3, 1), "u2", note), (date(2020, 3, 1), "u1", note),
            (date(2020, 1, 5), "u3", "Drugzan enrollment is complete."),
            (date(2019, 1, 1), "u4", "Another drug: topline data expected in 2020.")]
    a = RT.earliest(docs, d0, terms)
    b = RT.earliest(list(reversed(docs)), d0, terms)
    assert a == b
    assert a[RT.KIND_TIMING][:2] == (date(2020, 3, 1), "u1")
    assert a[RT.KIND_ENROLLED][:2] == (date(2020, 1, 5), "u3")
    assert RT.KIND_DATA not in a
    assert RT.earliest(docs[:1], d0, terms) == {}


def test_quartiles_and_worth():
    assert RT.quartiles([]) is None
    assert RT.quartiles([5]) == (5, 5, 5)
    assert RT.quartiles([1, 2, 3, 4, 5, 6, 7, 8, 9]) == (3, 5, 7)
    assert RT.worth({"2017 to 2025": 496, "2009 to 2016": 125}, "2009 to 2016", 0.88) == 496 + 0.88 * 125
