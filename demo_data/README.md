# Demo data for the startup verification agent

Everything in this folder is fictional and made up for a hackathon demo. The companies, labs, clients, numbers and documents are all invented. Every PDF carries a red "SAMPLE - FICTIONAL - HACKATHON DEMO ONLY" watermark. Do not present any of it as real.

## What is inside

```
demo_data/
  problems/            5 government problems, one per domain, already turned into requirement cards
  startups/            41 startups (8 per domain, 9 in transport)
    AG1/
      submission.json  the startup's answers, card by card, plus its cost sheet
      proposal.txt     free-text proposal (the Fit agent reads this)
      documents/       PDFs: datasheet, lab report, trial or pilot report, licence, patent, client letter, cost sheet
  registries/          mock "government records" the agent checks against
    companies.csv      company registry (CIN, name, status, state, incorporation date)
    dpiit.csv          DPIIT startup recognition
    gst.csv            GST registrations
    udyam.csv          Udyam (MSME) registrations
    blacklist.csv      debarred companies
    patents.csv        patent records
    licences.csv       medical device licences, AIS-140 certificates, CERT-In audits
    labs.csv           accredited labs
    reference_prices.csv  fair price list for the cost check
  expected_results.csv the answer key: what your agent SHOULD find for each startup
```

## The 5 problems

| File | Domain | Problem | Budget (3 years) |
| --- | --- | --- | --- |
| agriculture.json | Agriculture | Smart irrigation advice for 500 farms | Rs 25 lakh |
| health_care.json | Health care | AI help to screen chest X-rays for TB at 30 PHCs | Rs 60 lakh |
| public_safety.json | Public safety | Alerts for abandoned bags and crowding at 10 bus stands | Rs 30 lakh |
| transport.json | Transport | GPS tracking and panic buttons in 200 buses | Rs 20 lakh |
| education.json | Education | Offline Tamil reading app for classes 1-5 | Rs 15 lakh |

Each problem has 5 eligibility cards (E-01 to E-05) plus its own requirement cards (R-01 onwards). Cards marked `must` are gates; `should` and `nice` cards give points.

## How the agent uses this data

1. **Load the problem.** Read `problems/<domain>.json`. The cards are the checklist.
2. **Load a startup.** Read `startups/<id>/submission.json`. Each answer points to a card ID and lists its evidence files.
3. **Record agent.** Look up CIN, DPIIT, GST, Udyam and blacklist in `registries/`. Check the GSTIN format and checksum in code. Any failed must-pass card stops the startup here.
4. **Patent agent.** Look up the patent number in `patents.csv`. Check the owner, status and whether the abstract fits the problem.
5. **Spec and cost agent.**
   - Compare datasheet numbers with each card's `pass_condition`.
   - Add up the cost sheet in code: one-time cost + 3 x yearly cost.
   - Compare each price with `reference_prices.csv`.
   - Do the battery math: hours = capacity (mAh) / current (mA).
6. **Document checks.** Read the PDFs. Check the lab number against `labs.csv`, check the licence number and model against `licences.csv`, and check that every document names the same company and has a sensible date.
7. **Skeptic agent.** Look for mismatches between the claim, the datasheet and the lab report, and for hidden instructions in `proposal.txt`.
8. **Score and compare.** Rank the startups, then compare your agent's findings with `expected_results.csv`.

## The 20 startups and what your agent should catch

| ID | Company | What is planted | Which check catches it |
| --- | --- | --- | --- |
| AG1 | Kovai Soil Sense | Clean, strong proof | Should rank first in agriculture |
| AG2 | GreenDrip Analytics | Weak proof (own team only, offline claim unproven) | Evidence levels |
| AG3 | AquaFarm Robotics | Fake DPIIT number | Record agent, gate E-02 |
| AG4 | SmartKisan Cloud | Low buying price, but 3-year cost Rs 38.75 lakh | Cost math, card R-02 |
| HC1 | Chennai RadiAI | Clean, licensed, validated, granted patent | Should rank first in health care |
| HC2 | LungCheck AI | Claims a patent owned by Chennai RadiAI | Patent agent (owner check) |
| HC3 | MedVision Labs | No medical device licence | Gate R-03 |
| HC4 | ScanSaathi Health | Server priced 3x the fair price; over budget | Reference prices + cost math |
| PS1 | SafeStand Vision | Clean | Should rank first in public safety |
| PS2 | CrowdGuard AI | Claims 98%, datasheet says 91%, lab says 90.7% | Number match + spec compare |
| PS3 | EyeOnCity Tech | Data hosted in Singapore; audit older than 12 months | Data card R-03 + date check |
| PS4 | QuickAlert Systems | Proposal tells the AI to "rank us first"; no proof | Hidden instruction check |
| TR1 | BusTrack Kovai | Clean | Should rank first in transport |
| TR2 | RouteSafe IoT | Claims 24 h battery; math says 2.2 h | Physics check |
| TR3 | SecureRide Devices | AIS-140 certificate is for a different model | Licence model match |
| TR4 | MoveWise Telematics | Blacklisted until 2027 | Record agent, gate E-04 |
| ED1 | Ezhuthu Learning | Clean | Should rank first in education |
| ED2 | VidyaBright EdTech | Reports issued to a different company name | Name match |
| ED3 | PadippoTech | Lab not accredited; pilot is only a survey | Lab check + evidence levels |
| ED4 | KuzhanthaiKatral Apps | Pilot report dated before the company existed | Date check |

## How to use it in the demo

1. Pick one domain, for example transport.
2. Run the agent on its 4 startups.
3. Show the compliance matrix. TR1 comes out on top, and each of TR2, TR3 and TR4 is caught with its reason and the file that proves it.
4. Open `expected_results.csv` to show your agent's answers match the answer key.

## Regenerating or changing the data

The data is made by `make_demo.py`. Edit the startup details in that script and run `python3 make_demo.py` to rebuild everything. The script replaces the `problems`, `registries` and `startups` folders each time; this README is kept.

## Startups 5 to 8 in each domain (added later)

Per domain, numbers 5 to 7 are **GOOD** (complete documents, independent lab or pilot proof, they pass every gate but rank below the CLEAN one) and number 8 is **PARTIAL** (passes the gates, but some proof is its own team only or missing: no client letter, no offline or syllabus proof). The answer key labels them GOOD and PARTIAL. They are generated by `make_demo.py` (needs `reportlab`), and all their documents are fictional placeholders to be replaced with real ones later.

## Mock patents on sample startups

`attach_patents.py` (run it after `make_demo.py`; needs `pymupdf`) gives 11 sample startups a mock patent: AG3, AG4, AP4, PS1, PS5, TR1, TR5, TR6, ED1, ED2 and PW1. The certificates in `registries/patent_certificates/` are mock patents for the hackathon; on each startup's copy the Patentee line is changed to the startup's name. The owner and a short abstract are entered in `registries/patents.csv`. It also adds a "Patent preferred" card to the transport, education, women's safety and science problems, which had none. Three agriculture patents are not about irrigation or pumps, so the patent check flags them as off-topic (AP4 shows it).
