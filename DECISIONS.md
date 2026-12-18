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

## Workflow (rebuilt from the STEP 0-6 spec, see FIX_PLAN.md)
8. **Officer side has six tabs:** problem, requirements and documents, applications, run checks, evidence, decision. **Startups use a separate portal** (`#/portal`).
9. **New problem form:** title, department, domain (5 sample domains plus Other), problem text or an uploaded PDF/Word/TXT file, 3-year budget, scale, patent rule (Required / Preferred / Not needed), deadline. The AI (or the domain template without a key) drafts the cards; the budget and patent cards always come from the form, not from the AI.
10. **The officer can edit, add and remove cards.** The legal eligibility gates cannot be removed. Card numbers are never reused and **never shown** on any page; requirements are named by their text.
11. **Document slots are generated from the cards** using one config file, `backend/document_slots.json` (card type -> document, question, section, typed fields). A document that proves two cards is asked for once. Changing the cards makes the slots again, unpublishes the problem and clears old results.
12. **Startups upload one file per slot** (PDF, JPG or PNG, up to 10 MB; the type is checked from the file's first bytes, not its name). Files are saved as `app_data/uploads/<problem>/<startup>/<slot>.<ext>`. A file can be replaced until the startup submits. Submit is blocked, with a list of what is missing, until every required document, typed value, company number and one cost line is there.
13. **Each typed value must appear in its document.** If not: "X: 'value' was not found in <document>", which fails that requirement. A typed whole number matches a rounded one in the document (typed 8, document 7.9); 98 never matches 91.
14. **Pictures (JPG/PNG) are not read.** They get "needs a person to read it" (amber), never a pass.
15. **New status "Manual check" (amber).** A number that is not in our records gives "Not in our records: needs manual check". It does not fail the startup by itself, but such a startup ranks below clean ones. Found in the records but different = red flag.
16. **The 5 sample problems keep "records complete" on**, so a fake number there still fails (AG3 fake DPIIT stays caught). New problems have it off. This is the one place where the spec's "never fail automatically" and the answer key pulled apart.
17. **Storage is SQLite** (`app_data/startupbridge.db`), one JSON row per problem, card, slot, startup, document, result and record. **Logins**: see item 35.
18. **Government records are copied once** from demo_data's CSV files into the database. The Records page edits the copy; demo_data is never changed.
19. **Sample data is imported** by `backend/import_demo.py` (also run automatically at start, and again whenever its version number changes). The sample startups keep their original file-to-card links so all 40 answer-key rows still match. Their typed values are put on the document that states them.
20. **Look:** marigold yellow (`sun`) with deep teal (`deep`), on white and a warm off-white page. Yellow is for the main buttons, the active tab and menu item, and thin accent lines; deep teal is for the header, links and table headers. Status colours carry meaning only (green verified/met, red problem, orange manual check or weak proof, grey not uploaded); manual check moved from amber to orange so it is never confused with the yellow of the site. One system font, no gradients, glow, icons, emojis or animations except a small loading spinner. **Soft and rounded (December round):** boxes and tables are rounded white cards with a hairline border and a very light teal-tinted shadow (this replaces the earlier "no shadows"); tags are pills; hover only turns a border yellow. Tables are rounded by CSS alone, so no page needs a wrapper. The colours are in `frontend/tailwind.config.js`. Checked by screenshots at 1366 px.
21. **Removed:** the old upload-and-guess startup page, the agent animation screen, `projects.py`, `agents/reader.py`, `make_sample_uploads.py` (a copy is in `backup_before_rebuild/`). The `sample_uploads/` folder is kept and can be used to try the portal.
22. **The checks run as a LangGraph workflow** (`backend/graph/`, December round). `evaluation.py` sends each startup down its own branch; inside it the intake, record, spec and cost, and patent agents run side by side, then skeptic, scoring and report. `posting.py` drafts the cards: AI first, the built-in rules if that gives nothing. LangGraph only decides what runs when: every check is still in `agents/` and `scoring.py`, and the output is identical to the old `orchestrator.py` (`tests/test_graph_parity.py` compares it with results saved before the change). `USE_LANGGRAPH=0` in `.env` goes back to the old orchestrator; `GRAPH_CONCURRENCY` (default 4) limits how much runs at once, for Groq's per-minute limit. No checkpointer: a run is short and repeating it is safe. Frontend: React 18, Vite, Tailwind 3, no router library.

## Catalogue and Recognition (December round, structure taken from GeM, nothing else)
23. **GeM is used for structure only:** register as a seller once, products by category, a seller page, counters. No GeM name, logo or government emblem. The SAMPLE DATA banner stays.
24. **A company is registered once** (`backend/sellers.py`): name, the same numbers as the application form, a short "about" and the registration certificate. Its badges come from the existing record agent with "records complete" off, so a number not in our records is orange "manual check", never a fail. Badge words follow the result: "Not debarred" when clear, "On the debarment list" when not.
25. **Products** (`backend/products.py`) belong to a company. The documents a product needs (its "perfect documents" list) are built from the sample problem of its category: its requirement cards without eligibility and budget, through the same slot rules as a problem, plus a datasheet (required), a price list and a client letter (`product_documents` in `document_slots.json`). "Other" gets only those three.
26. **A product is listed only when nothing is missing** (documents, typed details, description, price, and the company's numbers and certificate). Typed values are looked for in their document, licences are checked like on a problem, and text that tries to instruct the evaluator is shown as a warning. The battery maths, prices and full record checks run when the product is offered for a problem. A detail typed for another document of the product stays there.
27. **Products of a debarred company are not shown** in the catalogue; the company page says why. Company pages stay public; only the owner sees its unlisted products and applications (item 35).
28. **Applying with a product** copies the company details, the certificate, every document the problem asks for that the product has, the matching typed values and the price into a new application. Everything stays editable until Submit, and the checks and scores are unchanged. Applying with only a company name is still possible.
29. **Recognition** (`backend/recognition.py`): when an officer marks a final choice, one record per problem is written (department, problem, company, product, date). Running checks again keeps it; deleting the problem removes it. The officer's note stays private.
30. **Sample data for the catalogue:** each of the 40 sample startups becomes a company and one listed product built from its own documents. Product names were written from each proposal. Details are what the startup typed plus what its own documents state, read the way the checks read them; nothing is made up, so a few stay missing and the page says so. The 5 clean startups (AG1, ED1, HC1, PS1, TR1) are shown on Recognition as chosen by their fictional departments, marked "Sample".
31. **Submit and Publish** are also allowed when there are unsaved changes: the click saves first and the server checks again. The PDF text cache holds 1,024 files so the catalogue and the officer pages do not push each other out.
32. **Catalogue pictures:** a product without a photo shows a simple drawing of its category (bus with GPS pin, soil sensor, reading app, CCTV camera, chest X-ray, parcel for Other) in the site colours, marked "Illustration" so it is never taken for a photo of the product. An uploaded photo always replaces it. The drawings are inline SVG in `frontend/src/ui.jsx`, so no image files or outside sources are used.
33. **Hero on the home page** (`frontend/src/pages/Hero.jsx`, styles at the end of `index.css`): the name StartupBridge flips in letter by letter in 3D, a line about how the site works flips to the next every 5 seconds (hover pauses it, dots pick one), and a stack of three checked documents floats in 3D and leans towards the mouse. CSS 3D only, no new library. The lines were written for this site and are not attributed to real people. With "reduce motion" turned on in the computer's settings, everything stays still. The officer's problem list stays on the home page, under the hero. The hero's name and lines use Playfair Display, an elegant serif, installed as a local npm package (`@fontsource-variable/playfair-display`) so it works offline. Everything else keeps the one plain font. The header shows only the name StartupBridge.

34. **Startups use the simple portal again** (17 December): the menu item is **Startup portal**, a list of published problems where a startup types its company name and uploads documents. The company dashboard and product forms (items 24-28) are no longer linked anywhere; their code and the catalogue stay, so they can be linked again.
35. **Two separate logins, no email** (18 December): a **Log in** button at the top offers Government and Startup. Government = Officer ID + password, added by the administrator (`python auth.py officer`). Startup = username + password, made on the sign-up page together with the company; one account owns one company. Passwords are scrypt hashes; a login gives a 12-hour token, stored only as a hash. The server checks roles: officer routes (problems, records, checks, choice) are government-only; company, product and application writes are owner-only; submitted documents open for officers and the owning company. Each startup application now belongs to the logged-in company, so the company-name box is gone and a listed product fills the application. Sample logins (`officer`, and each sample company's id in lower case, e.g. `tr1`) exist unless `SAMPLE_LOGINS=0`. Catalogue files (photos, product documents) stay public because they are shown in `<img>` tags.

35. **Patent records and InPASS:** the patent registry is a typed copy of public records. Real InPASS checks are done by an officer and recorded beside the finding; they do not change the score. Published = not granted (level 1, never counted as verified). One of several named owners may claim a patent. For patent 400791 "in force" and "renewal paid" were not checked on InPASS and are recorded that way.

## AI service
16. **Claude (`claude-opus-5-5`) or Groq (`openai/gpt-oss-120b`)**, chosen by the key in `LLM_API_KEY`. The AI turns the statement into cards, reads documents, judges patent fit and words the reasons. It never does maths or scoring.
17. **Code checks what the AI says.** Quotes and numbers must exist in the uploaded files. Costs are read by code first. Licences, battery backup and the officer's "we need" sentence are always cards. A limit the officer never wrote becomes a suggestion, not a pass/fail gate. Claims the AI misses are filled in by the rules.
18. **Document text is data, not instructions.** A file that tries to instruct the AI is flagged.
19. **If an AI call fails**, the built-in rules are used and the page says so.
20. **Groq has been run with a real key** on the Transport sample. Its cards vary between runs and some replies are rejected for wrong format. **The Claude path has been tested only with a stand-in.**

## Known limits
- Without a key, cards and documents are read with text patterns written for this demo. Thresholds that are not in the problem statement (for example accuracy or water saving) need a card added by the officer.
- Pictures and scanned documents are not read; they are marked for a person to read.
- Government records are mock tables (editable on the Records page).
- The domain rules come from general knowledge and need a legal check before real use.
- Logins are prototype-grade: no HTTPS, no password reset, no sign-up rate limit (item 35).
- A typed value is asked for on a requirement's main document only. If the datasheet does not state it but a lab report does (TR1's alert delay), it shows as not found in the datasheet.

## Anti-template checklist (30 points)

The site was checked against a 30-point list of habits that make a page look auto-generated. Only the look and the wording changed.

- Body text is Source Sans 3 (installed with npm, works offline); Playfair Display is used for the hero and page titles.
- White is a warm off-white. Yellow now marks only the main button, the current menu item or tab, and a few data accents. Corners are 6px everywhere (this replaces the larger rounding of the "soft and rounded" style).
- Boxes and shadows were removed where a line is enough: home page counts, catalogue categories, product and company details, recognition entries.
- Hero: the label above the title, the "Checked" stamp, the placeholder bars and the endless drifting motion are gone. The 3D stack and the rotating lines stay because they were asked for.
- Phones: no page scrolls sideways; wide tables scroll inside themselves; the hero documents are hidden.
- Wording: "(s)" plurals written out, "details" links say "see proof", and a two-line note about the project is in the footer.
- Kept on purpose: the grid of product cards (it is a catalogue).
- The Answer key page was removed from the website. The comparison with expected_results.csv still runs in the tests and at /api/answer-key.
- The sample-data banner at the top of every page was removed on request (this replaces the earlier rule to keep it). Sample entries are still tagged "Sample".
- The footer text was removed on request.
- The 20 sample products show freely licensed photos from Wikimedia Commons and Openverse (frontend/public/products, credits in frontend/src/productPhotos.json). They are labelled "Representative photo" because they are not the seller's own product; the product page credits the photographer. A photo uploaded by the seller replaces it.

## Editorial restyle (layout idea from tresmarescapital.com/en/about)

Only the style was taken; no logo, photos, text or code from that site. This replaces the yellow and teal colours, the 3D document stack and the rounded corners.

- Near-white background, navy text, one blue accent. Red, amber and green still mean only check results.
- Large headings (Instrument Sans) with the explanation beside them; large serif figures for steps and lists (Playfair Display).
- Thin fixed menu bar with a dark "Post a problem" button.
- Smoothness: pages fade in, hover colours ease, catalogue photos zoom slightly. Turned off for people who turn off motion.
- Later the same day the yellow and teal colours and the 3D document hero were put back on request. The rest of the editorial layout stays.
- Top bar: the name in the hero's serif with "Bridge" in yellow italics, menu in spaced capitals (Jost) with a yellow line under the current page, and an outlined "Post a problem" button. It stays fixed on laptops, not on phones, so it does not cover the screen.
