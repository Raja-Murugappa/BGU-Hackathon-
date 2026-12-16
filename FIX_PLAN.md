# Fix plan: make StartupBridge work for any new problem and startup

Step 0 only. No code has been changed for this plan.

## Questions for you before I start

**1. A number that is not in our records: fail, or manual check?**
Your Step 4 says "not found → needs manual check, do not fail". Your Step 5 says all planted issues must still be caught. These clash for **AG3 (AquaFarm)**: its DPIIT number is not in the registry, and `expected_results.csv` says it must be **rejected**.
- **A (recommended):** each published problem has a setting "our records are complete". It is on for the 5 demo problems (missing = fail) and off for new problems (missing = manual check). The answer key stays exactly as it is.
- **B:** always manual check. AG3 shows "needs manual check" and is not recommended until an officer checks it. I change the answer-key rule and its test for AG3.

**2. Storage.** The app saves JSON files today. I plan to move to **SQLite** (built into Python, nothing new to install). Your current test projects in `app_data/projects/` would stay on disk but no longer appear. OK?

**3. No login.** The startup page will be a separate "Startup portal" link that anyone can open. That is enough for a demo. OK?

Reply "OK A" (or "OK B") to start Step 1. Say if 2 or 3 should differ.

## What only works with the demo data

### File names
| Where | What is tied to the demo | Fix |
| --- | --- | --- |
| `backend/agents/spec_cost.py:44,62` | Cost sheet found only as `cost_sheet.pdf`; otherwise cites `submission.json` | Read the "cost" slot |
| `backend/agents/spec_cost.py:122-124` | Model read from `datasheet.pdf`, skips files with "licence" in the name | Typed "Model offered" value, checked against the technical slot |
| `backend/agents/documents.py:86` | Level 3 if the name starts with `client_letter` | Level comes from the slot type (client letter, accredited lab report) |
| `backend/agents/reader.py:28,121-124` | `cost_sheet` excluded, proof matched on file name stems and `demo_` | The slot says which card a file proves |
| `backend/agents/reader.py:32-42` | Claim or proof decided by "proposal", "application", "submission" in the name | Slot type decides |
| `backend/agents/skeptic.py:27` | Reports `proposal.txt` and `application_form.txt` | Use the stored file's own name |
| `backend/projects.py:141-143,152` | Builds fake files for demo startups, special case for `submission.json` | Removed: the import script creates real uploads |

### Paths to `demo_data`
| Where | What | Fix |
| --- | --- | --- |
| `backend/data_loader.py:16` | Registries read straight from CSV, read-only | Copy into the database once; checks and the Admin page use the database |
| `backend/data_loader.py:27,51,58` | Problems and startups loaded from folders | Used only by the import script |
| `backend/projects.py:14,66-68` | Eligibility cards borrowed from `agriculture.json` | Move to the slot and card config |
| `backend/agents/domain.py:27` | Hidden rules read from sample problem files | Domain templates in config |
| `backend/main.py:45-46,227` | Sample texts and documents served from demo folders | Serve from the database and `uploads/` |
| `backend/answer_key.py:42-44`, `backend/orchestrator.py:49-53` | Answer key runs from demo folders, not the website's path | Run on the imported demo records |
| `backend/make_sample_uploads.py:8-16` | Builds practice files from demo folders | Keep; it is only a helper |

### Startup IDs and card IDs
| Where | What | Fix |
| --- | --- | --- |
| `backend/answer_key.py:23,33,36,37` | Checks `R-01`, `R-03`, `R-04`, `R-07` | Keep internally; the import keeps the same IDs |
| `backend/answer_key.py:25` | Expects a cost of exactly 3875000 | Keep (demo test only) |
| `backend/agents/record.py:35-73` | Fixed `E-01` to `E-05`, state must be "Tamil Nadu" | Eligibility cards and the state rule come from config |
| `backend/agents/report.py:9` | Writes card IDs into the reason ("fails R-03") | Use the requirement's title |
| `backend/orchestrator.py:64` | "does not fully meet: R-.." | Use titles |
| `frontend/src/steps/Requirements.jsx:89,101,120` | IDs shown | Titles only |
| `frontend/src/steps/Results.jsx:64,94,128` | IDs shown | Titles only |
| `frontend/src/steps/Startups.jsx:97,118,138,167` | Card IDs and startup IDs shown | Titles and company names |
| `backend/tests/*.py` | Demo IDs `AG1` to `TR4` | Keep for demo tests; add new-problem tests |

### Values that come from `submission.json` or from demo wording
| Where | What | Fix |
| --- | --- | --- |
| `backend/data_loader.py:49` | Claimed values, evidence links and cost lines come from `submission.json` | Typed values per slot, typed cost lines |
| `backend/agents/reader.py:20-25` | Claim patterns match demo phrasing ("up 30%", "25-30% water") | Typed values replace guessing |
| `backend/agents/reader.py:46-56` | Company details guessed from text | Typed company form |
| `backend/agents/reader.py:59-74` | Cost lines only as `item x 10: Rs ...` | Typed cost table, checked against the uploaded sheet |
| `backend/agents/reader.py:145,151,154` | Numbers must look like `MD-`, `AIS-`, `AUD-`, `IN-DEMO-` | Typed licence, audit and patent numbers |
| `backend/agents/documents.py:8-18` | Numbers found only in demo sentence forms | Look for the typed value in the document; keep patterns to find other values |
| `backend/agents/documents.py:48-58,64-65` | Needs labels "Tested for", "Report date", "Lab accreditation no." | Typed date, lab name and number; labels remain a second check |
| `backend/agents/spec_cost.py:84` | Battery needs "Battery ... mAh" and "Average current ... mA" | Typed capacity and current |
| `backend/agents/spec_cost.py:175,200` | Lab number and data region read by exact label | Typed values |
| `backend/agents/spec_cost.py:32` | Reference price matched by item name prefix | Startup picks the item type in the cost table |

## Plan by step

1. **Slots.** New `backend/document_slots.json` covering all 15 requirement types, with title, question, why_needed, required, accepted types, typed fields and checks. A card's kind (licence, battery, cost...) picks the specific slot; its type is the fallback. Slots that ask for the same document are merged and linked to both cards. Test: every type gives at least one slot, no title contains an ID.
2. **New problem to publish.** Form with title, domain, problem text, 3-year budget, scale, patent rule, deadline. Cards from the AI if a key is set, else the domain template plus your values. Edit cards, review slots, "Approve and publish". Database tables: problems, cards, slots, startups, documents, registry rows, results. Test: create and publish through the API.
3. **Startup portal.** Pick a published problem; checklist in 5 sections; upload, typed fields, status, progress bar; Submit blocked until required slots are filled. Files saved as `app_data/uploads/<problem_id>/<startup_id>/<slot_name>.<ext>`. PDF, JPG, PNG, up to 10 MB, file contents checked. Re-upload allowed until submit. Test: missing slot blocks submit.
4. **Verification.** All checks read the database and uploaded files. PDF text by pypdf; images "needs human review". Each typed value must appear in its document. New finding status "needs manual check" (amber), which never rejects by itself (subject to question 1). Admin → Records page to add and edit registry rows.
5. **Demo import.** Script maps each demo PDF to its slot, typed values from `submission.json`. Demo startups with missing documents (for example HC3 and PS4) are imported as they are; the submit block does not apply to the import. All 20 planted issues tested, plus one new problem and new startup through the same code the website uses.
6. **Look.** One navy colour, white and grey, status colours only for meaning, one font, tables, plain wording, no emojis or gradients. Small "SAMPLE DATA - FICTIONAL" banner. Screenshot and review every page.

## Things to know
- A startup with a required licence it does not have cannot submit. That follows your Step 3.
- Typed values are the startup's claims. A value counts as proof only when it is found in the document or in our records.
- The screens change a lot (Steps 2, 3 and 6). The checking and scoring code is kept and given new inputs.
- `demo_data` is not changed.
