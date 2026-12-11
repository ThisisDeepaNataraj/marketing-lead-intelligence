# LeadGraph IQ: Marketing Lead Intelligence

A full-stack web app that takes messy marketing lead files, cleans them, finds duplicates, and turns them into charts and an entity graph.

You upload a lead file (CSV or Excel). The backend extracts people, companies, locations, industries, sources and campaigns, validates emails and phone numbers, flags duplicates, and the React dashboard shows the results.

## Screenshots

**Dashboard**
![Dashboard](docs/screenshots/dashboard.png)

**Data processing and duplicate review.** Records with the same name but different email or phone are not merged automatically. They go to a review queue for a human decision.
![Data processing](docs/screenshots/processing.png)

**Companies**
![Companies](docs/screenshots/companies.png)

**Analytics**
![Analytics](docs/screenshots/analytics.png)
![Analytics, more charts](docs/screenshots/analytics-2.png)

**Knowledge graph**
![Knowledge graph](docs/screenshots/knowledge-graph.png)

**Insights.** Rule-based observations generated from database counts.
![Insights](docs/screenshots/ai-insights.png)

**Reports**
![Reports](docs/screenshots/reports.png)

## What it does

- Upload CSV and Excel lead files
- Extract name, email, phone, company, location, industry, source, campaign, status and date
- Validate and clean emails and phone numbers
- Detect duplicates:
  - same email or phone: marked as a duplicate automatically
  - same name but different email or phone: sent to a review queue (Confirm Duplicate or Keep Separate)
- Separate data per organization
- Dashboard and analytics: leads by location, industry, source and status, monthly trends, top companies and campaign performance
- Knowledge graph of people, companies, locations, industries, campaigns and sources
- Rule-based insights (top channel, top location, top industry) built from the stored data
- Reports page for CSV, Excel and PDF exports

## Tech stack

| Part | Technology | Used for |
|---|---|---|
| Backend | Django, Django REST Framework | API and business logic |
| Backend | JWT (simplejwt) | Login tokens |
| Backend | pandas, openpyxl | Reading CSV and Excel files |
| Backend | Pydantic | Checking the shape of extracted data |
| Backend | rapidfuzz | Finding similar names for duplicate review |
| Backend | email-validator, phonenumbers | Cleaning contact details |
| Backend | reportlab | PDF reports |
| Frontend | React, TypeScript, Vite | The user interface |
| Frontend | Tailwind CSS | Styling |
| Frontend | Recharts | Charts |
| Frontend | Cytoscape | Knowledge graph view |
| Frontend | Axios | API calls |
| Database | SQLite | Storage |

## About the demo setup

- Extraction and insights are rule-based. No external AI model is called.
- The knowledge graph is built from the saved data in the database. A separate graph database is not connected, so the Companies page shows "GRAPH SYNC OFF" and processing jobs finish as PARTIAL. The leads themselves are saved correctly.

## Run it locally (Windows)

You need Python 3 and Node.js.

**1. Backend**
```
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
set DJANGO_ENV=test
set CELERY_TASK_ALWAYS_EAGER=True
.venv\Scripts\python.exe manage.py migrate
.venv\Scripts\python.exe manage.py runserver
```
The API runs at `http://127.0.0.1:8000`.

**2. Frontend** (in a second terminal)
```
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`, register an account and organization, then go to **Upload Data**.

**3. Try it with sample data**

Upload `test-data/demo_leads.csv`. It has 12 rows with one exact duplicate, one same-name case for the review queue, and one row with a missing email and location. Upload it once. You should see 11 leads, 9 companies, 1 duplicate, 2 campaigns and 5 sources.

Copy `.env.example` to `.env` if you want to change settings. Never commit `.env`.

## Project structure

```
backend/     Django project (accounts, ingestion, extraction, leads, analytics, graph, reports)
frontend/    React + TypeScript app
docs/        Architecture, API and deployment notes, and screenshots
sample_data/ Sample data generator
test-data/   Small test files
```

## Known limitations

- Extraction is rule-based, so it works best on structured files with clear column names. A campaign needs a column named `campaign` or `campaign_name`.
- Text, PDF and Word parsers are included in the code. I have tested the app mainly with CSV and Excel files.
- In the Marketing Source chart, some axis labels can be skipped when space is tight.

## Author

Deepa Nataraj: [GitHub](https://github.com/ThisisDeepaNataraj)
