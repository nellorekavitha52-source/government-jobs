# Brain Master AI

Competitive exam preparation platform - MCA major project.
**Stack:** HTML, CSS, JavaScript (no libraries) | Python Flask | SQLite. 100% free, no paid APIs, works offline.

## Features

| # | Feature | Where |
|---|---------|-------|
| 1 | Home dashboard (stats, streak, recent tests, focus areas, score trend) | Dashboard |
| 2 | Daily GK quiz (10 questions, same set for everyone each day, streak tracking) | Daily Quiz |
| 3 | Subject-wise quizzes (10 subjects, topic / difficulty / length filters) | Subject Quizzes |
| 4 | Competitive exam mock tests (SSC CGL, Banking, UPSC, Railway, MCA entrance) | Mock Tests |
| 5 | Aptitude and reasoning topic drills | Aptitude & Reasoning |
| 6 | AI question assistant (offline: maths solver, formulas, fact lookup, endless generated questions) | AI Assistant |
| 7 | Timer-based tests (auto-submit at zero, enforced on the server) | every test |
| 8 | Automatic scoring with negative marking | every test |
| 9 | Explanation for every correct, wrong and skipped answer | Result page |
| 10 | Performance dashboard (trend, accuracy by subject, weak/strong topics) | Performance |
| 11 | Registration and login (hashed passwords, sessions) | Login screen |
| 12 | Previous test history (filter, review, delete) | Test History |

## Project structure

```
brain-master-ai/
├── app.py                  Flask backend: API, database, scoring, AI assistant
├── seed_data.py            Question bank (217 questions with explanations)
├── test_app.py             Automated tests (18 tests)
├── requirements.txt        Python dependencies (just Flask)
├── README.md
├── templates/
│   └── index.html          Single-page app shell
└── static/
    ├── css/style.css       Responsive styling, light + dark theme
    └── js/app.js           Front-end logic (router, timer, charts, chat)
```
`brainmaster.db` (SQLite) is created automatically the first time you run the app.

## Setup in VS Code (step by step)

1. **Install the tools (one time).**
   - Python 3.9 or newer from https://www.python.org/downloads/ - on Windows, tick **"Add Python to PATH"** in the installer.
   - Visual Studio Code from https://code.visualstudio.com/
   - In VS Code open the Extensions panel (`Ctrl+Shift+X`) and install **Python** (by Microsoft).
2. **Open the project.** `File > Open Folder...` and choose the `brain-master-ai` folder (the one containing `app.py`).
3. **Open a terminal.** `Terminal > New Terminal` (`` Ctrl+` ``).
4. **Create a virtual environment.**
   - Windows: `python -m venv venv`
   - macOS / Linux: `python3 -m venv venv`
5. **Activate it.**
   - Windows (PowerShell): `venv\Scripts\Activate.ps1`
     If PowerShell blocks it, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, or use Command Prompt: `venv\Scripts\activate.bat`
   - macOS / Linux: `source venv/bin/activate`

   You should see `(venv)` at the start of the prompt. If VS Code asks "We noticed a new environment", click **Yes**. You can also pick it with `Ctrl+Shift+P > Python: Select Interpreter`.
6. **Install dependencies.** `pip install -r requirements.txt`
7. **Run the app.** `python app.py` (on macOS/Linux you may need `python3 app.py`)
8. **Open the website.** Go to **http://127.0.0.1:5000** in your browser (or `Ctrl+click` the link in the terminal).
9. **Create an account** on the first screen and start practising.
10. **Stop the server** with `Ctrl+C` in the terminal.

### Run the automated tests (optional, good for your viva)
```
python -m unittest -v test_app
```
The tests use a temporary database, so your real data is never touched.

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `python` is not recognised | Reinstall Python with "Add to PATH" ticked, or try `py app.py` (Windows) / `python3 app.py` |
| `No module named flask` | The virtual environment is not active. Activate it (step 5), then `pip install -r requirements.txt` |
| `Address already in use` / port 5000 busy | Run on another port: `set PORT=5001` then `python app.py` (Windows CMD), `$env:PORT=5001; python app.py` (PowerShell), or `PORT=5001 python app.py` (macOS/Linux) |
| Page says "Cannot reach the server" | The Flask app is not running. Start it with `python app.py` |
| Want a clean database | Stop the app, delete `brainmaster.db`, start again (all accounts and results are removed) |
| Forgot your password | There is no email reset in this offline project - register a new account |

## How it works (for your project report)

- **Authentication:** passwords are hashed with Werkzeug (`generate_password_hash`); the session is a signed, HTTP-only cookie.
- **Anti-cheating design:** the browser never receives correct answers or explanations while a test is running. The server grades the submission, and the timer deadline is derived from the server-side start time, so refreshing the page cannot reset it.
- **Scoring:** +1 per correct answer, minus the negative-marking value per wrong answer (0.25 / 0.33 / 0.5 depending on the exam), skipped questions score 0. Percentage is floored at 0.
- **Daily quiz:** questions are picked with a random generator seeded by the date, so every user gets the same quiz on a given day. One attempt per day; closing the tab and returning resumes the same questions.
- **AI assistant (free, offline):** a rule-based natural-language handler.
  - Maths: pattern recognition for percentages, interest, averages, profit/loss, LCM/HCF, speed conversion, time & work, primes, plus a safe expression evaluator built on Python's `ast` module (no `eval`).
  - Study notes: keyword-matched formula sheets and exam tips.
  - Fact lookup: TF-IDF style relevance scoring over the question bank.
  - Generator: parameterised templates that create unlimited fresh aptitude questions with worked solutions.
- **Database tables:** `users`, `questions`, `tests`, `test_answers`, `generated_questions`.

## Adding your own questions

Open `seed_data.py` and add a tuple to the `QUESTIONS` list:

```python
("History", "Modern India", "medium", "Question text?", "Correct answer", ["Wrong 1", "Wrong 2", "Wrong 3"], "Why the answer is correct."),
```
Restart the app - new questions are added automatically and options are shuffled. Existing questions and user data are kept.

## Notes

- Mock tests are scaled-down practice papers **inspired by** the real exam patterns, not the official formats.
- For real deployment, set the `SECRET_KEY` environment variable and run with a production server such as `waitress` or `gunicorn` instead of the Flask development server.
