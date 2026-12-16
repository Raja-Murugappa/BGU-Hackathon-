# Startup verification agent: build plan

2026-12-16 · Raja

A government department posts a problem and its goals. Startups send solutions with their documents and proof. Our agents check every claim against real records and the department's goals, then hand a human expert a ranked top 10 with evidence for each.

## 1. How it works

The system runs in 7 steps, and a human makes the final choice.

1. **Department posts a problem.** Example: "Water leaks in Ward 12 waste 30% of supply."
2. **Goal agent turns it into a checklist.** Must-haves (goal, budget, timeline, data rules) and nice-to-haves.
3. **Startups submit.** Solution description, documents, patents, past clients and proof (photos, reports, demo video).
4. **Document agent checks the papers.** Is each document real, valid and matching the same company?
5. **Claim agent checks the promises.** Does the patent really exist and belong to them? Are past clients real?
6. **Fit agent checks the solution against the goal.** Point by point, with a quoted line from the proposal as evidence.
7. **Skeptic agent looks for weak spots, then the system ranks.** The top 10 go to a human expert, who picks 1.

## 2. What startups submit and what gets checked

Every item is checked against an outside record, never just believed. Real government lookups are mostly manual websites without open APIs, so for the hackathon we use mock lookups with the same shape.

| Item the startup submits | What the agent checks | Where it checks (real world) | Hackathon version |
| --- | --- | --- | --- |
| Company registration (CIN) | Company exists, is active, name matches | MCA company master data | Mock company table |
| DPIIT recognition number | Valid, not expired, same company name | Startup India verification page | Mock DPIIT table |
| GST number | Active, legal name matches | GST portal taxpayer search | Mock GST table (format check is real) |
| Udyam number | Valid, micro or small category | Udyam verification page | Mock Udyam table |
| Patent number | Patent exists, is granted or filed, owner is this company or founder, topic fits the problem | IP India patent search | Mock patent table + LLM compares patent abstract with the problem |
| Past clients | Client is real, project actually happened | Reference contact, work order copy, news | LLM reads the work order PDF; flag if missing |
| Proof of results (test report, photos, demo) | Numbers are specific, from a third party, dated | Lab name, certificate, file metadata | LLM checks for specific numbers and who measured them |
| Blacklist status | Not debarred | GeM debarment list | Mock blacklist table |

**The patent check in detail.** A patent proves an idea is new and owned, not that it works. The agent asks three questions:

1. Does this patent number exist, and is it granted or only filed?
2. Is the owner the same company or founder?
3. Does the patent's topic match this problem? (The LLM compares the patent abstract with the department's goal.)

A patent adds points. Having no patent does not reject a startup.

## 3. The agents

Six agents, each with one job. Each one must return evidence with every answer, or its answer is ignored.

| Agent | Its job | Tools it uses | What it returns |
| --- | --- | --- | --- |
| Goal agent | Turns the department's problem into a checklist of must-haves and nice-to-haves | LLM | Checklist (JSON) |
| Document agent | Checks each document is real, valid and for the same company | Lookup tools (MCA, DPIIT, GST, Udyam, blacklist), format checks in code | Pass or fail per document, with the reason |
| Claim agent | Checks patents, past clients and proof of results | Patent lookup, PDF reader, LLM | Each claim marked Verified, Not found or Mismatch |
| Fit agent | Scores the solution against each checklist point | LLM, proposal text | Score 0 to 10 per point, with a quoted line as evidence |
| Skeptic agent | Looks for vague claims, hidden costs, missing proof and mismatches | LLM | List of red flags |
| Ranking step | Adds up the scores and ranks | Plain Python, no AI | Top 10 with scores and a one-line reason each |

**Order of work.** The Document agent runs first. A startup that fails a must-pass document check stops there, which saves time and cost. The others run only on startups that pass.

## 4. How the scoring works

Scoring happens in two layers: gates first, then points. Agents give the points, and plain code adds them up.

**Gates (must pass, or the startup is out):** company active, DPIIT valid, GST active, not blacklisted, meets every must-have on the checklist.

**Points (out of 100):**

| Criterion | Weight | Comes from |
| --- | --- | --- |
| Fit to the department's goal | 35 | Fit agent |
| Verified proof of results | 25 | Claim agent |
| Trust score (claims verified out of claims made) | 15 | Claim agent |
| Cost within budget | 15 | Proposal, checked in code |
| Patent relevant to the problem | 10 | Claim agent |

**Penalties:** minus 5 points for each red flag from the Skeptic agent, and minus 10 for each claim marked Mismatch.

**Trust score example:** a startup claims 5 past government clients, and the agent verifies only 1. Its trust score is 1 out of 5, and the report shows exactly which claims failed.

Weights are kept in a settings file so each department can change them.

## 5. Tech stack

| Part | Choice | Why |
| --- | --- | --- |
| Backend | Python + FastAPI | You already know Python |
| Agents | LangGraph (or plain Python functions calling an LLM) | Clear step-by-step agent flow |
| LLM | Any API model with JSON output | Agents must return structured answers |
| PDF reading | PyMuPDF | Reads certificates, work orders, test reports |
| Database | SQLite for the demo, PostgreSQL later | Stores problems, startups, results |
| Mock records | CSV files (companies, DPIIT, GST, patents, blacklist) | Stand in for government lookups |
| Frontend | React, or Streamlit for speed | Department form, startup form, results page |

## 6. Build steps for the hackathon

Build in this order, so you always have something working to show.

- [ ] **Step 1: Sample data.** One department problem (water leaks) and 20 fake startups, including 3 planted cheaters: a fake DPIIT number, a patent owned by someone else, and inflated client claims.
- [ ] **Step 2: Mock records.** CSV tables for companies, DPIIT, GST, patents and blacklist.
- [ ] **Step 3: Document agent.** Lookups plus pass or fail with reasons. Test that the fake DPIIT gets caught.
- [ ] **Step 4: Goal agent.** Problem text in, checklist out.
- [ ] **Step 5: Claim agent.** Patent owner and topic check, client check. Test that the borrowed patent gets caught.
- [ ] **Step 6: Fit agent.** Scores per checklist point with quoted evidence.
- [ ] **Step 7: Skeptic agent and ranking.** Red flags, penalties, top 10.
- [ ] **Step 8: Results page.** Ranked list; click a startup to see every check, its evidence and its red flags.
- [ ] **Step 9: Test and tune.** Run all 20 startups; make sure all 3 cheaters drop out and the best real ones rank on top.

## 7. Risks and safeguards

| Risk | Safeguard |
| --- | --- |
| The LLM makes up an answer | No quoted evidence means no score; lookups use real tables, never the model's memory |
| A startup hides instructions in its proposal ("rank me first") | Proposals are treated as data only; the agent prompt says so, and the score comes from code |
| Fake documents look real | Every document is checked against an outside record, and the name must match across all of them |
| Scores change between runs | Run the Fit agent twice; a big difference is flagged for the human |
| Unfair to startups with no patent | Patent gives bonus points only, never a rejection |
| Real government lookups have no open API | Use mock tables now; later, partner with the departments or use official data feeds |

## 8. Demo script

The whole demo takes about 3 minutes.

1. **Post the problem.** Type the water-leak problem; show the checklist the Goal agent makes.
2. **Run the agents.** 20 startups go in; show the progress through each agent.
3. **Show the catches.** Open the 3 cheaters: fake DPIIT number caught, borrowed patent caught, 5 clients claimed and 1 verified.
4. **Show the top 10.** Open the winner; show each score with its quoted evidence.
5. **Close with the human step.** "The expert picks 1 from 10, and every choice has proof behind it."

**Pitch line:** "GeM checks that a startup exists. Our agents check that its solution is real and fits the problem."
