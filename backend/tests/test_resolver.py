import sys
import os
import unittest
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.tools.resolver import resolve

class TestResolver(unittest.TestCase):
    def test_step1_status_filter(self):
        chunks = [
            {"text": "A", "metadata": {"status": "deprecated"}},
            {"text": "B", "metadata": {"doc_type": "ops_guide"}},
            {"text": "C", "metadata": {"status": "current", "doc_type": "policy"}}
        ]
        res = resolve(chunks, "ACCT-001")
        self.assertEqual(res["confidence"], "confident")
        self.assertEqual(len(res["chunks"]), 1)
        self.assertEqual(res["chunks"][0], "C")

    def test_step2_temporal_filter(self):
        chunks = [
            {"text": "A", "metadata": {"effective_date": "2027-01-01"}},
            {"text": "B", "metadata": {"effective_date": "2026-01-01"}}
        ]
        res = resolve(chunks, "ACCT-001")
        self.assertEqual(len(res["chunks"]), 1)
        self.assertEqual(res["chunks"][0], "B")

    def test_step3_account_override(self):
        chunks = [
            {"text": "Northstar_fee", "metadata": {"account_id": "ACCT-001", "topic_tags": "cancellation_fee", "doc_id": "05", "source_priority": 1}},
            {"text": "Generic_fee", "metadata": {"account_id": "", "topic_tags": "cancellation_fee, cancellation", "doc_id": "03", "source_priority": 2}}
        ]
        res = resolve(chunks, "ACCT-001")
        self.assertEqual(res["confidence"], "confident")
        self.assertEqual(len(res["chunks"]), 1)
        self.assertEqual(res["chunks"][0], "Northstar_fee")
        
        # Test generic fallback for different account
        chunks2 = [
            {"text": "Northstar_fee", "metadata": {"account_id": "ACCT-001", "topic_tags": "cancellation_fee", "doc_id": "05", "source_priority": 1}},
            {"text": "Generic_fee", "metadata": {"account_id": "", "topic_tags": "cancellation_fee, cancellation", "doc_id": "03", "source_priority": 2}}
        ]
        res2 = resolve(chunks2, "ACCT-002")
        self.assertEqual(res2["confidence"], "confident")
        self.assertEqual(len(res2["chunks"]), 1)
        self.assertEqual(res2["chunks"][0], "Generic_fee")

    def test_step4_conflict_detection(self):
        chunks = [
            {"text": "Generic_fee_1", "metadata": {"account_id": "", "topic_tags": "cancellation_fee", "doc_id": "01", "source_priority": 2}},
            {"text": "Generic_fee_2", "metadata": {"account_id": "", "topic_tags": "cancellation_fee", "doc_id": "03", "source_priority": 2}}
        ]
        res = resolve(chunks, "ACCT-001")
        self.assertEqual(res["confidence"], "uncertain")
        self.assertEqual(res["reason"], "conflicting general policies found on same topic")
        self.assertEqual(len(res["chunks"]), 0)
        
    def test_supersede(self):
        chunks = [
            {"text": "Old", "metadata": {"doc_id": "old_doc", "effective_date": "2025-01-01"}},
            {"text": "New", "metadata": {"doc_id": "new_doc", "effective_date": "2026-01-01", "supersedes": "old_doc"}}
        ]
        res = resolve(chunks, "ACCT-001")
        self.assertEqual(res["confidence"], "confident")
        self.assertEqual(len(res["chunks"]), 1)
        self.assertEqual(res["chunks"][0], "New")

if __name__ == '__main__':
    unittest.main()
