"""
Brain Master AI - Competitive exam preparation platform
MCA major project  |  Backend: Python Flask + SQLite  |  100% free, no paid APIs

Run:   python app.py        ->  http://127.0.0.1:5000
"""
import ast
import json
import math
import operator
import os
import random
import re
import secrets
import sqlite3
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from functools import wraps

from flask import Flask, g, jsonify, request, send_from_directory, session
from werkzeug.security import check_password_hash, generate_password_hash

from seed_data import QUESTIONS

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.environ.get("BRAIN_DB", os.path.join(BASE_DIR, "brainmaster.db"))

app = Flask(__name__, static_folder="static", static_url_path="/static")


def _load_secret_key():
    """Use SECRET_KEY from the environment, otherwise create one once and keep it next to the DB."""
    env_key = os.environ.get("SECRET_KEY")
    if env_key:
        return env_key
    key_file = os.path.join(os.path.dirname(DB_PATH), ".brain_secret_key")
    try:
        if os.path.exists(key_file):
            with open(key_file, "r", encoding="utf-8") as fh:
                value = fh.read().strip()
                if value:
                    return value
        value = secrets.token_hex(32)
        with open(key_file, "w", encoding="utf-8") as fh:
            fh.write(value)
        return value
    except OSError:
        return secrets.token_hex(32)


app.secret_key = _load_secret_key()
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=timedelta(days=14),
)
app.json.sort_keys = False

# --------------------------------------------------------------------------- configuration
GENERAL_AWARENESS = ["General Knowledge", "History", "Geography", "Polity", "Science", "Economy"]

SUBJECT_META = {
    "General Knowledge": {"icon": "🌍", "group": "General Awareness", "blurb": "Current facts, India, world, sports and awards."},
    "History": {"icon": "🏛️", "group": "General Awareness", "blurb": "Ancient, medieval and modern India."},
    "Geography": {"icon": "🗺️", "group": "General Awareness", "blurb": "Physical, Indian and world geography."},
    "Polity": {"icon": "⚖️", "group": "General Awareness", "blurb": "Constitution, Parliament and governance."},
    "Science": {"icon": "🔬", "group": "General Awareness", "blurb": "Physics, chemistry and biology basics."},
    "Economy": {"icon": "📈", "group": "General Awareness", "blurb": "Banking, taxation and economic concepts."},
    "Computer": {"icon": "💻", "group": "Technical", "blurb": "Fundamentals, networking, databases and web."},
    "English": {"icon": "📚", "group": "Language", "blurb": "Vocabulary, grammar, idioms and spelling."},
    "Aptitude": {"icon": "🧮", "group": "Aptitude & Reasoning", "blurb": "Quantitative aptitude and number skills."},
    "Reasoning": {"icon": "🧩", "group": "Aptitude & Reasoning", "blurb": "Logical, verbal and analytical reasoning."},
}

# Scaled-down practice patterns inspired by real exams (NOT the official paper formats).
MOCK_EXAMS = {
    "ssc-cgl": {
        "name": "SSC CGL (Tier-1 pattern)", "badge": "SSC", "duration": 20 * 60, "negative": 0.5,
        "description": "Four-section staff selection practice paper with general awareness, quant, reasoning and English.",
        "sections": [("General Awareness", GENERAL_AWARENESS, 7), ("Quantitative Aptitude", ["Aptitude"], 7),
                     ("Reasoning", ["Reasoning"], 7), ("English", ["English"], 7)],
    },
    "banking": {
        "name": "Banking Prelims (IBPS / SBI style)", "badge": "BANK", "duration": 25 * 60, "negative": 0.25,
        "description": "Speed-focused prelims practice: English, quantitative aptitude and reasoning.",
        "sections": [("English Language", ["English"], 8), ("Quantitative Aptitude", ["Aptitude"], 10),
                     ("Reasoning Ability", ["Reasoning"], 10)],
    },
    "upsc": {
        "name": "UPSC Prelims GS (pattern)", "badge": "UPSC", "duration": 30 * 60, "negative": 0.33,
        "description": "General Studies practice covering polity, history, geography, economy and science.",
        "sections": [("Polity", ["Polity"], 6), ("History", ["History"], 6), ("Geography", ["Geography"], 5),
                     ("Economy", ["Economy"], 4), ("Science", ["Science"], 4)],
    },
    "railway": {
        "name": "Railway RRB NTPC (pattern)", "badge": "RRB", "duration": 25 * 60, "negative": 0.33,
        "description": "Railway recruitment practice: general awareness, mathematics and reasoning.",
        "sections": [("General Awareness", GENERAL_AWARENESS, 8), ("Mathematics", ["Aptitude"], 8),
                     ("General Intelligence & Reasoning", ["Reasoning"], 8)],
    },
    "mca": {
        "name": "MCA Entrance (NIMCET style)", "badge": "MCA", "duration": 30 * 60, "negative": 0.25,
        "description": "Computer awareness, mathematics, reasoning and English for MCA entrance practice.",
        "sections": [("Computer Awareness", ["Computer"], 10), ("Mathematics", ["Aptitude"], 8),
                     ("Logical Reasoning", ["Reasoning"], 8), ("English", ["English"], 4)],
    },
}

DAILY_PLAN = [(GENERAL_AWARENESS, 4), (["Aptitude"], 2), (["Reasoning"], 2), (["English"], 1), (["Computer"], 1)]
DAILY_DURATION = 10 * 60
SECONDS_PER_QUESTION = 60
TEST_TYPES = ("daily", "subject", "aptitude", "mock")


# --------------------------------------------------------------------------- database
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject TEXT NOT NULL,
    topic TEXT NOT NULL,
    difficulty TEXT NOT NULL,
    question TEXT NOT NULL UNIQUE,
    options TEXT NOT NULL,
    correct INTEGER NOT NULL,
    explanation TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    test_type TEXT NOT NULL,
    title TEXT NOT NULL,
    subject TEXT,
    total INTEGER NOT NULL,
    duration INTEGER NOT NULL,
    negative REAL NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'in_progress',
    correct INTEGER NOT NULL DEFAULT 0,
    wrong INTEGER NOT NULL DEFAULT 0,
    skipped INTEGER NOT NULL DEFAULT 0,
    score REAL NOT NULL DEFAULT 0,
    percentage REAL NOT NULL DEFAULT 0,
    time_taken INTEGER NOT NULL DEFAULT 0,
    started_at TEXT NOT NULL,
    submitted_at TEXT,
    test_date TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS test_answers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    test_id INTEGER NOT NULL REFERENCES tests(id) ON DELETE CASCADE,
    question_id INTEGER NOT NULL REFERENCES questions(id),
    position INTEGER NOT NULL,
    selected INTEGER,
    is_correct INTEGER,
    UNIQUE(test_id, question_id)
);
CREATE TABLE IF NOT EXISTS generated_questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject TEXT NOT NULL,
    topic TEXT NOT NULL,
    question TEXT NOT NULL,
    options TEXT NOT NULL,
    correct INTEGER NOT NULL,
    explanation TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_tests_user ON tests(user_id, status, id);
CREATE INDEX IF NOT EXISTS idx_answers_test ON test_answers(test_id, position);
CREATE INDEX IF NOT EXISTS idx_questions_subject ON questions(subject, topic);
"""


def now_utc():
    return datetime.now(timezone.utc).replace(microsecond=0)


def seed_questions(db):
    """Insert any question from seed_data.py that is not yet in the database."""
    rows = []
    for item in QUESTIONS:
        subject, topic, difficulty, text, answer, wrong, explanation = item
        options = [answer] + list(wrong)
        if len(options) != 4 or len(set(options)) != 4:
            raise ValueError("Question needs 4 distinct options: " + text)
        random.Random(text).shuffle(options)  # deterministic shuffle
        rows.append((subject, topic, difficulty, text, json.dumps(options), options.index(answer), explanation))
    db.executemany(
        "INSERT OR IGNORE INTO questions (subject, topic, difficulty, question, options, correct, explanation) "
        "VALUES (?,?,?,?,?,?,?)", rows)
    db.commit()


def init_db():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    seed_questions(db)
    db.close()


with app.app_context():
    init_db()


# --------------------------------------------------------------------------- helpers
def err(message, status=400, **extra):
    payload = {"error": message}
    payload.update(extra)
    return jsonify(payload), status


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            return err("Please log in to continue.", 401)
        user = get_db().execute("SELECT id FROM users WHERE id = ?", (session["user_id"],)).fetchone()
        if not user:
            session.clear()
            return err("Your session has expired. Please log in again.", 401)
        return fn(*args, **kwargs)
    return wrapper


def user_dict(row):
    return {"id": row["id"], "name": row["name"], "email": row["email"], "joined": row["created_at"]}


def uid():
    return session["user_id"]


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@app.after_request
def no_cache_api(resp):
    if request.path.startswith("/api/"):
        resp.headers["Cache-Control"] = "no-store"
    return resp


# --------------------------------------------------------------------------- pages
@app.route("/")
def index():
    return send_from_directory(os.path.join(BASE_DIR, "templates"), "index.html")


@app.route("/api/health")
def health():
    count = get_db().execute("SELECT COUNT(*) AS n FROM questions").fetchone()["n"]
    return jsonify({"status": "ok", "questions": count})


# --------------------------------------------------------------------------- authentication
@app.post("/api/register")
def register():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    if len(name) < 2 or len(name) > 60:
        return err("Please enter your name (2 to 60 characters).")
    if not EMAIL_RE.match(email) or len(email) > 120:
        return err("Please enter a valid email address.")
    if len(password) < 6:
        return err("Password must be at least 6 characters long.")
    db = get_db()
    if db.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
        return err("An account with this email already exists. Please log in.", 409)
    cur = db.execute("INSERT INTO users (name, email, password_hash, created_at) VALUES (?,?,?,?)",
                     (name, email, generate_password_hash(password), now_utc().isoformat()))
    db.commit()
    session.clear()
    session.permanent = True
    session["user_id"] = cur.lastrowid
    row = db.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
    return jsonify({"user": user_dict(row)}), 201


@app.post("/api/login")
def login():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    row = get_db().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    if not row or not check_password_hash(row["password_hash"], password):
        return err("Incorrect email or password.", 401)
    session.clear()
    session.permanent = True
    session["user_id"] = row["id"]
    return jsonify({"user": user_dict(row)})


@app.post("/api/logout")
def logout():
    session.clear()
    return jsonify({"ok": True})


@app.get("/api/me")
def me():
    if not session.get("user_id"):
        return jsonify({"user": None})
    row = get_db().execute("SELECT * FROM users WHERE id = ?", (session["user_id"],)).fetchone()
    if not row:
        session.clear()
        return jsonify({"user": None})
    return jsonify({"user": user_dict(row)})


# --------------------------------------------------------------------------- catalogue
@app.get("/api/meta")
def meta():
    db = get_db()
    subjects = []
    for name, info in SUBJECT_META.items():
        rows = db.execute("SELECT topic, COUNT(*) AS n FROM questions WHERE subject = ? GROUP BY topic ORDER BY topic",
                          (name,)).fetchall()
        subjects.append({
            "name": name, "icon": info["icon"], "group": info["group"], "blurb": info["blurb"],
            "count": sum(r["n"] for r in rows),
            "topics": [{"name": r["topic"], "count": r["n"]} for r in rows],
        })
    exams = []
    for key, ex in MOCK_EXAMS.items():
        total = sum(s[2] for s in ex["sections"])
        exams.append({
            "key": key, "name": ex["name"], "badge": ex["badge"], "description": ex["description"],
            "duration": ex["duration"], "negative": ex["negative"], "total": total,
            "sections": [{"name": s[0], "count": s[2]} for s in ex["sections"]],
        })
    return jsonify({"subjects": subjects, "exams": exams, "seconds_per_question": SECONDS_PER_QUESTION})


# --------------------------------------------------------------------------- test engine
def fetch_ids(db, subjects, topic=None, difficulty=None):
    sql = "SELECT id FROM questions WHERE subject IN (%s)" % ",".join("?" * len(subjects))
    params = list(subjects)
    if topic:
        sql += " AND topic = ?"
        params.append(topic)
    if difficulty:
        sql += " AND difficulty = ?"
        params.append(difficulty)
    return sorted(r["id"] for r in db.execute(sql, params).fetchall())


def create_test(db, user_id, test_type, title, subject, question_ids, duration, negative, test_date=None):
    cur = db.execute(
        "INSERT INTO tests (user_id, test_type, title, subject, total, duration, negative, status, started_at, test_date) "
        "VALUES (?,?,?,?,?,?,?, 'in_progress', ?, ?)",
        (user_id, test_type, title, subject, len(question_ids), duration, negative,
         now_utc().isoformat(), test_date or date.today().isoformat()))
    test_id = cur.lastrowid
    db.executemany("INSERT INTO test_answers (test_id, question_id, position) VALUES (?,?,?)",
                   [(test_id, qid, pos) for pos, qid in enumerate(question_ids)])
    db.commit()
    return test_id


def remaining_seconds(test_row):
    started = datetime.fromisoformat(test_row["started_at"])
    elapsed = (now_utc() - started).total_seconds()
    return int(test_row["duration"] - elapsed)


def test_payload(db, test_id):
    test = db.execute("SELECT * FROM tests WHERE id = ?", (test_id,)).fetchone()
    rows = db.execute(
        "SELECT q.id, q.subject, q.topic, q.difficulty, q.question, q.options FROM test_answers ta "
        "JOIN questions q ON q.id = ta.question_id WHERE ta.test_id = ? ORDER BY ta.position", (test_id,)).fetchall()
    questions = [{"id": r["id"], "subject": r["subject"], "topic": r["topic"], "difficulty": r["difficulty"],
                  "question": r["question"], "options": json.loads(r["options"])} for r in rows]
    return {
        "test_id": test_id, "title": test["title"], "type": test["test_type"], "total": test["total"],
        "duration": test["duration"], "remaining": max(0, min(test["duration"], remaining_seconds(test))),
        "negative": test["negative"], "questions": questions,
    }


def test_summary(row):
    attempted = row["correct"] + row["wrong"]
    return {
        "id": row["id"], "type": row["test_type"], "title": row["title"], "subject": row["subject"],
        "total": row["total"], "duration": row["duration"], "negative": row["negative"], "status": row["status"],
        "correct": row["correct"], "wrong": row["wrong"], "skipped": row["skipped"],
        "score": round(row["score"], 2), "percentage": round(row["percentage"], 1),
        "accuracy": round(row["correct"] * 100 / attempted, 1) if attempted else 0.0,
        "time_taken": row["time_taken"], "submitted_at": row["submitted_at"], "started_at": row["started_at"],
        "test_date": row["test_date"],
    }


def finalize_test(db, test, answers):
    """Grade a test on the server. Answers are never trusted: correctness is computed from the database."""
    rows = db.execute(
        "SELECT ta.id AS ta_id, ta.question_id, q.correct FROM test_answers ta "
        "JOIN questions q ON q.id = ta.question_id WHERE ta.test_id = ?", (test["id"],)).fetchall()
    correct = wrong = skipped = 0
    updates = []
    for r in rows:
        raw = answers.get(str(r["question_id"]))
        selected = None
        if raw is not None and not isinstance(raw, bool):
            try:
                selected = int(raw)
            except (TypeError, ValueError):
                selected = None
        if selected is not None and not 0 <= selected <= 3:
            selected = None
        if selected is None:
            skipped += 1
            updates.append((None, None, r["ta_id"]))
        elif selected == r["correct"]:
            correct += 1
            updates.append((selected, 1, r["ta_id"]))
        else:
            wrong += 1
            updates.append((selected, 0, r["ta_id"]))
    db.executemany("UPDATE test_answers SET selected = ?, is_correct = ? WHERE id = ?", updates)
    score = correct - wrong * test["negative"]
    percentage = max(0.0, score * 100.0 / test["total"]) if test["total"] else 0.0
    elapsed = int((now_utc() - datetime.fromisoformat(test["started_at"])).total_seconds())
    time_taken = max(0, min(elapsed, test["duration"]))
    db.execute(
        "UPDATE tests SET status = 'completed', correct = ?, wrong = ?, skipped = ?, score = ?, percentage = ?, "
        "time_taken = ?, submitted_at = ? WHERE id = ?",
        (correct, wrong, skipped, score, percentage, time_taken, now_utc().isoformat(), test["id"]))
    db.commit()


def build_result(db, test_id):
    test = db.execute("SELECT * FROM tests WHERE id = ?", (test_id,)).fetchone()
    rows = db.execute(
        "SELECT q.id, q.subject, q.topic, q.difficulty, q.question, q.options, q.correct, q.explanation, "
        "ta.selected, ta.is_correct FROM test_answers ta JOIN questions q ON q.id = ta.question_id "
        "WHERE ta.test_id = ? ORDER BY ta.position", (test_id,)).fetchall()
    review = []
    breakdown = {}
    for i, r in enumerate(rows, start=1):
        options = json.loads(r["options"])
        status = "skipped" if r["selected"] is None else ("correct" if r["is_correct"] else "wrong")
        review.append({
            "number": i, "id": r["id"], "subject": r["subject"], "topic": r["topic"], "difficulty": r["difficulty"],
            "question": r["question"], "options": options, "correct_index": r["correct"],
            "selected_index": r["selected"], "status": status, "explanation": r["explanation"],
            "correct_answer": options[r["correct"]],
            "selected_answer": options[r["selected"]] if r["selected"] is not None else None,
        })
        b = breakdown.setdefault(r["subject"], {"subject": r["subject"], "total": 0, "correct": 0, "wrong": 0, "skipped": 0})
        b["total"] += 1
        b[status] += 1
    return {"test": test_summary(test), "breakdown": list(breakdown.values()), "review": review}


def get_user_test(db, test_id):
    return db.execute("SELECT * FROM tests WHERE id = ? AND user_id = ?", (test_id, uid())).fetchone()


def pick_random(db, subjects, count, topic=None, difficulty=None, rnd=random):
    ids = fetch_ids(db, subjects, topic, difficulty)
    count = min(count, len(ids))
    return rnd.sample(ids, count) if count else []


@app.post("/api/tests/start")
@login_required
def start_test():
    """Start a subject quiz, an aptitude/reasoning drill or a mock test."""
    data = request.get_json(silent=True) or {}
    kind = data.get("type")
    db = get_db()

    if kind in ("subject", "aptitude"):
        subject = data.get("subject")
        if subject not in SUBJECT_META:
            return err("Please choose a valid subject.")
        if kind == "aptitude" and subject not in ("Aptitude", "Reasoning"):
            return err("Aptitude drills are only available for Aptitude and Reasoning.")
        try:
            count = int(data.get("count", 10))
        except (TypeError, ValueError):
            return err("Invalid number of questions.")
        count = max(3, min(count, 30))
        topic = data.get("topic") or None
        difficulty = data.get("difficulty") or None
        if difficulty not in (None, "easy", "medium", "hard"):
            return err("Invalid difficulty.")
        ids = pick_random(db, [subject], count, topic, difficulty)
        if not ids:
            return err("No questions match your selection. Try a different topic or difficulty.")
        random.shuffle(ids)
        parts = [subject] + ([topic] if topic else [])
        title = " - ".join(parts) + (" Quiz" if kind == "subject" else " Practice")
        duration = len(ids) * SECONDS_PER_QUESTION
        test_id = create_test(db, uid(), kind, title, subject, ids, duration, 0.0)
        return jsonify(test_payload(db, test_id)), 201

    if kind == "mock":
        exam = MOCK_EXAMS.get(data.get("exam"))
        if not exam:
            return err("Unknown mock test.")
        ids = []
        for _name, subjects, count in exam["sections"]:
            ids.extend(pick_random(db, subjects, count))
        if not ids:
            return err("Not enough questions available for this mock test.")
        test_id = create_test(db, uid(), "mock", exam["name"], None, ids, exam["duration"], exam["negative"])
        return jsonify(test_payload(db, test_id)), 201

    return err("Unknown test type.")


@app.post("/api/tests/<int:test_id>/submit")
@login_required
def submit_test(test_id):
    db = get_db()
    test = get_user_test(db, test_id)
    if not test:
        return err("Test not found.", 404)
    if test["status"] != "completed":
        data = request.get_json(silent=True) or {}
        answers = data.get("answers")
        if not isinstance(answers, dict):
            answers = {}
        finalize_test(db, test, answers)
    return jsonify(build_result(db, test_id))


# ---- daily quiz
def streak_info(db, user_id):
    rows = db.execute("SELECT DISTINCT test_date FROM tests WHERE user_id = ? AND test_type = 'daily' "
                      "AND status = 'completed'", (user_id,)).fetchall()
    done = {r["test_date"] for r in rows}
    today = date.today()
    cursor = today if today.isoformat() in done else today - timedelta(days=1)
    streak = 0
    while cursor.isoformat() in done:
        streak += 1
        cursor -= timedelta(days=1)
    week = [{"date": (today - timedelta(days=i)).isoformat(),
             "done": (today - timedelta(days=i)).isoformat() in done} for i in range(6, -1, -1)]
    return streak, week


@app.get("/api/tests/daily")
@login_required
def daily_status():
    db = get_db()
    today = date.today().isoformat()
    row = db.execute("SELECT * FROM tests WHERE user_id = ? AND test_type = 'daily' AND test_date = ? "
                     "ORDER BY id DESC LIMIT 1", (uid(), today)).fetchone()
    streak, week = streak_info(db, uid())
    total = sum(c for _s, c in DAILY_PLAN)
    out = {"date": today, "total": total, "duration": DAILY_DURATION, "streak": streak, "week": week,
           "completed": False, "in_progress": False, "result": None}
    if row and row["status"] == "completed":
        out["completed"] = True
        out["result"] = test_summary(row)
    elif row and row["status"] == "in_progress" and remaining_seconds(row) > 0:
        out["in_progress"] = True
    return jsonify(out)


@app.post("/api/tests/daily/start")
@login_required
def daily_start():
    db = get_db()
    today = date.today().isoformat()
    row = db.execute("SELECT * FROM tests WHERE user_id = ? AND test_type = 'daily' AND test_date = ? "
                     "ORDER BY id DESC LIMIT 1", (uid(), today)).fetchone()
    if row and row["status"] == "in_progress" and remaining_seconds(row) <= 0:
        finalize_test(db, row, {})  # time ran out while the user was away
        row = db.execute("SELECT * FROM tests WHERE id = ?", (row["id"],)).fetchone()
    if row and row["status"] == "completed":
        return err("You have already completed today's daily quiz.", 409, completed=True, test_id=row["id"])
    if row:  # resume the same questions
        return jsonify(test_payload(db, row["id"]))
    rnd = random.Random("brain-master-daily-" + today)  # same questions for every user on a given day
    ids = []
    for subjects, count in DAILY_PLAN:
        ids.extend(pick_random(db, subjects, count, rnd=rnd))
    test_id = create_test(db, uid(), "daily", "Daily GK Quiz - " + date.today().strftime("%d %b %Y"), None,
                          ids, DAILY_DURATION, 0.0, today)
    return jsonify(test_payload(db, test_id)), 201


# ---- history
@app.get("/api/history")
@login_required
def history():
    kind = request.args.get("type")
    sql = "SELECT * FROM tests WHERE user_id = ? AND status = 'completed'"
    params = [uid()]
    if kind in TEST_TYPES:
        sql += " AND test_type = ?"
        params.append(kind)
    sql += " ORDER BY id DESC LIMIT 200"
    rows = get_db().execute(sql, params).fetchall()
    return jsonify({"tests": [test_summary(r) for r in rows]})


@app.get("/api/history/<int:test_id>")
@login_required
def history_detail(test_id):
    db = get_db()
    test = get_user_test(db, test_id)
    if not test or test["status"] != "completed":
        return err("Test result not found.", 404)
    return jsonify(build_result(db, test_id))


@app.delete("/api/history/<int:test_id>")
@login_required
def history_delete(test_id):
    db = get_db()
    if not get_user_test(db, test_id):
        return err("Test result not found.", 404)
    db.execute("DELETE FROM tests WHERE id = ?", (test_id,))
    db.commit()
    return jsonify({"ok": True})


# ---- performance dashboard
@app.get("/api/dashboard")
@login_required
def dashboard():
    db = get_db()
    user_id = uid()
    t = db.execute(
        "SELECT COUNT(*) AS n, AVG(percentage) AS avg_pct, MAX(percentage) AS best, SUM(correct) AS c, "
        "SUM(wrong) AS w, SUM(skipped) AS s, SUM(time_taken) AS tt FROM tests "
        "WHERE user_id = ? AND status = 'completed'", (user_id,)).fetchone()
    correct, wrong, skipped = t["c"] or 0, t["w"] or 0, t["s"] or 0
    attempted = correct + wrong
    streak, week = streak_info(db, user_id)
    today = date.today().isoformat()
    daily_done = bool(db.execute("SELECT 1 FROM tests WHERE user_id = ? AND test_type = 'daily' AND test_date = ? "
                                 "AND status = 'completed'", (user_id,
                                                              today)).fetchone())

    subj = db.execute(
        "SELECT q.subject AS subject, COUNT(ta.selected) AS attempted, COALESCE(SUM(ta.is_correct), 0) AS correct "
        "FROM test_answers ta JOIN tests t ON t.id = ta.test_id JOIN questions q ON q.id = ta.question_id "
        "WHERE t.user_id = ? AND t.status = 'completed' GROUP BY q.subject", (user_id,)).fetchall()
    subject_perf = [{"subject": r["subject"], "attempted": r["attempted"], "correct": r["correct"],
                     "accuracy": round(r["correct"] * 100 / r["attempted"], 1) if r["attempted"] else 0.0}
                    for r in subj]
    subject_perf.sort(key=lambda x: x["subject"])
    weak_subjects = sorted([s for s in subject_perf if s["attempted"] >= 3 and s["accuracy"] < 60],
                           key=lambda x: x["accuracy"])[:3]

    topics = db.execute(
        "SELECT q.subject AS subject, q.topic AS topic, COUNT(ta.selected) AS attempted, "
        "COALESCE(SUM(ta.is_correct), 0) AS correct FROM test_answers ta JOIN tests t ON t.id = ta.test_id "
        "JOIN questions q ON q.id = ta.question_id WHERE t.user_id = ? AND t.status = 'completed' "
        "GROUP BY q.subject, q.topic HAVING COUNT(ta.selected) >= 2", (user_id,)).fetchall()
    topic_perf = [{"subject": r["subject"], "topic": r["topic"], "attempted": r["attempted"],
                   "accuracy": round(r["correct"] * 100 / r["attempted"], 1)} for r in topics]
    weak = sorted(topic_perf, key=lambda x: (x["accuracy"], -x["attempted"]))[:5]
    weak = [w for w in weak if w["accuracy"] < 75]
    strong = sorted(topic_perf, key=lambda x: (-x["accuracy"], -x["attempted"]))[:3]
    strong = [s for s in strong if s["accuracy"] >= 75]

    trend_rows = db.execute("SELECT * FROM tests WHERE user_id = ? AND status = 'completed' ORDER BY id DESC LIMIT 10",
                            (user_id,)).fetchall()
    trend = [{"id": r["id"], "title": r["title"], "type": r["test_type"], "percentage": round(r["percentage"], 1),
              "date": r["submitted_at"]} for r in reversed(trend_rows)]
    recent = [test_summary(r) for r in trend_rows[:5]]
    types = db.execute("SELECT test_type, COUNT(*) AS n FROM tests WHERE user_id = ? AND status = 'completed' "
                       "GROUP BY test_type", (user_id,)).fetchall()
    user = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return jsonify({
        "user": user_dict(user),
        "stats": {
            "tests_taken": t["n"], "avg_percentage": round(t["avg_pct"] or 0, 1), "best_percentage": round(t["best"] or 0, 1),
            "accuracy": round(correct * 100 / attempted, 1) if attempted else 0.0,
            "questions_attempted": attempted, "correct": correct, "wrong": wrong, "skipped": skipped,
            "time_spent": t["tt"] or 0, "streak": streak, "daily_done": daily_done,
        },
        "week": week, "subject_performance": subject_perf, "weak_subjects": weak_subjects,
        "weak_topics": weak, "strong_topics": strong,
        "trend": trend, "recent": recent, "by_type": {r["test_type"]: r["n"] for r in types},
    })


# --------------------------------------------------------------------------- AI question assistant
# A free, offline assistant: rule-based maths solver + study-notes lookup + TF-IDF search over the
# question bank + an endless generator for aptitude questions. No external API is used.

_BIN_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
            ast.Pow: operator.pow, ast.Mod: operator.mod, ast.FloorDiv: operator.floordiv}
_UN_OPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}


def safe_eval(expr):
    """Evaluate a plain arithmetic expression without using eval()."""
    def walk(node):
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
            left, right = walk(node.left), walk(node.right)
            if isinstance(node.op, ast.Pow) and (abs(right) > 200 or abs(left) > 1e6):
                raise ValueError("Number too large")
            return _BIN_OPS[type(node.op)](left, right)
        if isinstance(node, ast.UnaryOp) and type(node.op) in _UN_OPS:
            return _UN_OPS[type(node.op)](walk(node.operand))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "sqrt" \
                and len(node.args) == 1 and not node.keywords:
            return math.sqrt(walk(node.args[0]))
        raise ValueError("Unsupported expression")
    return walk(ast.parse(expr, mode="eval"))


def fmt(n):
    if isinstance(n, float):
        if math.isnan(n) or math.isinf(n):
            return str(n)
        if abs(n - round(n)) < 1e-9:
            return f"{int(round(n)):,}"
        return f"{n:,.4f}".rstrip("0").rstrip(".")
    return f"{n:,}"


def rs(n):
    return "Rs " + fmt(n)


NUM = r"(\d+(?:\.\d+)?)"


def plain_numbers(text):
    return [float(x) for x in re.findall(r"\d+(?:\.\d+)?", text.replace(",", ""))]


def try_math(msg):
    low = msg.lower().strip().rstrip("?.! ")
    clean = re.sub(r"^(what is|what's|calculate|compute|solve|find|evaluate|value of)\s+", "", low).replace("=", "").strip()

    m = re.search(NUM + r"\s*(?:%|percent)\s*of\s*" + NUM, clean)
    if m:
        p, v = float(m.group(1)), float(m.group(2))
        return (f"**{fmt(p)}% of {fmt(v)}** = ({fmt(p)} / 100) x {fmt(v)} = **{fmt(p * v / 100)}**")
    m = re.search(NUM + r"\s*is\s*what\s*(?:percent|%)\s*of\s*" + NUM, clean) or \
        re.search(r"what\s*(?:percent|%)\s*of\s*" + NUM + r"\s*is\s*" + NUM, clean)
    if m:
        a, b = float(m.group(1)), float(m.group(2))
        part, whole = (a, b) if "is what" in clean else (b, a)
        if whole == 0:
            return "The whole cannot be zero."
        return f"({fmt(part)} / {fmt(whole)}) x 100 = **{fmt(part * 100 / whole)}%**"

    nums = plain_numbers(clean)
    if "compound interest" in clean and len(nums) >= 3:
        p, r, t = nums[:3]
        amount = p * (1 + r / 100) ** t
        return (f"**Compound interest** (compounded yearly)\nAmount = P x (1 + R/100)^T = {fmt(p)} x (1 + {fmt(r)}/100)^{fmt(t)} = {rs(round(amount, 2))}\n"
                f"CI = Amount - P = **{rs(round(amount - p, 2))}**")
    if "simple interest" in clean and len(nums) >= 3:
        p, r, t = nums[:3]
        si = p * r * t / 100
        return (f"**Simple interest** = P x R x T / 100 = {fmt(p)} x {fmt(r)} x {fmt(t)} / 100 = **{rs(round(si, 2))}**\n"
                f"Total amount = {rs(round(p + si, 2))}")
    if re.search(r"\b(average|mean)\b", clean) and len(nums) >= 2:
        avg = sum(nums) / len(nums)
        return f"Sum = {fmt(sum(nums))}, count = {len(nums)}\n**Average = {fmt(sum(nums))} / {len(nums)} = {fmt(avg)}**"
    cp = re.search(r"(?:\bcp\b|cost price)\D{0,12}" + NUM, clean.replace(",", ""))
    sp = re.search(r"(?:\bsp\b|selling price)\D{0,12}" + NUM, clean.replace(",", ""))
    if cp and sp:
        c, s = float(cp.group(1)), float(sp.group(1))
        if c == 0:
            return "Cost price cannot be zero."
        diff = s - c
        label = "Profit" if diff >= 0 else "Loss"
        return f"{label} = |SP - CP| = {fmt(abs(diff))}\n**{label} % = ({fmt(abs(diff))} / {fmt(c)}) x 100 = {fmt(abs(diff) * 100 / c)}%**"
    m = re.search(NUM + r"\s*km\s*/?\s*(?:h|hr|hour)\s*(?:to|in|into)\s*m\s*/?\s*s", clean)
    if m:
        v = float(m.group(1))
        return f"{fmt(v)} km/h x 5/18 = **{fmt(v * 5 / 18)} m/s**"
    m = re.search(NUM + r"\s*m\s*/?\s*s\s*(?:to|in|into)\s*km\s*/?\s*(?:h|hr|hour)", clean)
    if m:
        v = float(m.group(1))
        return f"{fmt(v)} m/s x 18/5 = **{fmt(v * 18 / 5)} km/h**"
    m = re.search(r"\b(lcm|hcf|gcd)\b\D*?(\d+)\D+?(\d+)", clean)
    if m:
        a, b = int(m.group(2)), int(m.group(3))
        if m.group(1) == "lcm":
            return f"**LCM({a}, {b}) = {math.lcm(a, b)}**\nUse: LCM x HCF = product of the two numbers."
        return f"**HCF({a}, {b}) = {math.gcd(a, b)}**\nUse: LCM x HCF = product of the two numbers."
    m = re.search(r"(?:square root|sqrt)\s*(?:of)?\s*" + NUM, clean)
    if m and "(" not in clean:
        v = float(m.group(1))
        return f"**Square root of {fmt(v)} = {fmt(math.sqrt(v))}**"
    m = re.search(r"factorial\s*(?:of)?\s*(\d+)", clean) or re.fullmatch(r"(\d+)\s*!", clean)
    if m:
        n = int(m.group(1))
        if n > 60:
            return "Please use a number up to 60 for factorials."
        return f"**{n}! = {math.factorial(n):,}**"
    m = re.search(r"is\s*(\d+)\s*(?:a\s*)?prime", clean)
    if m:
        n = int(m.group(1))
        if n < 2:
            return f"**{n} is not prime** (primes start from 2)."
        for d in range(2, int(math.isqrt(n)) + 1):
            if n % d == 0:
                return f"**{n} is not prime** - it is divisible by {d} ({n} = {d} x {n // d})."
        return f"**{n} is a prime number** - no divisor between 2 and {math.isqrt(n)}."
    if "together" in clean and re.search(r"\bdays?\b", clean) and len(nums) == 2 and 0 not in nums:
        x, y = nums
        return (f"Rates: 1/{fmt(x)} + 1/{fmt(y)} = {fmt(x + y)}/{fmt(x * y)} per day\n"
                f"**Together they need {fmt(x * y / (x + y))} days** (formula: xy / (x + y)).")

    expr = clean.replace("^", "**")
    expr = re.sub(r"(?<=[\d)])\s*[x×]\s*(?=[\d(])", "*", expr).replace("×", "*").replace("÷", "/")
    if re.fullmatch(r"[\d\s.+\-*/()sqrt]+", expr) and re.search(r"\d", expr) and re.search(r"[+\-*/]|sqrt", expr):
        try:
            return f"{clean} = **{fmt(safe_eval(expr))}**"
        except (ValueError, SyntaxError, ZeroDivisionError, OverflowError, TypeError):
            return "I couldn't evaluate that expression. Please check the brackets and operators."
    return None


STUDY_NOTES = [
    (["percentage", "percent"], "**Percentage - key ideas**\n- x% of y = x y / 100\n- % change = (change / original) x 100\n- Increase by x% means multiply by (1 + x/100); decrease means (1 - x/100)\n- Successive changes a% and b%: net = a + b + ab/100\n- Handy fractions: 1/8 = 12.5%, 1/6 = 16.67%, 1/3 = 33.33%"),
    (["profit", "loss", "discount", "cost price", "selling price", "marked price"], "**Profit, Loss & Discount**\n- Profit = SP - CP; Profit % = Profit / CP x 100\n- SP = CP x (100 + P%)/100; CP = SP x 100/(100 + P%)\n- Discount = Marked price - SP; Discount % is on the marked price\n- Successive discounts d1, d2: net = d1 + d2 - d1 d2/100"),
    (["simple interest"], "**Simple Interest**\n- SI = P x R x T / 100\n- Amount = P + SI\n- Principal = SI x 100 / (R x T)\n- Tip: SI grows in a straight line; CI grows faster."),
    (["compound interest"], "**Compound Interest**\n- Amount = P (1 + R/100)^T (yearly compounding)\n- CI = Amount - P\n- Half-yearly: rate R/2, time 2T; quarterly: rate R/4, time 4T\n- For 2 years: CI - SI = P (R/100)^2"),
    (["time and work", "time & work", "work and time", "pipes", "cistern", "tank"], "**Time & Work**\n- Work rate = 1 / days taken\n- A and B together: xy/(x + y) days\n- Total work = men x days (man-days)\n- Pipes: inlet adds, outlet subtracts from the rate"),
    (["speed", "distance", "train", "relative speed", "boat", "stream"], "**Speed, Distance & Time**\n- Distance = Speed x Time\n- km/h to m/s: multiply by 5/18; m/s to km/h: multiply by 18/5\n- Average speed for equal distances = 2xy/(x + y)\n- Train crossing a pole: length / speed; crossing a platform: (length + platform) / speed\n- Boats: downstream = u + v, upstream = u - v"),
    (["average", "mean"], "**Average**\n- Average = Sum / Number of items\n- Adding an item x to n items: new average = (old sum + x)/(n + 1)\n- Consecutive numbers: average = middle value\n- Weighted average = sum of (value x weight) / sum of weights"),
    (["ratio", "proportion"], "**Ratio & Proportion**\n- a:b = a/b; to share T in ratio a:b, parts are aT/(a+b) and bT/(a+b)\n- If a:b and b:c are given, make b equal, then combine\n- Proportion: a:b = c:d means ad = bc"),
    (["number series", "series"], "**Number Series - what to check**\n1. Constant difference (+d)\n2. Constant ratio (x r)\n3. Differences that themselves form a pattern (+2, +4, +6)\n4. Squares, cubes, primes\n5. Alternating patterns (two interleaved series)"),
    (["blood relation", "blood relations", "family tree"], "**Blood Relations**\n- Draw a family tree: use squares for males, circles for females\n- Mother's brother = maternal uncle; father's sister = paternal aunt\n- Mother's/father's brother's or sister's child = cousin\n- Solve from the known person outward, one statement at a time"),
    (["coding", "decoding", "coded"], "**Coding-Decoding**\n- Letter shifting: +1, -1, +2 ... check the first letter, then verify the rest\n- Position values: A=1 ... Z=26; the opposite letter of x is 27 - x\n- Reverse-order codes and symbol substitution are common\n- Write the alphabet with numbers on paper to avoid slips"),
    (["direction", "directions"], "**Direction Sense**\n- Right turn = clockwise, left turn = anticlockwise\n- Always draw the path with N, E, S, W\n- Net displacement = straight line from start to end\n- Use Pythagoras for a right-angle path (3-4-5, 5-12-13)"),
    (["syllogism"], "**Syllogism**\n- Draw Venn diagrams for each statement\n- 'All A are B' - A circle inside B\n- 'Some A are B' - circles overlap\n- 'No A is B' - circles are separate\n- A conclusion follows only if it is true in EVERY possible diagram"),
    (["calendar", "day of the week", "odd days"], "**Calendar**\n- 7 days in a week; find the remainder when days are divided by 7 (odd days)\n- Ordinary year = 1 odd day, leap year = 2 odd days\n- 100 years = 5 odd days, 200 years = 3, 300 years = 1, 400 years = 0\n- Leap year: divisible by 4 (centuries must be divisible by 400)"),
    (["clock", "hour hand", "minute hand"], "**Clocks**\n- Minute hand moves 6 degrees per minute; hour hand 0.5 degrees per minute\n- Angle = |30H - 5.5M| (H hours, M minutes)\n- Hands coincide 11 times and are at right angles 22 times in 12 hours"),
    (["mensuration", "area", "volume", "perimeter"], "**Mensuration**\n- Circle: area = pi r^2, circumference = 2 pi r\n- Triangle: 1/2 x base x height; Rectangle: l x b; Square: a^2\n- Cube: volume a^3, surface 6a^2; Cuboid volume l x b x h\n- Cylinder: volume pi r^2 h; Sphere: 4/3 pi r^3"),
    (["algebra", "identity", "identities", "quadratic"], "**Algebra identities**\n- (a + b)^2 = a^2 + 2ab + b^2; (a - b)^2 = a^2 - 2ab + b^2\n- a^2 - b^2 = (a + b)(a - b)\n- (a + b)^2 - (a - b)^2 = 4ab\n- Quadratic ax^2 + bx + c = 0: x = (-b +/- sqrt(b^2 - 4ac)) / 2a"),
    (["strategy", "time management", "negative marking", "how to prepare", "study plan", "tips", "tip", "exam tips"], "**Exam strategy**\n- Do a quick first pass: solve easy questions first, mark the rest for review\n- With negative marking, guess only when you can eliminate at least two options\n- Spend about 1 minute per question; skip anything that takes more than 90 seconds\n- Revise formulas daily; take one timed mock every week and review EVERY wrong answer\n- Track weak topics on the Performance page and practise those first"),
]

SUBJECT_ALIASES = {
    "general knowledge": "General Knowledge", "gk": "General Knowledge", "general awareness": "General Knowledge",
    "history": "History", "geography": "Geography", "polity": "Polity", "civics": "Polity", "constitution": "Polity",
    "science": "Science", "physics": "Science", "chemistry": "Science", "biology": "Science",
    "economy": "Economy", "economics": "Economy", "banking": "Economy",
    "computer": "Computer", "computers": "Computer", "programming": "Computer", "it": "Computer",
    "english": "English", "grammar": "English", "vocabulary": "English",
    "aptitude": "Aptitude", "quant": "Aptitude", "maths": "Aptitude", "math": "Aptitude", "mathematics": "Aptitude",
    "reasoning": "Reasoning", "logical": "Reasoning", "logic": "Reasoning",
}

STOPWORDS = set("a an the is are was were of in on at to for and or what which who whom whose how when where why do does did "
                "me my you your tell about give please explain define meaning mean from with by it this that be as can could "
                "would should i we us name".split())


def tokenize(text):
    out = []
    for t in re.findall(r"[a-z0-9]+", text.lower()):
        if t in STOPWORDS or len(t) < 2:
            continue
        out.append(t[:-1] if len(t) > 3 and t.endswith("s") else t)
    return out


def search_bank(db, query, limit=3):
    rows = db.execute("SELECT id, subject, topic, question, options, correct, explanation FROM questions").fetchall()
    docs = []
    df = Counter()
    for r in rows:
        opts = json.loads(r["options"])
        q_tokens = set(tokenize(r["question"]))
        o_tokens = set(tokenize(" ".join(opts) + " " + r["explanation"] + " " + r["topic"]))
        docs.append((r, q_tokens, o_tokens))
        df.update(q_tokens | o_tokens)
    n = len(docs)
    wanted = set(tokenize(query))
    known = {t for t in wanted if df.get(t)}
    if not known:
        return []
    scored = []
    for r, q_tokens, o_tokens in docs:
        score, matched = 0.0, 0
        for t in known:
            idf = math.log((n + 1) / (df[t] + 0.5))
            if t in q_tokens:
                score += 2 * idf
                matched += 1
            elif t in o_tokens:
                score += idf
                matched += 1
        if matched:
            scored.append((score, matched, r))
    if not scored:
        return []
    scored.sort(key=lambda x: -x[0])
    best = scored[0][0]
    need = max(1, math.ceil(len(known) / 2))
    result = [(s, r) for s, m, r in scored if m >= need and s >= 0.6 * best][:limit]
    return result if result and result[0][0] >= 2.5 else []


# ---- endless generated aptitude questions
def _options(answer, step, formatter):
    cands = [answer + step, answer - step, answer + 2 * step, answer - 2 * step, answer + 3 * step, answer * 2]
    cands = [c for c in cands if c > 0 and c != answer]
    seen, picks = set(), []
    random.shuffle(cands)
    for c in cands:
        if c not in seen:
            seen.add(c)
            picks.append(c)
        if len(picks) == 3:
            break
    return formatter(answer), [formatter(c) for c in picks]


def _gen_percent():
    base = random.choice([80, 120, 150, 200, 250, 360, 400, 480, 500, 600, 750])
    pct = random.choice([5, 10, 12, 15, 20, 25, 30, 35, 40, 45, 60])
    ans = base * pct // 100 if (base * pct) % 100 == 0 else base * pct / 100
    a, w = _options(ans, max(1, round(ans * 0.1)) if ans >= 10 else 1, fmt)
    return ("Percentage", f"What is {pct}% of {base}?", a, w, f"{pct}% of {base} = ({pct}/100) x {base} = {fmt(ans)}.")


def _gen_si():
    p = random.choice(range(2000, 10001, 500))
    r = random.randint(4, 12)
    t = random.randint(2, 5)
    ans = p * r * t // 100
    a, w = _options(ans, p * r // 100, rs)
    return ("Simple Interest", f"Find the simple interest on Rs {p:,} at {r}% per annum for {t} years.", a, w,
            f"SI = P x R x T / 100 = {p:,} x {r} x {t} / 100 = Rs {ans:,}.")


def _gen_average():
    nums = [random.randint(10, 90) for _ in range(4)]
    last = random.choice([v for v in range(10, 91) if (sum(nums) + v) % 5 == 0])
    nums.append(last)
    ans = sum(nums) // 5
    a, w = _options(ans, random.choice([1, 2, 3]), fmt)
    return ("Average", "Find the average of " + ", ".join(str(n) for n in nums) + ".", a, w,
            f"Sum = {sum(nums)}; average = {sum(nums)} / 5 = {ans}.")


def _gen_speed():
    s = random.choice([30, 36, 40, 45, 48, 54, 60, 72, 80])
    t = random.choice([2, 3, 4, 5, 6])
    ans = s * t
    a, w = _options(ans, s, lambda v: f"{fmt(v)} km")
    return ("Speed & Distance", f"A vehicle moves at {s} km/h for {t} hours. How much distance does it cover?", a, w,
            f"Distance = speed x time = {s} x {t} = {ans} km.")


def _gen_ratio():
    a1, b1 = random.choice([(1, 2), (2, 3), (3, 4), (3, 5), (2, 5), (4, 5)])
    k = random.choice([20, 30, 40, 50, 60, 80, 100])
    total = (a1 + b1) * k
    ans = max(a1, b1) * k
    a, w = _options(ans, k, rs)
    return ("Ratio & Proportion", f"Divide Rs {total:,} in the ratio {a1}:{b1}. What is the larger share?", a, w,
            f"Total parts = {a1 + b1}; one part = {total:,}/{a1 + b1} = {k}. Larger share = {max(a1, b1)} x {k} = Rs {ans:,}.")


def _gen_profit():
    cp = random.choice(range(200, 1201, 50))
    p = random.choice([10, 20, 30, 40, 50])
    ans = cp * (100 + p) // 100
    a, w = _options(ans, cp // 10, rs)
    return ("Profit & Loss", f"A shopkeeper buys an article for Rs {cp:,} and sells it at a profit of {p}%. Find the selling price.",
            a, w, f"SP = CP x (100 + {p})/100 = {cp:,} x {100 + p}/100 = Rs {ans:,}.")


def _gen_series():
    if random.random() < 0.5:
        start, d = random.randint(2, 20), random.randint(2, 9)
        seq = [start + i * d for i in range(5)]
        ans = start + 5 * d
        hint = f"The series increases by {d} each time, so the next number is {seq[-1]} + {d} = {ans}."
    else:
        start, r = random.randint(1, 5), random.choice([2, 3])
        seq = [start * r ** i for i in range(5)]
        ans = start * r ** 5
        hint = f"Each term is multiplied by {r}, so the next number is {seq[-1]} x {r} = {ans}."
    a, w = _options(ans, random.choice([2, 3, 4]), fmt)
    return ("Number Series", "Find the next number: " + ", ".join(str(x) for x in seq) + ", ?", a, w, hint)


GENERATORS = [_gen_percent, _gen_si, _gen_average, _gen_speed, _gen_ratio, _gen_profit, _gen_series]


def make_generated_question(db):
    topic, text, answer, wrong, explanation = random.choice(GENERATORS)()
    options = [answer] + wrong
    while len(options) < 4:  # extremely rare: not enough distinct distractors
        options.append(str(random.randint(1, 999)))
    options = options[:4]
    random.shuffle(options)
    cur = db.execute(
        "INSERT INTO generated_questions (subject, topic, question, options, correct, explanation, created_at) VALUES (?,?,?,?,?,?,?)",
        ("Aptitude", topic, text, json.dumps(options), options.index(answer), explanation, now_utc().isoformat()))
    db.commit()
    return {"token": f"g:{cur.lastrowid}", "subject": "Aptitude", "topic": topic, "question": text, "options": options}


def bank_question_payload(row):
    return {"token": f"b:{row['id']}", "subject": row["subject"], "topic": row["topic"], "question": row["question"],
            "options": json.loads(row["options"])}


def detect_subject(low):
    for alias in sorted(SUBJECT_ALIASES, key=len, reverse=True):
        if re.search(r"\b" + re.escape(alias) + r"\b", low):
            return SUBJECT_ALIASES[alias]
    return None


HELP_TEXT = ("Hi! I'm your **Brain Master AI** study assistant. I work offline and free - here is what I can do:\n"
             "- **Solve maths**: \"20% of 450\", \"simple interest 5000 8 3\", \"average of 12, 18, 30\", \"LCM of 12 and 18\"\n"
             "- **Quiz you**: \"quiz me on History\" or \"give me a reasoning question\"\n"
             "- **Generate fresh aptitude questions**: \"generate an aptitude question\"\n"
             "- **Revise formulas and tips**: \"formula for compound interest\", \"time management tips\"\n"
             "- **Look up facts** from the question bank: \"capital of Australia\", \"who founded the Mughal empire\"")
SUGGESTIONS = ["Quiz me on History", "Generate an aptitude question", "Formula for compound interest",
               "20% of 450", "Time management tips", "Who founded the Mughal empire?"]


@app.post("/api/assistant")
@login_required
def assistant():
    data = request.get_json(silent=True) or {}
    msg = str(data.get("message", "")).strip()[:500]
    db = get_db()
    if not msg:
        return jsonify({"reply": HELP_TEXT, "suggestions": SUGGESTIONS})
    low = msg.lower()

    if re.match(r"^(hi|hello|hey|namaste|good (morning|afternoon|evening)|help|what can you do|who are you)\b", low):
        return jsonify({"reply": HELP_TEXT, "suggestions": SUGGESTIONS})
    if re.match(r"^(thanks|thank you|thx|ok thanks)\b", low):
        return jsonify({"reply": "You're welcome! Keep practising daily - consistency beats cramming. 💪", "suggestions": SUGGESTIONS})

    solved = try_math(msg)
    if solved:
        return jsonify({"reply": solved, "suggestions": ["Quiz me on Aptitude", "Formula for percentage", "Generate an aptitude question"]})

    wants_notes = re.search(r"\b(formula|formulas|tip|tips|trick|tricks|shortcut|shortcuts|strategy|explain|how to|notes|revise|concept)\b", low)
    wants_question = re.search(r"\b(quiz|mcq|question|questions|practice|test me|ask me)\b", low) and not wants_notes
    subject = detect_subject(low)

    if wants_question:
        wants_fresh = re.search(r"\b(generate|generated|fresh|new|endless|unlimited|another)\b", low)
        if wants_fresh and subject in (None, "Aptitude"):
            payload = make_generated_question(db)
            return jsonify({"reply": "Here's a freshly generated aptitude question. Pick an answer:", "question": payload,
                            "suggestions": ["Generate another aptitude question", "Formula for percentage"]})
        subjects = [subject] if subject else list(SUBJECT_META)
        topic = None
        if subject:
            for r in db.execute("SELECT DISTINCT topic FROM questions WHERE subject = ?", (subject,)).fetchall():
                if r["topic"].lower() in low:
                    topic = r["topic"]
                    break
        ids = fetch_ids(db, subjects, topic)
        if not ids:
            return jsonify({"reply": "I couldn't find a question for that. Try another subject.", "suggestions": SUGGESTIONS})
        row = db.execute("SELECT * FROM questions WHERE id = ?", (random.choice(ids),)).fetchone()
        label = subject or "any subject"
        return jsonify({"reply": f"Here's a practice question from **{label}**. Pick an answer:",
                        "question": bank_question_payload(row),
                        "suggestions": [f"Quiz me on {subject or 'Reasoning'}", "Generate an aptitude question"]})

    for keywords, note in STUDY_NOTES:
        if any(re.search(r"\b" + re.escape(k) + r"\b", low) for k in keywords):
            return jsonify({"reply": note, "suggestions": ["Quiz me on Aptitude", "Generate an aptitude question", "Time management tips"]})

    hits = search_bank(db, msg)
    if hits:
        parts = ["**Here is what I found in the question bank:**"]
        for i, (_score, r) in enumerate(hits, start=1):
            opts = json.loads(r["options"])
            parts.append(f"**{i}. {r['question']}**\nAnswer: **{opts[r['correct']]}**\n{r['explanation']}  _({r['subject']} - {r['topic']})_")
        return jsonify({"reply": "\n\n".join(parts), "suggestions": ["Quiz me on " + hits[0][1]["subject"], "Generate an aptitude question"]})

    return jsonify({"reply": "I couldn't find anything for that. " + HELP_TEXT, "suggestions": SUGGESTIONS})


@app.post("/api/assistant/check")
@login_required
def assistant_check():
    data = request.get_json(silent=True) or {}
    token = str(data.get("token", ""))
    try:
        selected = int(data.get("selected"))
    except (TypeError, ValueError):
        return err("Invalid answer.")
    if not 0 <= selected <= 3 or not re.fullmatch(r"[bg]:\d+", token):
        return err("Invalid answer.")
    kind, rid = token.split(":")
    table = "questions" if kind == "b" else "generated_questions"
    row = get_db().execute(f"SELECT options, correct, explanation FROM {table} WHERE id = ?", (int(rid),)).fetchone()
    if not row:
        return err("Question not found.", 404)
    return jsonify({"correct": selected == row["correct"], "correct_index": row["correct"],
                    "correct_answer": json.loads(row["options"])[row["correct"]], "explanation": row["explanation"]})


# --------------------------------------------------------------------------- error handlers
@app.errorhandler(404)
def not_found(_e):
    if request.path.startswith("/api/"):
        return err("Not found.", 404)
    return send_from_directory(os.path.join(BASE_DIR, "templates"), "index.html")


@app.errorhandler(405)
def bad_method(_e):
    return err("Method not allowed.", 405)


@app.errorhandler(500)
def server_error(_e):
    return err("Something went wrong on the server. Please try again.", 500)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"\n  Brain Master AI is running ->  http://127.0.0.1:{port}\n")
    app.run(host="127.0.0.1", port=port, debug=True)
