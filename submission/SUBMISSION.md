# Text for the submission form

## Title
Mini Clinical Data Platform

## One line
Turns raw patient records into one clean, private dataset that researchers can ask for counts, and shows how it reached every answer.

## Description
My platform loads four patient files (1.9 million rows), cleans them, replaces every identity with a made-up one, and saves a single private dataset. Researchers ask questions through a web page or API and get counts only.

**Answer to the research question: 66 patients.** A second program that shares no code with the pipeline gives the same number.

- **Every row is accounted for.** Removed rows are logged with a reason, and the run stops if the totals do not add up.
- **Hidden unit errors were fixed.** For example, 12,773 protein results were labelled g/dL but were really g/L.
- **Privacy is checked, not assumed.** The finished dataset is searched for real identifiers, and is not saved if one is found.
- **Bad inputs were tested.** Of 13, 12 are rejected with a reason and one is safely converted.

## Links
- Code: https://github.com/yashchhaparwal/Dumroo_hackathon
- Live demo: https://mini-clinical-data-platform.vercel.app (600 made-up patients, because the hackathon data must not be uploaded, so its counts differ from 66)

## My own feature
The answer receipt. Each count shows how many patients every filter left and which cleaning rules touched those records. The idea came from a shop receipt: a total is easier to trust when you can see the lines.

I also built something the brief only asked me to explain: the API refuses a count that would reveal a few people when compared with an earlier answer.

## How I used AI
Claude Code wrote nearly all the code, tests and documents. I chose the direction and asked for changes, including the web page and its rebuild in React and TypeScript.

Its biggest mistake was losing every drug name, which made the research question come back as "refused". An earlier direct count had given 66, which exposed the bug. The run now stops if any drug name is missing. The full list is in AI_LOG.md.

## Known limits
Combining three or more counts can still reveal a small group, and there are no logins, so the real dataset stays on one computer.

## How to run it
Follow README.md. After setup, one command does everything:
`python -m clinical run --data <folder>`
