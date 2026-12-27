# Mini Clinical Data Platform: design, limits and AI log

**Answer: 66 patients.** A separate plain-Python recount agrees, with and without date shifting. Counting same-day tests would give 70; counting exactly 5.7% would give 68.

## Design
Four CSVs → clean → make private → leak check → one DuckDB file → count-only API → web page. Raw records stay in memory. The dataset is saved only if every row is accounted for and the leak check passes.

| Cleaning rule | Rows | Why |
|---|---|---|
| Exact repeats removed | 1,249 | Every field matches, including the time |
| Protein "g/dL" divided by 10 | 12,773 | Values are 6–10 or 50–80, never between: the high group is g/L |
| Globulin "g/L" relabelled g/dL | 12,773 | 2–4 is normal in g/dL, impossible in g/L |
| eGFR label completed | 14,640 | The test's name already says "per 1.73 sq M" |
| Stop date before start blanked | 70 | The start is still useful |
| Rare text results withheld | 2,233 | Text shared by under 10 patients could identify someone |
| Records after death kept | 2,222 | Mostly death certificates; the answer is the same without them |
| Text results with no unit kept | 51,831 | Text needs no unit |

All drug names became generic. Every record had a known patient. Seven SSNs are each shared by two different people, so SSN never links records.

**Privacy.** Names, addresses and ID numbers become keyed hashes; unneeded columns are dropped. Each patient's dates move together by 1–365 days. Age is worked out first, as a shift across a leap day could move someone over the age-18 line.

**Several queries that together reveal one person.** "215 take metformin" and "214 take it and have X" expose one patient. The API remembers each group it has released and refuses a new one that differs from any of them by 1–9 people. Next I would add logins, a query budget and small consistent noise.

**Live demo:** https://mini-clinical-data-platform.vercel.app uses 600 made-up patients, so no hackathon data is online and its counts differ.

**Our own feature: the answer receipt.** Each count shows the patients left after every filter and the cleaning that touched them. The idea is a shop receipt: a total is easier to trust when you can see the lines.

## Limits
- Three or more counts can still be combined, for example a total minus two age bands: this singled out 5 patients in my own test. The history also clears on restart, or with the cookie on the demo site.
- Anyone holding the dataset file can read its rows, so researchers should get only the API.
- Impossible-value limits cover HbA1c and glucose only. 83 creatinine results above 30 mg/dL look wrong but are kept.
- The leak check finds IDs, addresses and full names, not a first name alone.

## Left out, and why
Logins (the real dataset stays on one computer), "does not have" filters (they make singling people out easier), costs and prescription reasons (not needed, and costs can identify people).

## AI log (full version in AI_LOG.md)
**Used for:** Claude Code profiled the data and wrote the code, tests and documents. I chose the direction and asked for changes.

**What it got wrong**

- It lost every drug name, so the answer came back "refused". Caught because a direct count had already given 66.
- It wrote a demo check that ignored date shifting, so good data was reported as a failure.
- It printed "null" on the web page. Automated checks passed; a screenshot showed it.
- It called the work finished with no web page.

**What was changed or rejected**

- I had the project moved to the main folder, asked for a web page, then had it rebuilt in React and TypeScript.
- Trusting unit labels, and matching people by SSN, were rejected after checking the data.
