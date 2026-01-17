import json
import re
from pathlib import Path
from typing import Any, Dict, List

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel


BASE_DIR = Path(__file__).parent
STATIC_DIR = BASE_DIR / "static"
QUESTIONS_DIR = BASE_DIR / "questions"
QUESTIONS_FILE = BASE_DIR / "questions.json"


class VerifyRequest(BaseModel):
    question_id: str
    sql: str


def split_top_level_commas(text: str) -> List[str]:
    parts: List[str] = []
    buf: List[str] = []
    depth = 0

    for ch in text:
        if ch == "(":
            depth += 1
            buf.append(ch)
            continue
        if ch == ")":
            depth = max(0, depth - 1)
            buf.append(ch)
            continue
        if ch == "," and depth == 0:
            part = "".join(buf).strip()
            if part:
                parts.append(part)
            buf = []
            continue
        buf.append(ch)

    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)

    return parts


def pretty_sql(sql: str) -> str:
    s = sql.strip()
    s = re.sub(r"\s*;\s*$", "", s)
    s = " ".join(s.split())

    m = re.match(r"(?is)^\s*select\s+", s)
    from_match = re.search(r"(?i)\bfrom\b", s)
    if m and from_match:
        select_head_end = m.end()
        select_body = s[select_head_end:from_match.start()].strip()
        select_cols = split_top_level_commas(select_body)
        if select_cols:
            s = "SELECT\n  " + ",\n  ".join(select_cols) + "\n" + s[from_match.start():].strip()

    replacements = [
        (r"(?i)\bfrom\b", "\nFROM"),
        (r"(?i)\b(left|right|inner|full|cross)\s+join\b", lambda m: f"\n{m.group(1).upper()} JOIN"),
        (r"(?i)\bjoin\b", "\nJOIN"),
        (r"(?i)\bwhere\b", "\nWHERE"),
        (r"(?i)\bgroup\s+by\b", "\nGROUP BY"),
        (r"(?i)\bhaving\b", "\nHAVING"),
        (r"(?i)\border\s+by\b", "\nORDER BY"),
        (r"(?i)\blimit\b", "\nLIMIT"),
    ]

    for pattern, repl in replacements:
        s = re.sub(pattern, repl, s)

    s = re.sub(r"(?i)\s+on\s+", "\n  ON ", s)
    s = re.sub(r"(?i)\s+and\s+", "\n  AND ", s)
    s = re.sub(r"(?i)\s+or\s+", "\n  OR ", s)
    s = re.sub(r"\n{3,}", "\n\n", s).strip()
    return s


def normalize_sql(sql: str) -> str:
    without_block_comments = re.sub(r"/\\*[\\s\\S]*?\\*/", " ", sql)
    without_line_comments = re.sub(r"--.*?$", " ", without_block_comments, flags=re.MULTILINE)
    stripped = without_line_comments.strip()
    if stripped.endswith(";"):
        stripped = stripped[:-1].strip()
    collapsed = " ".join(stripped.split())
    return collapsed.lower()


def load_questions() -> Dict[str, Dict[str, Any]]:
    indexed: Dict[str, Dict[str, Any]] = {}

    if QUESTIONS_DIR.exists() and QUESTIONS_DIR.is_dir():
        for file_path in sorted(QUESTIONS_DIR.rglob("*.json")):
            try:
                raw = file_path.read_text(encoding="utf-8")
                q = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise RuntimeError(f"Invalid JSON in questions file: {file_path}") from exc

            if not isinstance(q, dict):
                continue

            qid = str(q.get("id") or "").strip()
            if not qid:
                continue

            if qid in indexed:
                raise RuntimeError(f"Duplicate question id '{qid}' in {file_path}")

            relative = file_path.relative_to(QUESTIONS_DIR)
            q["source_path"] = str(relative).replace("\\", "/")
            indexed[qid] = q

        if indexed:
            return indexed

    try:
        raw = QUESTIONS_FILE.read_text(encoding="utf-8")
        data = json.loads(raw)
    except FileNotFoundError as exc:
        raise RuntimeError(f"Missing questions folder or file: {QUESTIONS_DIR} / {QUESTIONS_FILE}") from exc
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Invalid JSON in questions file: {QUESTIONS_FILE}") from exc

    items = data.get("questions")
    if not isinstance(items, list):
        raise RuntimeError("questions.json must contain a top-level 'questions' list")

    for q in items:
        if not isinstance(q, dict):
            continue
        qid = str(q.get("id") or "").strip()
        if not qid:
            continue
        indexed[qid] = q

    if not indexed:
        raise RuntimeError("No questions found in questions.json")

    return indexed


QUESTIONS_BY_ID = load_questions()

app = FastAPI(title="SQL Practice UI", version="0.1.0")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
async def root() -> FileResponse:
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/api/questions")
async def list_questions() -> List[Dict[str, str]]:
    questions = []
    for qid, q in QUESTIONS_BY_ID.items():
        questions.append(
            {
                "id": qid,
                "title": str(q.get("title") or qid),
                "order": int(q.get("order") or 9999),
            }
        )
    questions.sort(key=lambda x: (x["order"], x["id"]))
    return [{"id": q["id"], "title": q["title"]} for q in questions]


@app.get("/api/questions/{question_id}")
async def get_question(question_id: str) -> Dict[str, Any]:
    q = QUESTIONS_BY_ID.get(question_id)
    if not q:
        raise HTTPException(status_code=404, detail="Question not found")
    return {
        "id": question_id,
        "title": q.get("title") or question_id,
        "prompt": q.get("prompt") or "",
        "schema": q.get("schema") or "",
        "hints": q.get("hints") or [],
    }


@app.get("/api/questions/{question_id}/answer")
async def get_answer(question_id: str) -> Dict[str, Any]:
    q = QUESTIONS_BY_ID.get(question_id)
    if not q:
        raise HTTPException(status_code=404, detail="Question not found")

    accepted_sql: List[str] = q.get("accepted_sql") or []
    if not accepted_sql:
        raise HTTPException(status_code=500, detail="Question has no accepted answers configured")

    return {"question_id": question_id, "sample_sql": pretty_sql(accepted_sql[0])}


@app.post("/api/verify")
async def verify(request: VerifyRequest) -> Dict[str, Any]:
    q = QUESTIONS_BY_ID.get(request.question_id)
    if not q:
        raise HTTPException(status_code=404, detail="Question not found")

    accepted_sql: List[str] = q.get("accepted_sql") or []
    if not accepted_sql:
        raise HTTPException(status_code=500, detail="Question has no accepted answers configured")

    submitted_norm = normalize_sql(request.sql)
    if not submitted_norm:
        return {"passed": False, "message": "Empty submission"}

    accepted_norms = [normalize_sql(s) for s in accepted_sql]
    passed = submitted_norm in accepted_norms

    if passed:
        return {"passed": True, "message": "Accepted"}

    preview = submitted_norm[:160] + ("..." if len(submitted_norm) > 160 else "")
    return {"passed": False, "message": f"Not matched. Normalized submission: {preview}"}
