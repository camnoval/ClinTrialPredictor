"""D-159 (2026-12-16): step 2's announcement day (services/market_events.py)."""
from __future__ import annotations

import json
from datetime import date

from trial_pos.services import market_events as ME


def test_drug_names_keep_experimental_drugs_and_drop_placebo_and_short_names():
    ivs = [{"id": "1", "intervention_type": "Drug", "name": "Zanubrutinib (BGB-3111)"},
           {"id": "2", "intervention_type": "Drug", "name": "Placebo"},
           {"id": "3", "intervention_type": "Drug", "name": "Ibrutinib"},
           {"id": "4", "intervention_type": "Device", "name": "Infusion pump"},
           {"id": "5", "intervention_type": "Biological", "name": "IL2"}]
    others = [{"intervention_id": "1", "name": "BGB-3111"}, {"intervention_id": "1", "name": "zanubrutinib"},
              {"intervention_id": "3", "name": "Imbruvica"}]
    groups = [{"id": "g1", "group_type": "Experimental"}, {"id": "g2", "group_type": "Active Comparator"}]
    links = [{"design_group_id": "g1", "intervention_id": "1"}, {"design_group_id": "g2", "intervention_id": "3"},
             {"design_group_id": "g1", "intervention_id": "5"}]
    assert ME.drug_names("NCT1", ivs, others, groups, links) == ("Zanubrutinib", "BGB-3111")


def test_a_bracketed_name_searches_as_its_parts():
    assert ME.name_parts("Zanubrutinib (BGB-3111)") == ["Zanubrutinib  ", "BGB-3111"]
    assert ME.name_parts("AZD1234 (Drug X) (oral)") == ["AZD1234    ", "Drug X", "oral"]
    assert ME.name_parts("Plain") == ["Plain"] and ME.name_parts(None) == []


def test_without_an_experimental_arm_every_drug_counts():
    ivs = [{"id": "1", "intervention_type": "DRUG", "name": "Drug A"},
           {"id": "3", "intervention_type": "DRUG", "name": "Drug B"}]
    groups = [{"id": "g1", "group_type": "Other"}]
    links = [{"design_group_id": "g1", "intervention_id": "1"}]
    assert ME.drug_names("NCT1", ivs, [], groups, links) == ("Drug A", "Drug B")
    assert ME.drug_names("NCT1", ivs, [], [], []) == ("Drug A", "Drug B")


def test_names_are_cleaned_and_capped():
    assert ME.clean_name('"Drug" X: 10 mg') == "Drug X"
    assert ME.clean_name("Saline solution") is None
    assert ME.clean_name("Best Supportive Care") is None
    assert ME.clean_name("A-1") is None
    assert ME.clean_name("") is None
    many = [{"id": str(i), "intervention_type": "Drug", "name": f"Compound {i:02d}"} for i in range(15)]
    assert len(ME.drug_names("NCT1", many, [], [], [])) == ME.MAX_NAMES


def test_doses_and_dose_forms_are_dropped_but_code_names_kept():
    assert ME.clean_name("Fexofenadine tablet dosing") == "Fexofenadine"
    assert ME.clean_name("Pembrolizumab 200 mg IV infusion") == "Pembrolizumab IV"
    assert ME.clean_name("AZD9291 80mg") == "AZD9291"
    assert ME.clean_name("BGB-3111") == "BGB-3111"
    assert ME.clean_name("Abc-123 Extended Release Capsules") == "Abc-123"
    assert ME.clean_name("Oral tablet") is None
    assert ME.clean_name("MK 3475") == "MK 3475" and ME.clean_name("ABT 199 tablets") == "ABT 199"


def test_words_a_firewall_reads_as_commands_are_dropped():
    # D-159 RESULT: this name beside OR and quotes was refused by SEC's network edge
    assert ME.clean_name("Mucinex Allegra Select Rugby") == "Mucinex Allegra Rugby"
    assert ME.clean_name("Drug--X UNION") == "Drug-X"
    assert ME.clean_name("Select") is None
    q = ME.drug_query([ME.clean_name(n) for n in ("Fexofenadine", "Mucinex Allegra Select Rugby")])
    assert "select" not in q.lower()


def test_the_query_forms_never_use_and():
    flat = ME.drug_query(["Drug A", "Drug B"])
    assert flat == ('"Drug A" OR "Drug B" "topline" OR "top-line" OR "primary endpoint" '
                    'OR "results from the Phase"')
    grouped = ME.drug_query(["Drug A", "Drug B"], ME.GROUPED)
    assert grouped == ('("Drug A" OR "Drug B") ("topline" OR "top-line" OR "primary endpoint" '
                       'OR "results from the Phase")')
    for q in (flat, grouped):
        assert " AND " not in q
    try:
        ME.drug_query(["x"], "and")
    except ValueError:
        pass
    else:
        raise AssertionError("an unknown form was accepted")


def test_the_form_is_chosen_by_recall_with_ties_in_a_fixed_order():
    v = ME.VARIANTS
    assert ME.choose_form({v[3]: 9, v[1]: 7}) == v[3]
    assert ME.choose_form({v[0]: 7, v[1]: 7, v[3]: 7}) == v[0]          # the filter, the FAQ's form
    assert ME.choose_form({v[1]: 5, v[2]: 5}) == v[1]
    assert ME.choose_form({v[0]: 0, v[1]: 0}) is None
    assert ME.choose_form({}) is None


def test_the_forms_filter_is_a_parameter_and_changes_the_cache_name():
    a = ME.request_params("q", 1, date(2020, 1, 1), date(2020, 1, 2))
    b = ME.request_params("q", 1, date(2020, 1, 1), date(2020, 1, 2), forms=True)
    assert "forms" not in a and b["forms"] == ME.FORMS_FILTER and ME.cache_name(a) != ME.cache_name(b)
    ids = [f"NCT{i:08d}" for i in range(100)]
    assert ME.control_draw(ids) == ME.control_draw(list(reversed(ids))) and len(ME.control_draw(ids)) == 20


def test_the_queries_are_direction_blind():
    q = ME.drug_query(["Drug A", "Drug B"])
    for word in ("met", "failed", "positive", "negative", "success"):
        assert f'"{word}"' not in q.lower()
    assert ME.drug_query([]) is None
    assert ME.nct_query("NCT01234567") == '"NCT01234567"'


def test_requests_and_their_cache_names_are_fixed():
    p = ME.request_params("q", 42, date(2020, 5, 31), date(2021, 6, 30))
    assert p == {"q": "q", "dateRange": "custom", "startdt": "2020-05-31", "enddt": "2021-06-30",
                 "ciks": "0000000042", "from": "0"}
    assert ME.cache_name(p) == ME.cache_name(dict(reversed(list(p.items()))))
    assert ME.cache_name(p) != ME.cache_name({**p, "from": "100"})


def _page(hits, total=None):
    return json.dumps({"hits": {"total": {"value": len(hits) if total is None else total},
                                "hits": hits}}).encode()


def _hit(adsh, fname, filed, forms, cik="0000000042"):
    return {"_id": f"{adsh}:{fname}", "_source": {"file_date": filed, "root_forms": forms, "ciks": [cik]}}


def test_a_response_parses_and_an_error_page_is_refused():
    body = _page([_hit("0000000042-20-000001", "ex99-1.htm", "2020-08-10", ["8-K"]),
                  {"_id": "x:y", "_source": {"root_forms": ["8-K"]}}], total=7)
    hits, total, bad = ME.parse_page(body)
    assert [h.filed for h in hits] == [date(2020, 8, 10)] and total == 7 and bad == 1
    for wrong in (b"<html>blocked</html>", b'{"error": "x"}', b'{"hits": {"hits": 3}}'):
        try:
            ME.parse_page(wrong)
        except ValueError:
            continue
        raise AssertionError(wrong)


def test_only_8k_and_6k_inside_the_window_count_and_the_earliest_comes_first():
    hits, _, _ = ME.parse_page(_page([
        _hit("a-1", "f.htm", "2020-09-01", ["8-K"]),
        _hit("a-2", "f.htm", "2020-08-01", ["10-Q"]),              # not an event form
        _hit("a-3", "f.htm", "2020-07-15", ["6-K/A"]),
        _hit("a-4", "f.htm", "2020-05-30", ["8-K"]),               # before the window
        _hit("a-5", "f.htm", "2021-07-01", ["8-K"]),               # after it
        _hit("a-6", "f.htm", "2021-06-30", ["8-K/A"])]))           # its last day
    got = ME.counted(hits, date(2020, 5, 31), date(2021, 6, 30))
    assert [h.adsh for h in got] == ["a-3", "a-1", "a-6"]


def test_the_document_url_drops_the_accession_dashes():
    h = ME.Hit(date(2020, 1, 1), ("8-K",), "0000000042-20-000001", "ex99-1.htm", "0000000042")
    assert ME.document_url(h) == "https://www.sec.gov/Archives/edgar/data/42/000000004220000001/ex99-1.htm"


def test_the_handcheck_draw_is_fixed_and_without_repeats():
    ids = [f"NCT{i:08d}" for i in range(200)]
    a = ME.handcheck_sample(ids)
    assert a == ME.handcheck_sample(list(reversed(ids))) and len(set(a)) == 50
    assert ME.handcheck_sample(ids[:7]) == sorted(ids[:7])
