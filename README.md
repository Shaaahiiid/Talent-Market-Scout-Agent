# Talent Market Scout

A small local web app for recruiters. Enter a hiring request, answer any clarification questions, and download an evidence-backed market brief as JSON or Markdown.

## Run locally

Tested with Python 3.12. From this folder:

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp -n .env.example .env
python app.py
```

Open http://localhost:8000. If the port is busy, run `python app.py --port 8001` and open that port. Use **Offline practice** to exercise either fixed scenario without credentials. The Engineer scenario pauses; answer “Software engineering” and “Austin”. All example employers, skills and salaries in practice mode are fictional.

## Live mode

Register for [Adzuna developer credentials](https://developer.adzuna.com/) and a [Groq API key](https://console.groq.com/keys). Set `ADZUNA_APP_ID`, `ADZUNA_APP_KEY`, and `GROQ_API_KEY` in the local .env file. Restart the app after edits. The default Groq model is openai/gpt-oss-20b; override GROQ_MODEL with a tool-capable model available to your account. Your provider's quota and pricing apply. Choose **Live job search** and enter a request such as “Data Analyst, Bangalore” or “Engineer, Texas”.

The app searches Adzuna markets in India, US, UK, Canada, Australia, Germany and France. Location, remote status and seniority can be included in the request. Results cover the queried API sample. A count of matching ads is not a census of open roles.

## How to inspect a run

- `scout/agent.py` defines typed LangGraph state transitions, clarification and bounded search.
- `scout/jobs.py` exposes one Adzuna search page as a model-bound LangChain tool.
- `scout/models.py` defines the intake, search, extraction, and output schemas.
- `scout/report.py` computes counts, pay and confidence from matched ads and renders Markdown.
- `app.py` and `index.html` provide the local single-user interface. Paused state is kept in memory for up to one hour; restarting the server clears it.

## Verification and samples

```sh
python -m unittest discover -s tests -v
python sample_runs.py --mode practice
python sample_runs.py --mode live
```

The live command runs both requests and waits for clarification answers. The submitted UI exports are in `samples/live/clear/` (Data Analyst, Bangalore) and `samples/live/ambiguous/` (Engineer, Texas, clarified to Software Engineer in Austin). Each contains the JSON and Markdown brief, including run notes. The CLI also writes run.json with the search history and extracted evidence. The earlier Texas run is retained separately for comparison. The practice examples use fictional data.

## Search timing

Open **Run notes and posting sources** to compare intake, planning, query selection, jobs API and classification times across markets. Times accumulate across search rounds and exclude the wait for clarification answers. Classification processes up to two batches concurrently. Provider quotas, retries and the number of search rounds can affect live timings.

## Limitations

Adzuna can truncate descriptions, and duplicates with substantially changed descriptions can survive. Skill extraction and relevance are model judgments. Disclosed salary uses the source's annual figures and local market currency. Estimates, explicitly nonannual descriptions, missing bounds and reversed ranges are excluded from the salary band. There is no currency conversion. Employer concentration and posting volume are indirect signals of competition; the app has no applicant counts. In sparse cases the required outlook label is explicitly provisional.

For the submission, share a public repo, WRITEUP.md and your 2–3 minute walkthrough. Do not publish .env, credentials or the assessment PDF.
