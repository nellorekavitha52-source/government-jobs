"""
Automated tests for Brain Master AI.   Run:  python -m unittest -v test_app
Uses a temporary database, so your real data is never touched.
"""
import json
import os
import tempfile
import unittest

_TMP = tempfile.mkdtemp()
os.environ["BRAIN_DB"] = os.path.join(_TMP, "test.db")

import app as brain  # noqa: E402  (must be imported after BRAIN_DB is set)


class BrainMasterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = brain.app.test_client()

    def post(self, url, body=None, client=None):
        return (client or self.client).post(url, data=json.dumps(body or {}), content_type="application/json")

    def register(self, email="student@example.com", name="Asha Verma", password="secret123", client=None):
        return self.post("/api/register", {"name": name, "email": email, "password": password}, client)

    # ------------------------------------------------------------------ data quality
    def test_00_question_bank_is_valid(self):
        with brain.app.app_context():
            rows = brain.get_db().execute("SELECT * FROM questions").fetchall()
        self.assertGreaterEqual(len(rows), 200)
        for r in rows:
            options = json.loads(r["options"])
            self.assertEqual(len(options), 4, r["question"])
            self.assertEqual(len(set(options)), 4, r["question"])
            self.assertIn(r["correct"], range(4))
            self.assertTrue(r["explanation"].strip())
        subjects = {r["subject"] for r in rows}
        self.assertEqual(subjects, set(brain.SUBJECT_META))

    def test_01_every_mock_exam_has_enough_questions(self):
        with brain.app.app_context():
            db = brain.get_db()
            for key, exam in brain.MOCK_EXAMS.items():
                for name, subjects, count in exam["sections"]:
                    available = len(brain.fetch_ids(db, subjects))
                    self.assertGreaterEqual(available, count, f"{key}/{name}")
            for subjects, count in brain.DAILY_PLAN:
                self.assertGreaterEqual(len(brain.fetch_ids(db, subjects)), count)

    # ------------------------------------------------------------------ auth
    def test_10_pages_and_health(self):
        for url in ("/", "/static/css/style.css", "/static/js/app.js"):
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, url)
            resp.close()
        self.assertEqual(self.client.get("/api/health").get_json()["status"], "ok")

    def test_11_auth_flow(self):
        c = brain.app.test_client()
        self.assertIsNone(c.get("/api/me").get_json()["user"])
        self.assertEqual(c.get("/api/dashboard").status_code, 401)
        self.assertEqual(self.post("/api/register", {"name": "A", "email": "bad", "password": "123456"}, c).status_code, 400)
        self.assertEqual(self.post("/api/register", {"name": "Ravi Kumar", "email": "ravi@example.com", "password": "123"}, c).status_code, 400)
        r = self.register("ravi@example.com", "Ravi Kumar", "123456", c)
        self.assertEqual(r.status_code, 201)
        self.assertEqual(c.get("/api/me").get_json()["user"]["name"], "Ravi Kumar")
        self.assertEqual(self.register("ravi@example.com", "Ravi Kumar", "123456", brain.app.test_client()).status_code, 409)
        self.assertEqual(self.post("/api/logout", {}, c).status_code, 200)
        self.assertIsNone(c.get("/api/me").get_json()["user"])
        self.assertEqual(self.post("/api/login", {"email": "ravi@example.com", "password": "wrong"}, c).status_code, 401)
        self.assertEqual(self.post("/api/login", {"email": "RAVI@example.com", "password": "123456"}, c).status_code, 200)

    # ------------------------------------------------------------------ tests engine
    def _new_user(self, email):
        c = brain.app.test_client()
        self.assertEqual(self.register(email, "Test User", "pass1234", c).status_code, 201)
        return c

    def _take(self, c, payload, strategy):
        """strategy: 'all_correct' | 'all_wrong' | 'none'"""
        with brain.app.app_context():
            db = brain.get_db()
            answers = {}
            for q in payload["questions"]:
                correct = db.execute("SELECT correct FROM questions WHERE id = ?", (q["id"],)).fetchone()["correct"]
                if strategy == "all_correct":
                    answers[str(q["id"])] = correct
                elif strategy == "all_wrong":
                    answers[str(q["id"])] = (correct + 1) % 4
        return self.post(f"/api/tests/{payload['test_id']}/submit", {"answers": answers}, c)

    def test_20_questions_never_expose_answers(self):
        c = self._new_user("leak@example.com")
        payload = self.post("/api/tests/start", {"type": "subject", "subject": "History", "count": 5}, c).get_json()
        for q in payload["questions"]:
            self.assertNotIn("correct", q)
            self.assertNotIn("explanation", q)
            self.assertEqual(len(q["options"]), 4)

    def test_21_subject_quiz_scoring(self):
        c = self._new_user("subject@example.com")
        r = self.post("/api/tests/start", {"type": "subject", "subject": "Polity", "count": 10}, c)
        self.assertEqual(r.status_code, 201)
        payload = r.get_json()
        self.assertEqual(payload["total"], 10)
        self.assertEqual(payload["duration"], 10 * brain.SECONDS_PER_QUESTION)
        res = self._take(c, payload, "all_correct").get_json()
        self.assertEqual(res["test"]["correct"], 10)
        self.assertEqual(res["test"]["percentage"], 100.0)
        self.assertEqual(len(res["review"]), 10)
        self.assertTrue(all(x["status"] == "correct" and x["explanation"] for x in res["review"]))
        # submitting twice returns the same result and does not re-grade
        again = self.post(f"/api/tests/{payload['test_id']}/submit", {"answers": {}}, c).get_json()
        self.assertEqual(again["test"]["correct"], 10)

    def test_22_negative_marking_in_mock(self):
        c = self._new_user("mock@example.com")
        payload = self.post("/api/tests/start", {"type": "mock", "exam": "ssc-cgl"}, c).get_json()
        self.assertEqual(payload["total"], 28)
        self.assertEqual(payload["negative"], 0.5)
        res = self._take(c, payload, "all_wrong").get_json()["test"]
        self.assertEqual(res["wrong"], 28)
        self.assertEqual(res["score"], -14.0)
        self.assertEqual(res["percentage"], 0.0)  # never below zero
        payload2 = self.post("/api/tests/start", {"type": "mock", "exam": "banking"}, c).get_json()
        res2 = self._take(c, payload2, "none").get_json()["test"]
        self.assertEqual((res2["correct"], res2["wrong"], res2["skipped"]), (0, 0, 28))

    def test_23_all_mock_exams_start_and_submit(self):
        c = self._new_user("allmocks@example.com")
        for key, exam in brain.MOCK_EXAMS.items():
            payload = self.post("/api/tests/start", {"type": "mock", "exam": key}, c).get_json()
            self.assertEqual(payload["total"], sum(s[2] for s in exam["sections"]), key)
            ids = [q["id"] for q in payload["questions"]]
            self.assertEqual(len(ids), len(set(ids)), "duplicate questions in " + key)
            res = self._take(c, payload, "all_correct").get_json()["test"]
            self.assertEqual(res["percentage"], 100.0)

    def test_24_aptitude_reasoning_topics(self):
        c = self._new_user("apt@example.com")
        r = self.post("/api/tests/start", {"type": "aptitude", "subject": "Reasoning", "topic": "Number Series", "count": 5}, c)
        self.assertEqual(r.status_code, 201)
        self.assertTrue(all(q["topic"] == "Number Series" for q in r.get_json()["questions"]))
        self.assertEqual(self.post("/api/tests/start", {"type": "aptitude", "subject": "History"}, c).status_code, 400)
        self.assertEqual(self.post("/api/tests/start", {"type": "subject", "subject": "Nope"}, c).status_code, 400)
        self.assertEqual(self.post("/api/tests/start", {"type": "subject", "subject": "History", "difficulty": "x"}, c).status_code, 400)
        self.assertEqual(self.post("/api/tests/start", {"type": "weird"}, c).status_code, 400)

    def test_25_daily_quiz_lifecycle(self):
        a = self._new_user("daily1@example.com")
        b = self._new_user("daily2@example.com")
        st = a.get("/api/tests/daily").get_json()
        self.assertFalse(st["completed"])
        p1 = self.post("/api/tests/daily/start", {}, a)
        self.assertEqual(p1.status_code, 201)
        p1 = p1.get_json()
        self.assertEqual(p1["total"], 10)
        # resuming returns the same questions
        p1b = self.post("/api/tests/daily/start", {}, a).get_json()
        self.assertEqual(p1["test_id"], p1b["test_id"])
        # every user gets the same set of daily questions
        p2 = self.post("/api/tests/daily/start", {}, b).get_json()
        self.assertEqual(sorted(q["id"] for q in p1["questions"]), sorted(q["id"] for q in p2["questions"]))
        self._take(a, p1, "all_correct")
        st = a.get("/api/tests/daily").get_json()
        self.assertTrue(st["completed"])
        self.assertEqual(st["streak"], 1)
        again = self.post("/api/tests/daily/start", {}, a)
        self.assertEqual(again.status_code, 409)
        self.assertTrue(again.get_json()["completed"])

    def test_26_users_cannot_see_each_others_tests(self):
        a = self._new_user("own1@example.com")
        b = self._new_user("own2@example.com")
        payload = self.post("/api/tests/start", {"type": "subject", "subject": "Science", "count": 5}, a).get_json()
        self.assertEqual(self.post(f"/api/tests/{payload['test_id']}/submit", {"answers": {}}, b).status_code, 404)
        self._take(a, payload, "all_correct")
        self.assertEqual(b.get(f"/api/history/{payload['test_id']}").status_code, 404)
        self.assertEqual(b.delete(f"/api/history/{payload['test_id']}").status_code, 404)

    def test_27_invalid_answers_are_treated_as_skipped(self):
        c = self._new_user("badanswers@example.com")
        payload = self.post("/api/tests/start", {"type": "subject", "subject": "Computer", "count": 5}, c).get_json()
        answers = {str(payload["questions"][0]["id"]): 99, str(payload["questions"][1]["id"]): "abc",
                   str(payload["questions"][2]["id"]): True, "12345": 1}
        res = self.post(f"/api/tests/{payload['test_id']}/submit", {"answers": answers}, c).get_json()["test"]
        self.assertEqual(res["skipped"], 5)

    # ------------------------------------------------------------------ history + dashboard
    def test_30_history_and_dashboard(self):
        c = self._new_user("hist@example.com")
        d0 = c.get("/api/dashboard").get_json()
        self.assertEqual(d0["stats"]["tests_taken"], 0)
        p1 = self.post("/api/tests/start", {"type": "subject", "subject": "Economy", "count": 6}, c).get_json()
        self._take(c, p1, "all_correct")
        p2 = self.post("/api/tests/start", {"type": "aptitude", "subject": "Aptitude", "count": 6}, c).get_json()
        self._take(c, p2, "all_wrong")
        h = c.get("/api/history").get_json()["tests"]
        self.assertEqual(len(h), 2)
        self.assertEqual(len(c.get("/api/history?type=aptitude").get_json()["tests"]), 1)
        detail = c.get(f"/api/history/{h[1]['id']}").get_json()
        self.assertEqual(detail["test"]["correct"], 6)
        d = c.get("/api/dashboard").get_json()
        self.assertEqual(d["stats"]["tests_taken"], 2)
        self.assertEqual(d["stats"]["accuracy"], 50.0)
        self.assertEqual(d["stats"]["avg_percentage"], 50.0)
        subjects = {s["subject"]: s["accuracy"] for s in d["subject_performance"]}
        self.assertEqual(subjects["Economy"], 100.0)
        self.assertEqual(subjects["Aptitude"], 0.0)
        self.assertEqual(len(d["trend"]), 2)
        self.assertTrue(any(w["subject"] == "Aptitude" for w in d["weak_subjects"]))
        self.assertFalse(any(w["subject"] == "Economy" for w in d["weak_subjects"]))
        self.assertEqual(c.delete(f"/api/history/{h[0]['id']}").status_code, 200)
        self.assertEqual(len(c.get("/api/history").get_json()["tests"]), 1)

    # ------------------------------------------------------------------ AI assistant
    def ask(self, c, text):
        r = self.post("/api/assistant", {"message": text}, c)
        self.assertEqual(r.status_code, 200)
        return r.get_json()

    def test_40_assistant_maths(self):
        c = self._new_user("ai1@example.com")
        self.assertIn("90", self.ask(c, "What is 20% of 450?")["reply"])
        self.assertIn("1,200", self.ask(c, "simple interest on 5000 at 8% for 3 years")["reply"])
        self.assertIn("2,100", self.ask(c, "compound interest on 10000 at 10% for 2 years")["reply"])
        self.assertIn("30", self.ask(c, "average of 10, 20, 30, 40, 50")["reply"])
        self.assertIn("36", self.ask(c, "LCM of 12 and 18")["reply"])
        self.assertIn("12", self.ask(c, "HCF of 24 and 36")["reply"])
        self.assertIn("20 m/s", self.ask(c, "convert 72 km/h to m/s")["reply"])
        self.assertIn("25%", self.ask(c, "cp 400 sp 500")["reply"])
        self.assertIn("6 days", self.ask(c, "A can do a work in 10 days and B in 15 days. Together how many days?")["reply"])
        self.assertIn("42", self.ask(c, "square root of 1764")["reply"])
        self.assertIn("is a prime", self.ask(c, "is 53 prime")["reply"])
        self.assertIn("14", self.ask(c, "2 + 3 * 4")["reply"])
        self.assertIn("1,024", self.ask(c, "2^10")["reply"])
        self.assertIn("not prime", self.ask(c, "is 51 a prime number")["reply"])

    def test_41_assistant_safe_against_code_injection(self):
        c = self._new_user("ai2@example.com")
        for evil in ["__import__('os').system('echo hacked')", "9**9**9**9", "open('/etc/passwd')", "1/0"]:
            reply = self.ask(c, evil)["reply"]
            self.assertNotIn("hacked", reply)
            self.assertNotIn("root:", reply)

    def test_42_assistant_notes_questions_and_lookup(self):
        c = self._new_user("ai3@example.com")
        self.assertIn("Compound Interest", self.ask(c, "formula for compound interest")["reply"])
        self.assertIn("Exam strategy", self.ask(c, "time management tips")["reply"])
        self.assertIn("Babur", self.ask(c, "Who founded the Mughal empire?")["reply"])
        self.assertIn("Canberra", self.ask(c, "capital of Australia")["reply"])
        self.assertIn("Brain Master", self.ask(c, "hello")["reply"])
        self.assertIn("Brain Master", self.ask(c, "")["reply"])
        out = self.ask(c, "quiz me on History")
        self.assertEqual(out["question"]["subject"], "History")
        self.assertNotIn("correct", out["question"])

    def test_43_assistant_question_check_and_generator(self):
        c = self._new_user("ai4@example.com")
        out = self.ask(c, "quiz me on Reasoning")
        token = out["question"]["token"]
        with brain.app.app_context():
            truth = brain.get_db().execute("SELECT correct FROM questions WHERE id = ?", (int(token.split(":")[1]),)).fetchone()["correct"]
        right = self.post("/api/assistant/check", {"token": token, "selected": truth}, c).get_json()
        wrong = self.post("/api/assistant/check", {"token": token, "selected": (truth + 1) % 4}, c).get_json()
        self.assertTrue(right["correct"])
        self.assertFalse(wrong["correct"])
        self.assertTrue(wrong["explanation"])
        self.assertEqual(self.post("/api/assistant/check", {"token": "x:1", "selected": 0}, c).status_code, 400)
        self.assertEqual(self.post("/api/assistant/check", {"token": "b:999999", "selected": 0}, c).status_code, 404)
        # generated questions: the stated answer must always be among the options and unique
        for _ in range(60):
            gen = self.ask(c, "generate an aptitude question")["question"]
            self.assertTrue(gen["token"].startswith("g:"))
            self.assertEqual(len(set(gen["options"])), 4, gen)
            res = None
            for i in range(4):
                res = self.post("/api/assistant/check", {"token": gen["token"], "selected": i}, c).get_json()
                if res["correct"]:
                    break
            self.assertTrue(res["correct"], gen)
        self.assertEqual(brain.app.test_client().post("/api/assistant", json={"message": "hi"}).status_code, 401)

    def test_44_generated_questions_are_mathematically_correct(self):
        """Re-derive the answer of every generator type independently."""
        import re
        c = self._new_user("ai5@example.com")
        seen = set()
        for _ in range(400):
            gen = self.ask(c, "generate an aptitude question")["question"]
            q = gen["question"]
            chk = self.post("/api/assistant/check", {"token": gen["token"], "selected": 0}, c).get_json()
            ans = chk["correct_answer"].replace("Rs ", "").replace(" km", "").replace(",", "")
            ans = float(ans)
            if q.startswith("What is") and "% of" in q:
                m = re.search(r"What is (\d+)% of (\d+)", q)
                self.assertAlmostEqual(ans, int(m.group(1)) * int(m.group(2)) / 100, places=3, msg=q)
                seen.add("pct")
            elif q.startswith("Find the simple interest"):
                m = re.search(r"Rs ([\d,]+) at (\d+)% per annum for (\d+)", q)
                p, r, t = int(m.group(1).replace(",", "")), int(m.group(2)), int(m.group(3))
                self.assertEqual(ans, p * r * t / 100, q)
                seen.add("si")
            elif q.startswith("Find the average"):
                nums = [int(x) for x in re.findall(r"\d+", q)]
                self.assertEqual(ans, sum(nums) / len(nums), q)
                seen.add("avg")
            elif q.startswith("A vehicle"):
                m = re.search(r"at (\d+) km/h for (\d+) hours", q)
                self.assertEqual(ans, int(m.group(1)) * int(m.group(2)), q)
                seen.add("speed")
            elif q.startswith("Divide"):
                m = re.search(r"Rs ([\d,]+) in the ratio (\d+):(\d+)", q)
                total, a, b = int(m.group(1).replace(",", "")), int(m.group(2)), int(m.group(3))
                self.assertEqual(ans, max(a, b) * total / (a + b), q)
                seen.add("ratio")
            elif q.startswith("A shopkeeper"):
                m = re.search(r"Rs ([\d,]+) and sells it at a profit of (\d+)%", q)
                cp, p = int(m.group(1).replace(",", "")), int(m.group(2))
                self.assertEqual(ans, cp * (100 + p) / 100, q)
                seen.add("profit")
            elif q.startswith("Find the next number"):
                nums = [int(x) for x in re.findall(r"\d+", q)]
                if nums[1] - nums[0] == nums[2] - nums[1]:
                    self.assertEqual(ans, nums[-1] + (nums[1] - nums[0]), q)
                else:
                    self.assertEqual(ans, nums[-1] * (nums[1] // nums[0]), q)
                seen.add("series")
            else:
                self.fail("unknown generated question: " + q)
        self.assertEqual(len(seen), 7, seen)


if __name__ == "__main__":
    unittest.main(verbosity=2)
