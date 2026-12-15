# BUGWISE – AI Bug Report Deduplicator & Prioritizer

**Tagline:** Smarter Bug Detection. Faster Development. Better Software.

**App Link :** https://my-ai-portfolio-template-cyci97iayowzdgvataknkj.streamlit.app/

BUGWISE is a Streamlit mini-project for QA teams. It validates bug-report CSV files, generates same-module duplicate candidates with `difflib`, asks Groq to verify likely duplicates, classifies unique bugs by AI severity, and creates developer-ready handoff summaries.

## Assignment alignment
This project is based on the T.I.M.E. Generative AI Mini-Project 42 (AI-42). The assignment specifies a minimum 100-row `bug_reports.csv`, the columns `bug_id`, `module`, `reported_on`, `title`, `steps`, and `reporter_severity`, Groq-based duplicate verification/severity/summary generation, and the critical rule that reports from different modules can never be duplicates. The supplied assignment also requires 10 tests, manual verification of 10 duplicate decisions, one prompt improvement/retest, responsible data handling, GitHub submission and Streamlit Community Cloud deployment.

## Features
- CSV upload, validation, preview and synthetic sample download.
- Module-restricted title-similarity candidate generation.
- Groq JSON verification of candidate pairs.
- Conservative complete-link grouping to reduce transitive group conflicts.
- Separate reporter and AI severity fields.
- AI developer summaries with explicit missing-information handling.
- Pandas metrics/filters and Plotly charts.
- CSV exports for original, unique, duplicate-group, processed and prioritization data.
- Groq key loaded from Streamlit Secrets or local `.env`.

## Technology
Python, Streamlit, Groq API, Pandas, `difflib`, Plotly, `python-dotenv`, pytest.

## Dataset
`data/bug_reports.csv` contains 120 synthetic bug reports across Login, Registration, Cart, Payments, Dashboard, Search and Profile. It includes duplicate-like reports, repeated titles across different modules, differing reproduction steps and missing steps. No real user or confidential data is included.

## Installation (Windows PowerShell)
```powershell
cd bugwise
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```
If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in that terminal and activate again.

## Configure Groq API
1. Create an API key in your Groq account.
2. Copy `.env.example` to `.env`.
3. Replace the placeholder with your key:
   ```env
   GROQ_API_KEY=your_real_key
   GROQ_MODEL=openai/gpt-oss-120b
   ```
4. Never commit `.env`. It is excluded by `.gitignore`.
5. For Streamlit Community Cloud, open **App → Settings → Secrets** and add:
   ```toml
   GROQ_API_KEY = "your_real_key"
   GROQ_MODEL = "openai/gpt-oss-120b"
   ```

The model name is configurable. The default is `openai/gpt-oss-120b`; verify model availability in your Groq account before the demo.

## Run the application
```powershell
streamlit run app.py
```
Open the local URL printed by Streamlit (normally `http://localhost:8501`). Use **Load sample dataset** on the dashboard or upload your own CSV.

## AI workflow
1. Pandas validates the schema, required values, date and severity values.
2. `utils/duplicate_detector.py` compares title similarity only inside each module using `difflib`.
3. Only candidate pairs are sent to Groq. The prompt asks the model to compare reproduction steps and failure behavior and return JSON.
4. Python enforces the cross-module restriction before the call and again during result/group processing.
5. Confirmed groups use conservative complete-link membership; a report is added only if it has a confirmed duplicate edge to every current member.
6. Duplicate reports are excluded from unique-bug severity processing. Groq classifies severity and produces a short evidence-based justification.
7. Groq generates developer-summary fields. Missing information must be labeled as not provided.
8. Pandas computes all counts, filters and chart data; the LLM is not asked to calculate statistics.

Prompt files are in `prompts/` and can be edited independently.

## Testing
Install dependencies, then run:
```powershell
pytest -q
```
See `test-log.md` for the 10+ automated cases, honest live-API limitations, manual review checklist and prompt-improvement retest notes. A real Groq API run and manual verification of 10 decisions must be completed by the project team before claiming those requirements are fulfilled.

## Responsible AI and privacy
- Use only synthetic, public, or approved non-confidential data.
- Do not upload personal, confidential, proprietary or production-sensitive bug reports.
- Reporter severity is never overwritten.
- Model outputs are schema-validated; malformed responses raise visible errors.
- API failures are not treated as negative duplicate decisions.
- Cross-module duplicate groups are prohibited by Python safeguards.
- Summaries must not invent technical details.

## GitHub publishing
```powershell
git init
git add .
git commit -m "Build BUGWISE AI bug triage application"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/bugwise.git
git push -u origin main
```
Create an empty GitHub repository first and replace the URL with your repository URL. Confirm `.env` and `.streamlit/secrets.toml` are not staged.

## Streamlit Community Cloud deployment
1. Push the project to GitHub.
2. Visit https://share.streamlit.io/ and sign in.
3. Select **Create app**, choose your repository, branch `main`, and `app.py`.
4. In app settings, add `GROQ_API_KEY` and `GROQ_MODEL` under Secrets.
5. Deploy and test the app using the included sample dataset.
6. Add the resulting live URL here: **Live app:** `https://YOUR-APP-NAME.streamlit.app`

## Project structure
```text
bugwise/
├── app.py
├── requirements.txt
├── README.md
├── .env.example
├── .gitignore
├── test-log.md
├── data/
│   └── bug_reports.csv
├── prompts/
│   ├── duplicate_detection.txt
│   ├── severity_classification.txt
│   └── developer_summary.txt
├── tests/
│   └── test_core.py
├── utils/
│   ├── __init__.py
│   ├── data_handler.py
│   ├── duplicate_detector.py
│   ├── groq_client.py
│   ├── severity_analyzer.py
│   ├── summary_generator.py
│   └── report_generator.py
└── .streamlit/
    └── secrets.toml.example
```
