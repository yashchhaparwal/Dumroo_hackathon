# Mini Clinical Data Platform

Turns four raw patient CSVs into one clean, private DuckDB dataset that can only be asked for counts.

**Research question:** how many patients aged 18 or over when they started metformin, with type 2 diabetes, had an HbA1c above 5.7% after their first metformin date? **Answer: 66.**

**Live demo:** https://mini-clinical-data-platform.vercel.app. It holds 600 made-up patients, because the hackathon data must not be uploaded, so its counts differ from the 66 above.

Design, limits and a short AI log are on one page in [DESIGN.md](DESIGN.md) (also `DESIGN.pdf`). The full log is in [AI_LOG.md](AI_LOG.md).

## Setup

Needs Python 3.13. Download the data from the link in the problem PDF and unzip it.

```
python -m venv .venv
.venv\Scripts\activate            (Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt
```

## Run

```
python -m clinical run --data path/to/coherent-clinical-data-csv
```

This one command works on any folder with the same layout. It cleans the data, removes identities, checks for leaks, prints what it changed and answers the question. It takes about 25 seconds. The dataset is written to `build/clinical.duckdb`, with a summary in `build/report.json`.

| Command | What it does |
|---|---|
| `python -m clinical demo` | Feeds in 13 bad inputs and one query aimed at a single patient, using made-up data |
| `python -m clinical verify --data <folder>` | Recounts the answer from the raw files with separate code |
| `python -m clinical query queries/research_question.json` | Answers any question written as JSON |
| `python -m clinical serve` | Starts the web page at http://127.0.0.1:8000 (API docs at `/docs`) |
| `python -m clinical sample --out <folder>` | Writes made-up patients to try the pipeline on |
| `python -m pytest` | Runs the tests |

## Asking a new question

The easiest way is the web page: run `serve`, open http://127.0.0.1:8000 and edit the sentence.

From the command line, copy `queries/research_question.json` and edit it. `index` is the first time a patient had a drug or diagnosis. Each of the `criteria` must be true, and `when` can be `any`, `before_index`, `on_or_after_index` or `after_index`. `GET /api/concepts?kind=lab&search=glucose` finds codes.

## Changing the web page

You need Node 24 for this only; running the project does not need it. With `python -m clinical serve` running:

```
cd web
npm install
npm run dev        (live preview at http://localhost:3000)
npm test
npm run build      (type checks, then updates clinical/web)
```

## Keys

No API keys are needed. The project calls no outside service.

## Why was my question refused?

The API refuses groups under 10. It also refuses a group that differs from an earlier answer by 1 to 9 patients, because comparing the two would describe those few people. To see it, open the page and click "Comparing two counts". Restarting `serve` clears the history. The `query` command judges each question alone, as it is for whoever holds the dataset file.

## Where things are

| File | Job |
|---|---|
| `clinical/rules.py` | Units, conversions, limits and rejection reasons |
| `clinical/drugs.py` | Generic drug names |
| `clinical/ingest.py`, `normalize.py`, `privacy.py` | The three stages, in order |
| `clinical/pipeline.py` | Runs the stages and writes the report |
| `clinical/query.py`, `history.py`, `api.py` | Counting, comparing with earlier answers, and the API |
| `web/` | Source of the web page: React, TypeScript, Vite and Tailwind |
| `clinical/web/` | The built page, served by Python. Do not edit it by hand |
| `clinical/verify.py` | The independent recount |
| `clinical/sample.py` | Made-up patients and bad inputs |
| `app.py`, `clinical/visitor.py` | The public demo site, and how it remembers a visitor's earlier answers |

Each rejected row is in the dataset's `audit_log` table with its file, row number and reason. `counted_as` says whether that number counts data rows, or lines of the file for lines that could not be read.

The key behind the made-up IDs is created in `.secrets/` on first run. Keep it to get the same IDs next time, and never share it. Git ignores it, along with the data and the output.

Data: [Coherent Data Set](https://registry.opendata.aws/synthea-coherent-data/), MITRE, CC BY 4.0. All patients are synthetic.
