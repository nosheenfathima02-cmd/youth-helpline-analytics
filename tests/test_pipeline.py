import unittest
from helpline import pipeline as P

ROW = ("contact_id", "youth_id", "channel", "started_at_utc", "wait_seconds", "duration_min", "province", "language",
       "age_band", "topic", "outcome")


class Pipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spark = P.spark_session()
        cls.spark.sparkContext.setLogLevel("ERROR")
        rows = [
            ("C1", "Y1", "text", "2026-03-31T23:50:00Z", 100, 3.0, "Ontario", "en", "14-17", "School", "disconnected"),
            ("C2", "Y1", "text", "2026-04-01T00:05:00Z", 50, 30.0, "ON", "en", "14-17", "School", "completed"),   # reconnect 15 min later
            ("C3", "Y1", "chat", "2026-04-01T02:00:00Z", 400, 20.0, "ON", "en", "14-17", "Family", "completed"),  # new conversation
            ("C3", "Y1", "chat", "2026-04-01T02:00:00Z", 400, 20.0, "ON", "en", "14-17", "Family", "completed"),  # duplicate export
            ("T1", "TEST-STAFF", "phone", "2026-04-02T15:00:00Z", 10, 5.0, "", "en", "Unknown", "Other", "completed"),
            ("C4", "Y2", "phone", "2026-04-02T15:00:00Z", 30, 12.0, "", "fr", "18-24", "Grief", "completed"),
        ]
        cls.clean, cls.dq = P.silver(cls.spark.createDataFrame(rows, ROW))
        cls.conv = P.conversations(cls.clean)

    @classmethod
    def tearDownClass(cls):
        cls.spark.stop()

    def test_cleaning(self):
        self.assertEqual(self.dq["duplicates_removed"], 1)
        self.assertEqual(self.dq["test_contacts_removed"], 1)
        self.assertEqual(self.dq["province_unknown"], 1)
        self.assertEqual({r.province for r in self.clean.collect()}, {"ON", "Unknown"})

    def test_reconnections_become_one_conversation(self):
        self.assertEqual(self.clean.count(), 4)
        self.assertEqual(self.conv.count(), 3)
        first = [r for r in self.conv.collect() if r.contacts == 2][0]
        self.assertEqual(first.final_outcome, "completed")      # outcome of the last contact
        self.assertEqual(first.first_wait_seconds, 100)          # wait of the first contact

    def test_local_time_month(self):
        # 2026-03-31 23:50 UTC is 19:50 on March 31 in Toronto; 2026-04-01 02:00 UTC is still March 31 local
        months = {r.conversation_id: r.month for r in self.conv.collect()}
        self.assertEqual(sorted(months.values()), ["2026-03", "2026-03", "2026-04"])

    def test_answer_target_and_suppression(self):
        k = P.monthly_kpis(self.conv).collect()
        march = [r for r in k if r.month == "2026-03"][0]
        self.assertEqual(march.conversations, 2)
        self.assertEqual(march.pct_answered_5min, 50.0)        # 100 s yes, 400 s no
        sup = P.suppress_small_cells(self.conv.groupBy("month").count(), ["count"]).collect()
        self.assertTrue(all(r["count"] is None for r in sup))   # every count here is under 10


if __name__ == "__main__":
    unittest.main()
