import json
import tempfile
import unittest
from pathlib import Path

from turns import collect


def record(i, total):
    def count(n):
        return {
            "input_tokens": 10 * n,
            "cached_input_tokens": 7 * n,
            "output_tokens": n,
            "total_tokens": 11 * n,
        }

    return {
        "type": "token_usage_record",
        "payload": {
            "turn_id": "t",
            "response_id": i,
            "usage": count(1),
            "turn_token_usage": count(total),
        },
    }


done = {"type": "event_msg", "payload": {"type": "task_complete", "turn_id": "t"}}


class Accounting(unittest.TestCase):
    def parse(self, *records):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "log"
            p.write_text("\n".join(map(json.dumps, records)))
            return collect([p])

    def test_original_and_duplicate(self):
        rows, issues = self.parse(record("a", 1), record("a", 1), record("b", 2), done)
        self.assertEqual(issues["duplicates"], 1)
        self.assertEqual(rows[0][1], 2)
        self.assertEqual(rows[0][3]["input_tokens"], 20)
        self.assertEqual(rows[0][3]["cached_input_tokens"], 14)
        self.assertEqual(rows[0][3]["total_tokens"], 22)

    def test_missing_conflicting_and_active(self):
        for items in [
            (record("a", 1),),
            (record("a", 2), done),
            (record("a", 1), record("a", 2), done),
            (done,),
        ]:
            rows, issues = self.parse(*items)
            self.assertFalse(rows)
            self.assertEqual(issues["incomplete_or_unverified"], 1)
