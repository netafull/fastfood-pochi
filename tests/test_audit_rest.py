"""コード監査(2026-11-28)の残り指摘(#4〜#13)の回帰テスト。"""

from __future__ import annotations

import contextlib
import io
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import crawl  # noqa: E402
import generate_site as g  # noqa: E402
import helpers  # noqa: E402
import pdf_nutrition as pn  # noqa: E402
import pdf_update as pu  # noqa: E402


def row(name, ok=True):
    return {"name": name, "size": "", "ok": ok, "ambiguous": False, "block": "b", "kcal": 100, "protein_g": 1.0,
            "fat_g": 1.0, "carbs_g": 1.0, "salt_g": 0.1, "marks": []}


def run_apply(names_ok):
    products = [{"product_id": n, "name": n, "nutrition": None} for n, _ in names_ok]
    rows = [row(n, ok) for n, ok in names_ok]
    report = {"aborted": None, "matched": 0}
    with contextlib.redirect_stderr(io.StringIO()):
        pu._apply_nutrition(products, rows, {"version": "v1"}, "note", {}, report, None)
    return products, report


class UpdateChainTests(unittest.TestCase):
    def test_unknown_chain_is_refused(self):  # #4
        with self.assertRaises(ValueError):
            pu.update_chain("nosuchchain", [], object(), {}, {}, {}, {}, "2026-11-29", "now",
                            extract=lambda *a, **k: [])


class AbortThresholdTests(unittest.TestCase):
    def test_single_bad_in_small_match_does_not_abort(self):  # #7
        products, report = run_apply([("a", False)])
        self.assertIsNone(report["aborted"])
        self.assertIsNone(products[0]["nutrition"])
        products, report = run_apply([("a", False), ("b", True)])
        self.assertIsNone(report["aborted"])
        self.assertIsNotNone(products[1]["nutrition"])

    def test_two_bad_and_half_aborts(self):  # #7
        products, report = run_apply([("a", False), ("b", False), ("c", True)])
        self.assertIsNotNone(report["aborted"])
        self.assertIsNone(products[2]["nutrition"])

    def test_two_bad_but_minority_does_not_abort(self):  # #7
        _, report = run_apply([("a", False), ("b", False), ("c", True), ("d", True), ("e", True)])
        self.assertIsNone(report["aborted"])


class SearchJsTests(unittest.TestCase):
    def test_results_are_escaped(self):  # #5
        js = g.SEARCH_JS
        for field in ("it.c", "it.cn", "it.n", "it.d"):
            self.assertNotIn(f"' + {field} +", js)
            self.assertNotIn(f"' + ({field} ||", js)
        self.assertIn("esc(it.n)", js)
        self.assertIn("esc(safeUrl(it.u))", js)
        self.assertIn("&#39;", js)


class ZetteriaProblemsTests(unittest.TestCase):
    def test_problems_block_the_version(self):  # #6
        parsed = {"pages_table": 1, "rows": [row("a")] * 3, "updated": "2026-11-18",
                  "problems": ["p1: 商品名に結びつかない行があります(サイズ=S)"]}
        self.assertIn("対応に異常", pn.validate_source("zetteria_nutrition", parsed, min_rows=3))
        parsed["problems"] = []
        self.assertIsNone(pn.validate_source("zetteria_nutrition", parsed, min_rows=3))


class RenameTests(unittest.TestCase):
    def test_rename_clears_pdf_data(self):  # #8
        p = {"name": "旧", "nutrition": {"kcal": 1}, "nutrition_variants": [1], "nutrition_source": {"v": 1},
             "nutrition_note": "n", "allergens": {"contains": []}, "allergens_conditional": {}, "pdf_tried": "x",
             "nutrition_pdf_url": "u"}
        crawl.rename_clears_pdf_data(p, "旧")
        self.assertEqual(p["nutrition"], {"kcal": 1})   # 同じ名前なら何もしない
        crawl.rename_clears_pdf_data(p, "新")
        self.assertIsNone(p["nutrition"])
        self.assertIsNone(p["allergens"])
        self.assertNotIn("nutrition_source", p)
        self.assertNotIn("pdf_tried", p)
        self.assertEqual(p["nutrition_pdf_url"], "u")


class MainPdfStepTests(unittest.TestCase):
    def test_pdf_step_exception_does_not_stop_main(self):  # #11
        def fake_crawl(getter, pending, stats):
            stats["yoshinoya"] = crawl.new_stats()

        with helpers.TempData() as base:
            with mock.patch.dict(crawl.CRAWLERS, {"yoshinoya": fake_crawl}), \
                    mock.patch.object(crawl, "run_pdf_step", side_effect=OSError("disk full")), \
                    contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
                rc = crawl.main(["yoshinoya"])
            self.assertEqual(rc, 0)
            self.assertTrue((base / "pending.json").exists())
            self.assertTrue(crawl.RUN_SUMMARY.exists())


class ProductPathTests(unittest.TestCase):
    def test_validation(self):  # #12
        for ok in ("abc-1_2.x", "6900", "hot_latte"):
            crawl.product_path("c", ok)
        for bad in ("../x", "a/b", "..", "a..b", "", "a b", "a\\b"):
            with self.assertRaises(ValueError, msg=bad):
                crawl.product_path("c", bad)


class CorruptJsonTests(unittest.TestCase):
    def test_corrupt_product_is_kept(self):  # #13
        with helpers.TempData():
            crawl.save_product("c", {"product_id": "p1", "name": "ok"})
            crawl.save_product("c", {"product_id": "p2", "name": "ok2"})
            path = crawl.product_path("c", "p1")
            path.write_text("{broken", encoding="utf-8")
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertIsNone(crawl.load_product("c", "p1"))
                crawl.save_product("c", {"product_id": "p1", "name": "new"})
                names = [p["name"] for p in crawl.load_chain_products("c")]
            self.assertEqual(path.read_text(encoding="utf-8"), "{broken")
            self.assertEqual(names, ["ok2"])
            self.assertIn("[warn]", err.getvalue())
            crawl.CORRUPT_PRODUCTS.discard(path)

    def test_load_json_warns_and_returns_default(self):  # #13
        with helpers.TempData() as base:
            f = base / "x.json"
            f.write_text("{", encoding="utf-8")
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertEqual(crawl.load_json(f, {"d": 1}), {"d": 1})
            self.assertIn("[warn]", err.getvalue())
            self.assertEqual(crawl.load_json(base / "none.json", 5), 5)


if __name__ == "__main__":
    unittest.main()
