# AI log

**Tool:** Claude Code (Claude Opus 5.6), used throughout.

**How the work was split:** the AI wrote nearly all the code, tests and documents. I picked the problem, set the direction, and asked for changes when the result was not what I wanted. The project itself uses no AI and calls no outside service, so its answers do not depend on a model.

## What I used it for

| Task | What it did |
|---|---|
| Choosing a problem | Compared all three briefs and recommended this one, because its answer can be proved |
| Understanding the data | Counted repeats, blanks, date formats, units and value ranges before any code was written |
| Building | Pipeline, query API, web page and command line |
| Checking | Tests, a second way of calculating the answer, and browser tests with screenshots |
| Writing | README, design page and this log |

## What it got wrong

| Mistake | How it was found | Fix |
|---|---|---|
| **Every drug name was lost.** A second database call threw away the list of names before it was read. An `if rows:` check then hid the problem. | The research question said "refused", but an earlier direct count of the raw data had given 66. | Names are read first. The run now stops if any prescription has no generic name. |
| **A demo check failed on good data.** It looked for results by year and forgot that date shifting moves them. | The demo printed "MISSED". | The check now looks at the value and unit. The data was right all along. |
| **The web page printed "null"** above the total. | The automated browser checks passed. A screenshot showed it. | Fixed, and screenshots were checked after each later change to the page. |
| **It called the work finished with no web page.** The brief only asks for an API. | I asked where the UI was. | Built one. |
| **It left a known privacy gap.** Two allowed counts could be compared to reveal a few people. It explained this in writing, which is all the brief asks. | It listed the gap under limits. | The API now compares each new group with earlier ones. |
| **A crafted cookie could crash the live demo.** | A test that feeds it rubbish failed before launch. | Unreadable cookies now count as no history. |
| **The "one-page" design was over 650 words.** | Checked before submission. | Cut, then printed to confirm that it fits on one page. |

## What I changed or rejected

| First version | Decision | Reason |
|---|---|---|
| Put the project in a new subfolder | Changed by me | I wanted it in the main project folder |
| API only | Changed by me | I wanted people to be able to use it without code |
| Page in plain JavaScript | Changed by me | I asked for the approach I already work with: React, TypeScript, Vite and Tailwind |
| Move the server to Node and Postgres to match | Rejected | Python and DuckDB already gave a checked answer, and judges would have a database to set up |

## Assumptions the data proved wrong

| Tempting shortcut | What the data showed |
|---|---|
| Trust the unit written in the file | 12,773 protein results say g/dL but are g/L. 12,773 globulin results have the opposite fault. |
| Treat a shared SSN as one person | Seven SSNs are each shared by two people with different names and birth dates. |
| Remove records dated after death | Most are death certificates, and the answer is 66 either way. |
| Work out age from the shifted dates | A shift across a leap day can move a birthday, so age is calculated from the true dates first. |

## Why the answer can be trusted
- `python -m clinical verify` recounts it from the raw files and shares no code with the pipeline. Both give 66.
- Four sets of 150 random made-up patients also match that recount, with and without date shifting.
- Tests cover each edge of the question: exactly 5.7%, a test on the same day, and turning 18 the day after starting.
