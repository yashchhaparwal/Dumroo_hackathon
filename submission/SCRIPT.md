# Voice-over script

Read each part when its caption appears in `demo.mp4`. Total length 2:51.

| Starts | Caption on screen | Say |
|---|---|---|
| 0:00 | Problem 3: Mini Clinical Data Platform | Hi, this is my Mini Clinical Data Platform. It turns raw patient records into one clean, private dataset that can only be asked for counts. |
| 0:12 | One command loads all four files. Every removed row is logged with a reason. | One command runs everything. It reads 1.9 million rows from four files. It removed 1,249 exact repeats, and each one is logged with a reason. |
| 0:23 | Cleaning found units that were labelled wrongly, and the privacy check found no identifiers | The data had hidden problems. Over twelve thousand protein results said grams per decilitre, but the values only make sense as grams per litre, so I convert them. Then it searches the finished dataset for real identifiers, and found none. |
| 0:41 | Separate code recounts the answer from the raw files | To check myself, a second program recounts the answer from the raw files and shares no code with the pipeline. Both give 66. |
| 0:52 | The research question: 66 patients | Here is the research question on the web page: adults with type 2 diabetes who started metformin, and had an HbA1c above 5.7 percent on a later day. The answer is 66. |
| 1:06 | Our own feature: a receipt for every answer | This is my own feature, the answer receipt. Like a shop receipt, it shows how many patients each filter left, and which cleaning rules touched those records. |
| 1:18 | A query aimed at one patient is refused | If I try to single someone out, with an HbA1c above 9.5, the count is refused. The system never releases a group under ten. |
| 1:29 | Comparing two allowed counts is refused too | Two safe counts can still reveal people when you compare them. Changing above 5.7 to at or above 5.7 would add just two patients, so the second count is refused. The brief asked only for a written answer here, but I built it. |
| 1:48 | Data quality: every row is kept or accounted for | The data quality page shows rows in, kept and removed, for anyone who wants to check the cleaning. |
| 1:57 | Breaking my own pipeline: 13 bad inputs | Next, I broke my own pipeline with thirteen bad inputs, such as the 30th of February, an unknown patient, and a result in the wrong unit. Twelve are rejected with a reason, and one is safely converted. |
| 2:13 | AI log: what it got wrong, and how it was caught | I used Claude Code to write nearly all the code, and I set the direction. Its biggest mistake was losing every drug name, so the answer came back as refused. An earlier direct count had given 66, which exposed the bug. Now the run stops if a drug name is missing. |
| 2:35 | Known limits, stated openly | It has limits. Combining three or more counts can still reveal a small group, and there are no logins yet, so the real data stays on one computer. The live demo uses made-up patients. Thank you for watching. |
