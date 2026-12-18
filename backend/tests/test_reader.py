"""The document reader (agents/reader.py) and the proof level (W1, W2)."""
from agents import documents as docs
from agents import reader
from agents.spec_cost import value_card

LAB_REPORT = """Test report
Issued by: Kongu Electronics Test Centre (fictional)
Lab accreditation no.: LAB-DEMO-1101
Tested for: Kovai Soil Sense Pvt Ltd
Result: Measured accuracy +/-2.1% across 3 soil types
Report date: 2026-04-10"""


def test_template_wording_reads_as_before():
    found = reader.read(LAB_REPORT)
    assert found["lab_no"] == "LAB-DEMO-1101" and found["date"] == "2026-04-10"
    assert found["values"]["accuracy_pct"]["value"] == 2.1
    assert {found["sources"]["lab_no"], found["values"]["accuracy_pct"]["source"]} == {"label"}


def test_other_labels_units_and_dates():
    text = """Certificate of testing
Issuing organisation: Kongu Electronics Test Centre (fictional)
NABL accreditation number: LAB-DEMO-1101
Client: Kovai Soil Sense Pvt Ltd
Cell capacity: 19 Ah Li-ion
Mean current draw: 1500 µA
Water use reduced by 24 percent across 120 farms
Date of issue: 10 April 2026"""
    found = reader.read(text)
    assert found["issuer"] == "Kongu Electronics Test Centre (fictional)"
    assert found["lab_no"] == "LAB-DEMO-1101" and found["issued_for"] == ["Kovai Soil Sense Pvt Ltd"]
    assert found["capacity_mah"] == 19000 and found["current_ma"] == 1.5
    assert found["values"]["water_saving_pct"]["value"] == 24
    assert found["date"] == "2026-04-10"
    assert found["sources"]["lab_no"] == "pattern"


def test_sentences():
    text = ("This document was issued by Kongu Electronics Test Centre (fictional).\n"
            "The laboratory holds accreditation number LAB-DEMO-1101.\n"
            "The tests were carried out for Kovai Soil Sense Pvt Ltd.\nThe report is dated 10/04/2026.")
    found = reader.read(text)
    assert found["issuer"] == "Kongu Electronics Test Centre (fictional)"
    assert found["lab_no"] == "LAB-DEMO-1101" and found["date"] == "2026-04-10"
    assert found["issued_for"] == ["Kovai Soil Sense Pvt Ltd"]


def test_saving_from_before_and_after():
    found = reader.read("Water consumption dropped from 100 to 76 kL per acre")
    assert found["values"]["water_saving_pct"]["value"] == 24


def test_ai_answers_must_be_in_the_document():
    text = "Datasheet\nCell capacity: 19 Ah\nAverage current draw 1.5 mA"
    reply = {"issuer": "Made Up Labs", "issued_for": ["Kovai Soil Sense Pvt Ltd"], "date_as_written": "",
             "lab_accreditation_no": "LAB-DEMO-9999", "model": "", "data_region": "",
             "battery_capacity": {"value": 19, "unit": "Ah", "quote": "Cell capacity: 19 Ah"},
             "average_current": {"value": 0.9, "unit": "mA", "quote": "Average current draw 1.5 mA"},
             "values": [{"metric": "uptime_pct", "value": 99.9, "unit": "%", "quote": "Uptime 99.9%"}]}
    kept = reader.checked(reply, text)
    assert kept["capacity_mah"][0] == 19000                    # unit converted by code
    for dropped in ("issuer", "issued_for", "lab_no", "current_ma"):
        assert dropped not in kept                             # not in the text, or not in its quoted line
    assert kept["values"] == {}


def test_ai_is_off_without_a_key():
    assert reader.read(LAB_REPORT, ai=True)["note"] == ""      # tests have no key: rules only, no call


STARTUP = {"company_name": "Kovai Soil Sense Pvt Ltd", "incorporated": "2022-06-15"}


def startup_with(files: dict) -> dict:
    return {**STARTUP, "documents": files, "images": [], "readings": {}}


def test_proof_level_comes_from_the_author_not_the_file_name():
    own = "Product datasheet\nIssued by: Kovai Soil Sense Pvt Ltd (fictional startup)\nAccuracy: +/-2%"
    letter = ("Client reference letter\nIssued by: Sample Village Panchayat (fictional)\n"
              "About: Kovai Soil Sense Pvt Ltd\nDate: 2026-09-01")
    s = startup_with({"client_letter.pdf": own, "letter.pdf": letter})
    assert docs.level_of(s, "client_letter.pdf") == 1           # the startup's own file in the letter slot
    assert docs.level_of(s, "letter.pdf") == 2                  # a third party, but not in any registry


def test_unaccredited_lab_number_is_not_level_3():
    fake = LAB_REPORT.replace("LAB-DEMO-1101", "LAB-DEMO-0000")
    assert docs.level_from(reader.read(fake), STARTUP) == 2


def test_unreadable_value_asks_a_person_instead_of_failing():
    card = {"id": "R-01", "pass_condition": {"water_saving_pct": {"min": 20}}}
    s = startup_with({"trial.pdf": "Trial report\nIssued by: Kovai Soil Sense Pvt Ltd (fictional startup)\n"
                                   "Irrigation needs went down a lot this season"})
    answer = {"claim": "24% water saved", "claimed_values": {"water_saving_pct": 24}, "evidence_files": ["trial.pdf"]}
    findings = value_card(card, s, answer)
    assert [(f.status, f.code) for f in findings] == [("manual", "value_unreadable")]


def test_a_value_is_not_taken_from_the_next_fact_on_the_line():
    found = reader.read("Screens show: 30 percent water saving; Accuracy ±1.5 percent; SMS fallback")
    assert found["values"]["water_saving_pct"]["value"] == 30
    assert found["values"]["accuracy_pct"]["value"] == 1.5
