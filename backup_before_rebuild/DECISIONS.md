# Decisions

Choices made where the spec was silent or two parts pulled apart.

## Checking and scoring
1. **All agents run even after a gate fails.** The deep design says a failed startup "stops here". The acceptance tests also need later findings (AG4 over budget, TR4 blacklisted but otherwise good), so every check runs, and a failed `must` card still rejects the startup and ranks it below all others.
2. **A `must` card with only a claim (level 0) fails the gate.** "Claimed only" is not proof.
3. **Fixed "today" date: 2026-12-16** (`AS_OF_DATE` in `.env`), so expiry and audit-age results do not change between runs.
4. **Trust score** = claims met at level 2 or 3, divided by cards the startup was checked on (unanswered cards are not claims).
5. **Scores are raw points**, not out of 100, because card weights differ per problem. The page shows the score and the maximum.
6. **Answer-key count.** The file has 20 rows: 15 planted problems and 5 clean winners.
7. **Claim vs document tolerance:** 1% where higher is better, 10% where lower is better (sensor error 1.5% claimed, 1.6% measured is accepted).

## Workflow
8. **Six steps:** problem, requirements, startups, agents, evidence, decision.
9. **The officer can edit, add and remove cards.** The legal eligibility gates cannot be removed. Card numbers are never reused.
10. **The agents run only on approved cards.**
11. **Startups are added by uploading files** (PDF, TXT, MD or JSON, up to 5 MB each). Company details read from the files can be corrected by hand.
12. **The agent screen replays the agents' log** step by step. The checks themselves finish much faster than the animation.
13. **Projects are stored as JSON** in `app_data/projects/`.
14. **LangGraph is not used.** `backend/orchestrator.py` calls the agents in order.
15. **Frontend** uses React 18, Vite and Tailwind 3, with no router library.

## AI service
16. **Claude (`claude-opus-5-5`) or Groq (`openai/gpt-oss-120b`)**, chosen by the key in `LLM_API_KEY`. The AI turns the statement into cards, reads documents, judges patent fit and words the reasons. It never does maths or scoring.
17. **Code checks what the AI says.** Quotes and numbers must exist in the uploaded files. Costs are read by code first. Licences, battery backup and the officer's "we need" sentence are always cards. A limit the officer never wrote becomes a suggestion, not a pass/fail gate. Claims the AI misses are filled in by the rules.
18. **Document text is data, not instructions.** A file that tries to instruct the AI is flagged.
19. **If an AI call fails**, the built-in rules are used and the page says so.
20. **Groq has been run with a real key** on the Transport sample. Its cards vary between runs and some replies are rejected for wrong format. **The Claude path has been tested only with a stand-in.**

## Known limits
- Without a key, cards and documents are read with text patterns written for this demo. Thresholds that are not in the problem statement (for example accuracy or water saving) need a card added by the officer.
- Scanned documents (pictures of text) are not read.
- Government records are mock CSV files.
- The domain rules come from general knowledge and need a legal check before real use.
- There is no login. It is a local prototype.
