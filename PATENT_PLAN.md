# Plan: check two real public patent documents

**Status: waiting for your OK. No code or data has been changed.**

## Read this first: three things that would not work as written

1. **The CVR patent would get a red flag.** The app also asks "is this patent about this problem?". Without an AI key it needs two shared words between the abstract and the public safety problem. There is only one: "security". With a key, the AI would probably say no too, because a home security system is not bus stand crowd alerts.
   - **My proposal:** for a "filed only" application that the startup owns, an off-topic result becomes orange **manual check** ("may not fit this problem"), not a red flag. Granted patents keep today's rule.
2. **This needs a change to `demo_data`, which so far has never been edited.** Also, `demo_data/make_demo.py` would erase hand edits.
   - **My proposal:** put all new rows in a new folder, `backend/real_patent_test/`, and load them at import. `demo_data` stays untouched and `expected_results.csv` does not need to change.
3. **The two PDFs should not go to GitHub.** Page 9 of the CVR PDF has a real signature and college stamp, and the certificate names real people.
   - **My proposal:** add `sample_uploads/real_patent_test/` to `.gitignore`. Tests then use short stand-in text, and one extra test reads the real PDFs only if they are there.

## What I found
| Check | Result |
| --- | --- |
| Certificate text readable | Yes: patent 400791, application 202141054061, "Patentee : 1.Sowmya M.R. 2.Dr. Santosh Kumar M.B." |
| CVR PDF text readable | Yes: 202641148646, owner on the line under "Name of Applicant(s)" |
| Demo patent PDFs (AG1, HC1, HC2) contain their number | Yes, so the new number check does not hit them |
| Registry already saved in your database | It is copied only once, so new rows must be added explicitly at import |

## What I would change

| File | Change |
| --- | --- |
| `backend/real_patent_test/` (new) | The 2 patent rows, CVR's company, DPIIT and GST rows, CVR's application, AG2's extra patent claim. Each row marked "Public record, typed in for testing". |
| `backend/import_demo.py` | Load the above. Add the patent card to the public safety sample problem. Version 4 to 5. No catalogue product is made for CVR. |
| `backend/names.py` (new) | One name cleaner: lowercase, no punctuation or list numbers, Pvt = Private, Ltd = Limited, owner order ignored. |
| `backend/agents/patent.py` | Use the cleaner. Published = "Application published, not granted yet", level 1. Read number and owner from the PDF. A typed number not in the PDF is a red flag. A picture or scan needs a person. Add the "Demo copy of public records, not a live InPASS lookup" line. |
| `backend/agents/record.py` | Use the same cleaner. |
| `backend/verify.py` | Stop reporting a missing patent number twice. |
| `backend/db.py`, `main.py` | New table and address for the officer's InPASS check (result, notes, name, time). It survives a re-run. |
| `frontend/src/steps/Results.jsx` | InPASS panel: button (opens in a new tab), Copy, Matches, Doesn't match, notes, name, "Waiting for officer check". The app never fills in or reads the InPASS page. |
| `frontend/src/App.jsx` | The banner says everything is fictional. Change it to add "except two public patent records used for testing". |
| `backend/tests/test_patent.py` (new) | Your four cases, name cleaning, and the officer check. |
| `.gitignore`, `README.md`, `BACKEND.md`, `DECISIONS.md` | As above. `.env` stays excluded. |

## Effect on the 20 answer-key rows
All 20 should still be caught. Scores below are worked out by hand and will be confirmed by running.

| Row | What changes |
| --- | --- |
| AG1 | Patent drops from level 2 to 1. Score 66.6 to 65.1. **Still first.** |
| AG2 | New red flag for 400791. Score 35.9 to about 30.9, lower trust. Still "WEAK" and not rejected. The answer-key sentence does not mention the patent. |
| PS1 to PS4 | New unanswered patent card. Scores unchanged, maximum 76 to 81. PS1 still first, with "did not answer" added to its watch list. |
| HC1, HC2 | No change expected (Granted patent). |
| Other 12 | No change. |

**CVR itself will show as rejected**, because it only has a patent and fails the public safety must-haves. It is not part of the answer key.

## Effect on the 29 tests
All should pass. These touch the changed code:

| Test | Why it matters |
| --- | --- |
| `test_clean_startup_ranks_first` (agriculture, public safety) | AG1 and PS1 must stay first with no red flags |
| `test_agriculture` | AG2's trust must stay below AG1's |
| `test_answer_key_all_caught`, `test_answer_key` | All 20 rows |
| `test_new_startup_end_to_end` | It uploads a datasheet as the patent document and types "1", so the patent result changes. Its assertions do not look at it. |
| `test_sample_catalogue_and_recognitions` | Public safety products gain an optional patent document |

## What I need from you
1. **The InPASS values for 400791:** `in_force` and `renewal_paid`. You left them as `<FROM_INPASS>`, and I will not guess. The certificate only says renewal fees fall due every 23 November from 2023.
2. **OK for the three proposals at the top?**
3. **Co-owners:** should one of two named owners claiming alone pass? I propose yes, with the other owner named in the result.
4. **Fictional numbers for a real college:** CVR is not a company, and the app will show invented registration numbers as "met". I propose obviously fake numbers, its real state (Telangana), and "test record, invented numbers" on each of those lines. OK?

Two smaller defaults unless you say otherwise: the officer's InPASS answer does **not** change the score, and if a patent is set to "required", a filed-only application passes that gate with weak proof.
