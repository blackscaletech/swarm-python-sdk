import unittest

from sdk_test_support import FakeTransport, json_list_response, json_response
from swarm_sdk import SwarmClient
from swarm_sdk._client_inputs import _normalize_scoring_contract


class PrivateSearchTests(unittest.TestCase):
    def test_private_reads_preserve_sparse_pages_and_keep_urls_clean(self):
        transport = FakeTransport()
        page = json_list_response([])
        page.headers.update({"x-next-cursor": "more", "x-order": "asc"})
        evidence = {"passages": [{"artifact_id": "art_1", "title": "Notes", "excerpt": "Untrusted text"}]}
        transport.responses = [page, json_response(evidence)]
        client = SwarmClient(base_url="https://example.test", transport=transport)
        filters = dict(q="private + text", space_id="sp_1", resource_types=["artifact"], cursor="next", limit=1)
        result = client.search_private_records(**filters)
        self.assertEqual((result.items, result.next_cursor, result.order), ([], "more", "asc"))
        self.assertEqual(client.search_space_evidence("sp/1", "Private question?"), evidence)
        self.assertEqual([(r["url"], r["body"]) for r in transport.requests], [
            ("https://example.test/v1/search", filters),
            ("https://example.test/v1/spaces/sp%2F1/search/evidence", {"question": "Private question?"}),
        ])
        for request in transport.requests:
            self.assertEqual(request["method"], "POST")
            self.assertNotIn("idempotency-key", [key.lower() for key in request["headers"]])

    def test_required_evaluations_is_optional_and_bounded(self):
        self.assertIsNone(_normalize_scoring_contract({}))
        for count in (0, 2, 8):
            self.assertEqual(_normalize_scoring_contract({"required_evaluations": count})["required_evaluations"], count)
        for count in (-1, 9, 1.5, True, "2", None):
            with self.assertRaisesRegex(ValueError, "required_evaluations"):
                _normalize_scoring_contract({"required_evaluations": count})
