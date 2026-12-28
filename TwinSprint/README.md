# StudentTwin360 | Two-day local prototype

## Day 1 — Run and demonstrate

Copy the TwinSprint folder into your existing StudentTwin360 project, beside data and data_pipeline. Open TwinSprint and double-click Start.bat. Python 3.10+, pip and internet for the first install are needed. This creates its own .venv. Wait for the terminal to show http://127.0.0.1:8765 and open it. Keep this terminal open. A restart generates new passwords and ends old sessions. Ctrl+C stops the server.

1. Sign in as admin using the password in the terminal. Select DBMS, enter "KT exam Friday at 10 am, room 12", tick Active KT only and publish.
2. Sign out and log in as faculty. Publish "What is a primary key?" with keywords "unique,identifier". 
3. As 1002, check the circular and submit "A unique identifier for a row". A plain text file also works. As 1001 verify the restricted notice is absent. Search uses word overlap on all visible notices and tasks.
4. As faculty, read the answer, change the keyword estimate to your own grade and approve once. As 1002 check the approved result. Refresh to see updates. The sample submission counters are historical and separate from new tasks.

## Day 2 — Run your data and evaluate

In a second CMD terminal from the StudentTwin360 root run one line at a time.

    cd TwinSprint
    .venv\Scripts\python.exe test_demo.py
    .venv\Scripts\python.exe build.py

The build reads five of the seven cleaned CSVs in ../data/processed. Courses and resource descriptions aren't needed for these features. Raw and cleaned files stay unchanged. Inspect features.csv and metrics.json, then refresh the staff dashboard. Output files are replaced each build. Keep them private. Optional PostgreSQL export uses ../.env and a dedicated table twin28 in the configured database. Run only if you want to insert or update snapshots. Older unmatched rows remain.

    .venv\Scripts\python.exe build.py ../data/processed --postgres

One row represents one student, module and session registered by day 27 and still enrolled at the end of that day. Missing registration dates are excluded. Days 0–27 form four weeks. Weekly and total clicks, distinct activity days and prior attempts feed a balanced logistic regression. Group splitting keeps each student in one partition. Fail or Withdrawn is the positive label. Use only test rows for evaluation. Matrix rows are actual and columns predicted, in negative then positive order. Scores are uncalibrated and unsuitable for automatic decisions. Validate on later cohorts before using for advising.

Assignment summaries cover non-banked submissions by day 27 for TMA/CMA items due during days 0–27. Weighted marks divide the sum of score times weight by the known score weights. Missing grade release dates prevent using marks as early predictors. Final outcomes and withdrawal dates are excluded from model inputs. No assignments due means a blank submission percentage.

## Boundaries

FastAPI, signed one-hour tokens, local SQLite portal.db, plain HTML and JavaScript. Fictional sample ERP and Teams CSVs are independent of historical OULAD. No real college integration, student identity matching, email delivery, scheduled jobs, Gemini, OCR or generative answers. TF-IDF search returns a matching source. Keyword overlap can reward wrong answers. Faculty must assess correctness. Use fictional content only on localhost. No deployment security or permanent user administration. Keep the terminal passwords out of screenshots.
