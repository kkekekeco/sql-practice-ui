# SQL Practice UI

A small FastAPI + static web UI to practice SQL queries against curated questions. It shows a sample answer on demand, leaving correctness judgment to the user.

## Features
- Two-column UI: question details on the left, your SQL on the right
- "Show the Right Answer" displays a formatted sample SQL solution
- Local persistence of your draft SQL per question
- Simple JSON format for authoring new questions in folders
- Lightweight backend APIs with FastAPI

## Prerequisites
- Python 3.11+ recommended
- Windows, macOS, or Linux

## Quickstart (Windows PowerShell)
```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m uvicorn main:app --reload
```
Open http://127.0.0.1:8000/

## Quickstart (macOS/Linux)
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```
Open http://127.0.0.1:8000/

## Usage
- Select a question from the dropdown
- Write your SQL in the editor
- Click "Show the Right Answer" to see a sample solution (formatted)
- Compare and decide if your attempt matches
- Your draft SQL is stored per question in localStorage

## Folder Structure
```
sql-practice-ui/
  main.py
  requirements.txt
  static/
    index.html
    style.css
    app.js
  questions/
    easy/
      q1_customers_with_no_orders.json
      ...
    medium/
      ...
    hard/
      ...
  questions.json   # legacy fallback if the folders are missing
```

## Authoring Questions
Each question is a JSON file under `questions/<difficulty>/`. The fields:
- `id`: unique string ID used in URLs (e.g., "q1")
- `order`: numeric sort order (easy → hard)
- `difficulty`: one of `easy`, `medium`, `hard`
- `title`: short name shown in the UI
- `prompt`: task description
- `schema`: helpful schema text; use `\n` for line breaks
- `hints`: optional tips as an array of strings
- `accepted_sql`: one or more accepted solution strings; the first is shown by the answer endpoint

Example:
```json
{
  "id": "q1",
  "order": 1,
  "difficulty": "easy",
  "title": "Customers With No Orders",
  "prompt": "Return all customers who have never placed an order.",
  "schema": "Tables:\\ncustomers(customer_id, name)\\norders(order_id, customer_id, order_date)",
  "hints": ["Try a LEFT JOIN with a NULL filter, or a NOT EXISTS."],
  "accepted_sql": [
    "SELECT c.customer_id, c.name FROM customers c LEFT JOIN orders o ON o.customer_id = c.customer_id WHERE o.order_id IS NULL",
    "SELECT c.customer_id, c.name FROM customers c WHERE NOT EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.customer_id)"
  ]
}
```

## API Endpoints
- `GET /` → serves the UI
- `GET /api/questions` → list of questions (sorted by `order`)
- `GET /api/questions/{id}` → question details (prompt, schema, hints)
- `GET /api/questions/{id}/answer` → sample SQL (formatted for readability)
- `POST /api/verify` → compares normalized SQL to accepted answers

### Verify Endpoint Example (Windows PowerShell)
```powershell
$body = @{ question_id = 'q1'; sql = 'SELECT c.customer_id, c.name FROM customers c LEFT JOIN orders o ON o.customer_id = c.customer_id WHERE o.order_id IS NULL;' } | ConvertTo-Json
Invoke-RestMethod http://127.0.0.1:8000/api/verify -Method Post -ContentType 'application/json' -Body $body
```

### Verify Endpoint Example (curl)
```bash
curl -s -X POST http://127.0.0.1:8000/api/verify \
  -H 'Content-Type: application/json' \
  -d '{"question_id":"q1","sql":"SELECT c.customer_id, c.name FROM customers c LEFT JOIN orders o ON o.customer_id = c.customer_id WHERE o.order_id IS NULL;"}'
```

## Formatting of Sample Answers
The sample answer is rendered with a simple pretty-printer:
- Columns under `SELECT` appear on separate lines
- `FROM`, `JOIN`, `WHERE`, `GROUP BY`, `ORDER BY`, `LIMIT` start on new lines
- `ON`, `AND`, `OR` are placed on indented lines

This helps readability; it does not change query semantics.

## Development Notes
- The UI result panel uses `<pre>` and `white-space: pre-wrap` to preserve formatting
- Draft SQL is saved per-question in localStorage
- You can add more questions by dropping JSON files under the appropriate difficulty folder
- The backend loads from `questions/` folder; if missing, it falls back to `questions.json`

## Troubleshooting
- If `uvicorn` is not found, ensure the virtual environment is activated
- If the UI shows a 404 for `/@vite/client`, ignore it (the app does not use Vite; it’s a static page)
- Use `--reload` for development; for production, run uvicorn without `--reload`

## Optional: Run on a Different Host/Port
```powershell
.venv\Scripts\python -m uvicorn main:app --host 0.0.0.0 --port 9000
```
```bash
uvicorn main:app --host 0.0.0.0 --port 9000
```

## Notes
- Questions are inspired by common SQL challenges (e.g., LeetCode), but prompts are reworded
- No external database is required; this tool focuses on query writing and answer comparison

