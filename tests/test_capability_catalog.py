import unittest

from genesis_foundation.capability_catalog import (
    DOMAINS,
    MAX_PAGE_SIZE,
    PATTERNS,
    PRIMITIVES,
    TOTAL_CAPABILITIES,
    CapabilityCatalog,
)


class CapabilityCatalogTests(unittest.TestCase):
    def setUp(self):
        self.catalog = CapabilityCatalog()

    def test_dimensions_produce_exactly_18000_compositions(self):
        self.assertEqual(len(DOMAINS), 30)
        self.assertEqual(len(PRIMITIVES), 20)
        self.assertEqual(len(PATTERNS), 30)
        self.assertEqual(TOTAL_CAPABILITIES, 18_000)
        self.assertEqual(self.catalog.count(), 18_000)

    def test_ids_are_unique_and_stable(self):
        ids = [item.capability_id for item in self.catalog.iter_all()]
        self.assertEqual(len(ids), 18_000)
        self.assertEqual(len(set(ids)), 18_000)
        self.assertEqual(ids[0], "D01-C01-E01")
        self.assertEqual(ids[-1], "D30-C20-E30")

    def test_get_returns_requested_composition(self):
        item = self.catalog.get("D14-C12-E07")
        self.assertEqual(item.domain.label, "Android navigation")
        self.assertEqual(item.primitive.label, "Execute an approved action")
        self.assertEqual(item.pattern.label, "User-confirmed")
        self.assertEqual(item.implementation_status, "backlog")

    def test_unknown_or_malformed_ids_are_rejected(self):
        for value in ("", "D1-C1-E1", "D31-C01-E01", "D01-C21-E01", "D01-C01-E31"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.catalog.get(value)

    def test_page_is_bounded_and_reports_more(self):
        page = self.catalog.page(offset=100, limit=50)
        self.assertEqual(page["total"], 18_000)
        self.assertEqual(page["returned"], 50)
        self.assertTrue(page["has_more"])
        self.assertEqual(page["entries"][0]["capability_id"], "D01-C04-E11")

    def test_last_page_is_not_overrun(self):
        page = self.catalog.page(offset=17_990, limit=100)
        self.assertEqual(page["returned"], 10)
        self.assertFalse(page["has_more"])

    def test_domain_filter_returns_600_compositions(self):
        self.assertEqual(self.catalog.count(domain_id="D01"), 600)
        page = self.catalog.page(domain_id="D01", limit=MAX_PAGE_SIZE)
        self.assertEqual(page["total"], 600)
        self.assertTrue(all(
            entry["domain"]["term_id"] == "D01" for entry in page["entries"]
        ))

    def test_primitive_and_pattern_filters_compose(self):
        self.assertEqual(
            self.catalog.count(primitive_id="C01", pattern_id="E01"), 30
        )
        self.assertEqual(
            self.catalog.count(
                domain_id="D01", primitive_id="C01", pattern_id="E01"
            ),
            1,
        )

    def test_invalid_filters_are_rejected(self):
        with self.assertRaises(ValueError):
            self.catalog.count(domain_id="D99")
        with self.assertRaises(ValueError):
            self.catalog.page(primitive_id="C00")

    def test_page_arguments_are_validated(self):
        for offset, limit in ((-1, 10), (True, 10), (0, 0), (0, MAX_PAGE_SIZE + 1), (0, False)):
            with self.subTest(offset=offset, limit=limit), self.assertRaises(ValueError):
                self.catalog.page(offset=offset, limit=limit)

    def test_manifest_marks_items_as_backlog_not_live_features(self):
        manifest = self.catalog.manifest()
        self.assertEqual(manifest["total_capabilities"], 18_000)
        self.assertEqual(manifest["domain_count"], 30)
        self.assertIn("not implemented", manifest["status_semantics"]["backlog"])


if __name__ == "__main__":
    unittest.main()
