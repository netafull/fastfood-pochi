import json
import re
import tempfile
import unittest
from pathlib import Path

import helpers  # noqa: F401
import generate_site as g


def item(**kw):
    base = {
        "chain": "mcdonalds", "product_id": "9001", "name": "テストバーガー", "category": "バーガー",
        "price": 460, "price_note": "税込。「~」は最低価格表記", "launch_date": "2026-09-02",
        "planned_end_text": "2026-10-21（モバイルオーダー受付期間の終了日）",
        "description": "テストの説明文です。",
        "nutrition": {"kcal": 401.0, "protein_g": 21.0, "fat_g": 22.3, "carbs_g": 28.5, "sugar_g": 5.0,
                      "fiber_g": None, "salt_g": 1.8, "other": {"飽和脂肪酸": "6.54g"}},
        "allergens": {"contains": ["卵", "乳"], "partial": []},
        "origin": [{"name": "バンズ", "origin": "主要原料：小麦粉／アメリカ"}],
        "limited_kind": "期間限定", "official_url": "https://www.mcdonalds.co.jp/products/9001/",
        "first_seen_at": "2026-10-07T07:00:00+09:00", "last_seen_at": "2026-10-07",
        "status": "on_sale", "ended_observed_at": None,
        "price_history": [{"date": "2026-10-07", "price": 460}], "image": None,
    }
    base.update(kw)
    return base


class TestSeo(unittest.TestCase):
    def test_title_with_kcal(self):
        self.assertEqual(g.seo_title(item()), "マクドナルド「テストバーガー」のカロリー・価格・栄養成分")

    def test_title_without_nutrition(self):
        self.assertEqual(g.seo_title(item(nutrition=None, chain="mos", name="新作")),
                         "モスバーガー「新作」の価格・販売期間")

    def test_description_has_chain_kcal_price(self):
        d = g.seo_description(item())
        self.assertIn("マクドナルド", d)
        self.assertIn("401kcal", d)
        self.assertIn("460円", d)
        self.assertLessEqual(len(d), 200)

    def test_page_title_has_site_name(self):
        h = g.render_item_page(item())
        self.assertIn("<title>マクドナルド「テストバーガー」のカロリー・価格・栄養成分｜ファストフードポチ</title>", h)


class TestPeriod(unittest.TestCase):
    def test_on_sale(self):
        self.assertEqual(g.period_text(item()), "2026-09-02〜 販売中")
        self.assertIn("終了予定", g.period_text(item(), detailed=True))

    def test_ended(self):
        it = item(status="ended", ended_observed_at="2026-10-21")
        self.assertEqual(g.period_text(it), "2026-09-02〜2026-10-21")
        self.assertIn("消えたことを確認した日", g.period_text(it, detailed=True))

    def test_unknown_launch(self):
        self.assertIn("記録開始日", g.period_text(item(launch_date=None)))


class TestEndDateNotAnnounced(unittest.TestCase):
    """「いつまで」行(2026-12-04のオーナー決定)。
    販売中の期間限定で、終了情報が無い商品の事実表に独立した行として立つ。
    販売期間の文には付け足さない。"""

    def test_limited_without_end_info(self):
        it = item(planned_end_text=None)
        self.assertEqual(g.end_date_note(it), "公式発表が見当たりません")
        # 販売期間の文には付け足さない(detailed でも従来どおり)
        self.assertEqual(g.period_text(it, detailed=True), "2026-09-02〜 販売中")
        self.assertEqual(g.period_text(it), "2026-09-02〜 販売中")

    def test_sukiya_wording(self):
        # すき家はプレスリリースPDFに販売期間の発表がある(巡回は未取得)ので文言を変える
        it = item(chain="sukiya", planned_end_text=None)
        self.assertEqual(g.end_date_note(it), "公式サイトでご確認ください")

    def test_limited_with_planned_end_text(self):
        self.assertIsNone(g.end_date_note(item()))
        h = g.period_text(item(), detailed=True)
        self.assertIn("終了予定", h)

    def test_official_end_date_without_text(self):
        it = item(chain="burgerking", planned_end_text=None, official_end_date="2027-01-31")
        self.assertIsNone(g.end_date_note(it))
        h = g.period_text(it, detailed=True)
        self.assertIn("終了予定：2027-01-31（公式イベントの終了日）", h)

    def test_new_menu_not_targeted(self):
        it = item(planned_end_text=None, limited_kind="新メニュー")
        self.assertIsNone(g.end_date_note(it))

    def test_regular_not_targeted(self):
        it = item(planned_end_text=None, limited_kind="定番", is_regular=True)
        self.assertIsNone(g.end_date_note(it))

    def test_matsuya_family_not_targeted(self):
        # 松屋フーズ系は公式に期間限定の表示が無いので、種別が付いていても対象にしない
        it = item(chain="matsuya", planned_end_text=None, limited_kind="期間限定")
        self.assertIsNone(g.end_date_note(it))

    def test_ended_not_targeted(self):
        it = item(planned_end_text=None, status="ended", ended_observed_at="2026-10-21")
        self.assertIsNone(g.end_date_note(it))

    def test_mos_composite_kinds(self):
        self.assertTrue(g.is_time_limited(item(chain="mos", limited_kind="数量限定")))
        self.assertTrue(g.is_time_limited(item(chain="mos", limited_kind="期間限定・店舗限定")))
        self.assertTrue(g.is_time_limited(item(chain="mos", limited_kind="限定メニュー")))
        self.assertFalse(g.is_time_limited(item(chain="mos", limited_kind="店舗限定")))
        self.assertFalse(g.is_time_limited(item(chain="mos", limited_kind="定番")))

    def test_item_page_shows_row(self):
        h = g.render_item_page(item(planned_end_text=None))
        self.assertIn("<tr><th>いつまで</th><td>公式発表が見当たりません</td></tr>", h)
        # 販売期間の行には付け足されていない
        self.assertNotIn("（いつまで：", h)

    def test_item_page_sukiya_row(self):
        h = g.render_item_page(item(chain="sukiya", planned_end_text=None))
        self.assertIn("<tr><th>いつまで</th><td>公式サイトでご確認ください</td></tr>", h)
        self.assertNotIn("公式発表が見当たりません", h)

    def test_item_page_no_row_when_not_targeted(self):
        h = g.render_item_page(item(planned_end_text=None, limited_kind="新メニュー"))
        self.assertNotIn("<th>いつまで</th>", h)
        h2 = g.render_item_page(item())
        self.assertNotIn("<th>いつまで</th>", h2)


class TestItemPage(unittest.TestCase):
    def test_quote_block(self):
        h = g.render_item_page(item())
        self.assertIn('<blockquote cite="https://www.mcdonalds.co.jp/products/9001/">テストの説明文です。</blockquote>', h)
        self.assertIn("出典：マクドナルド公式サイト（2026年10月7日時点）", h)
        self.assertIn("現在は公式ページが削除されている場合があります", h)

    def test_facts_table_and_block_order(self):
        h = g.render_item_page(item(category="バーガー"))
        self.assertIn("<table class='facts'>", h)
        self.assertIn("<th>販売期間</th>", h)
        self.assertIn("<th>カテゴリ</th><td>バーガー</td>", h)
        self.assertNotIn("<strong>販売期間：</strong>", h)
        self.assertLess(h.index("table class='facts'"), h.index("<blockquote"))
        self.assertLess(h.index("<blockquote"), h.index("<p class=\"source\">"))
        self.assertLess(h.index("<p class=\"source\">"), h.index("<h2>栄養成分"))

    def test_source_line_without_description(self):
        h = g.render_item_page(item(description=None))
        self.assertNotIn("<blockquote", h)
        self.assertIn("出典：マクドナルド公式サイト（2026年10月7日時点）", h)
        self.assertIn("公式ページを見る", h)
        self.assertNotIn("取得時点）", h)
        self.assertNotIn("<p class=\"warn\">", h)

    def test_notes_under_hosoku_heading(self):
        h = g.render_item_page(item(chain="matsuya"))
        self.assertIn("<h2>補足</h2>", h)
        self.assertGreater(h.index("<h2>補足</h2>"), h.index("<h2>栄養成分"))
        self.assertGreater(h.index("「期間限定」の表示も販売期間も載せていません"), h.index("<h2>補足</h2>"))
        self.assertNotIn("<h2>補足</h2>", g.render_item_page(item()))

    def test_regular_item_has_source_line(self):
        h = g.render_item_page(item(description=None, limited_kind=None, is_regular=True))
        self.assertIn("出典：マクドナルド公式サイト（", h)

    def test_nutrition_inline_for_few_other(self):
        h = g.render_item_page(item())
        self.assertIn("401kcal", h)
        self.assertIn("飽和脂肪酸", h)
        self.assertNotIn("<details><summary>そのほかの栄養成分", h)

    def test_nutrition_details_for_many_other(self):
        other = {f"項目{i}": f"{i}mg" for i in range(10)}
        h = g.render_item_page(item(chain="mos", nutrition={"kcal": 520.0, "other": other}))
        self.assertIn("そのほかの栄養成分（10項目）", h)

    def test_nutrition_multi_shows_other(self):
        # 複数形態の表でも主要項目以外の値 (大戸屋の糖質など) を形態ごとに並べる
        nut = {"kcal": 711.0, "protein_g": 16.5, "other": {"糖質": "99.1 g", "カルシウム": "133.5 mg"}}
        nut2 = {"kcal": 381.0, "protein_g": 10.5, "other": {"糖質": "29.1 g"}}
        variants = [{"label": "ご飯", "nutrition": nut}, {"label": "単品", "nutrition": nut2}]
        h = g.render_nutrition(item(nutrition=nut, nutrition_variants=variants))
        self.assertIn("class='multi'", h)
        self.assertIn("<th>糖質</th><td>99.1 g</td><td>29.1 g</td>", h)
        self.assertIn("<th>カルシウム</th><td>133.5 mg</td><td>－</td>", h)

    def test_nutrition_fiber_indent(self):
        # 炭水化物があるときは内訳として字下げし、無いときは字下げを落とす
        with_carbs = g.render_nutrition(item(nutrition={"kcal": 100.0, "carbs_g": 20.0, "fiber_g": 2.0}))
        self.assertIn("<th>　食物繊維</th>", with_carbs)
        without = g.render_nutrition(item(nutrition={"kcal": 100.0, "fiber_g": 2.0}))
        self.assertIn("<th>食物繊維</th>", without)
        self.assertNotIn("　食物繊維", without)

    def test_no_nutrition_note(self):
        h = g.render_item_page(item(nutrition=None, allergens=None, origin=None))
        self.assertIn("栄養成分は公式サイトに掲載がありませんでした", h)

    def test_price_history_only_when_changed(self):
        self.assertNotIn("価格の履歴", g.render_item_page(item()))
        hist = [{"date": "2026-10-07", "price": 460}, {"date": "2026-10-20", "price": 480}]
        h = g.render_item_page(item(price_history=hist, price=480))
        self.assertIn("価格の履歴", h)
        self.assertIn("2026-10-20〜", h)

    def test_no_image(self):
        h = g.render_item_page(item())
        for src in re.findall(r'<img[^>]*src="([^"]*)"', h):
            self.assertNotIn("mcdonalds.co.jp", src)  # 公式画像は表示しない
            self.assertNotIn("mos.jp", src)
            self.assertNotIn("product_images", src)

    def test_no_adsense_when_unset(self):
        # 本物のconfigに依存しない(GA4のIDを入れるとこのテストが落ちていた)。
        # 空にした状態を明示的に作って、何も出ないことを確かめる
        from unittest import mock
        with mock.patch.dict(g.CONFIG, {"adsense_client_id": "", "adsense_ad_slot": "",
                                         "ga_measurement_id": ""}):
            h = g.render_item_page(item())
        self.assertNotIn("adsbygoogle", h)
        self.assertNotIn("googletagmanager", h)

    def test_ga4_tag_present_when_set(self):
        from unittest import mock
        with mock.patch.dict(g.CONFIG, {"ga_measurement_id": "G-TEST123"}):
            h = g.render_item_page(item())
        self.assertIn("googletagmanager.com/gtag/js?id=G-TEST123", h)


class TestAdSlots(unittest.TestCase):
    """広告(AdSense)。ヘッダー下1枠＋カード一覧の中(JSが差し込む。最大ADS_MAX_PER_GRID枠)、商品ページは2枠(ヘッダー下＋本文中1枠)。"""

    def setUp(self):
        from unittest import mock
        p = mock.patch.dict(g.CONFIG, {"adsense_client_id": "ca-pub-1", "adsense_ad_slot": "2"})
        p.start()
        self.addCleanup(p.stop)
        self.items = [item(chain=c, product_id=f"{c}{i}") for c in ("mcdonalds", "mos", "matsuya") for i in range(3)]

    def pages(self):
        return {
            "grid": g.render_grid_page("週", "d", self.items, "https://x/"),
            "top": g.render_top(self.items),
            "item": g.render_item_page(self.items[0]),
        }

    def test_config_has_adsense_values(self):
        real = json.loads((Path(g.ROOT) / "config.json").read_text(encoding="utf-8"))
        self.assertTrue(real["adsense_client_id"].startswith("ca-pub-"))
        self.assertTrue(real["adsense_ad_slot"])

    def test_head_script_and_vignette_opt_out(self):
        for name, h in self.pages().items():
            self.assertIn("adsbygoogle.js?client=ca-pub-1", h.split("</head>")[0], name)
            self.assertNotIn("<a href", h, name)
            self.assertNotIn("<a class", h, name)

    def test_no_server_side_ad_inside_sortable_grid(self):
        for name, h in self.pages().items():
            for m in re.finditer(r'<div class="grid" data-sortable>(.*?)\n</div>\n', h, re.S):
                self.assertNotIn("ad-slot", m.group(1), name)
                self.assertNotIn("adsbygoogle", m.group(1), name)

    def test_grid_pages_have_ad_js_template_and_constants(self):
        for name in ("grid", "top"):
            h = self.pages()[name]
            self.assertIn("function syncAds()", h, name)
            self.assertIn(f"var AD_EVERY = {g.ADS_EVERY};", h, name)
            self.assertIn(f"var AD_MAX = {g.ADS_MAX_PER_GRID};", h, name)
            self.assertEqual(h.count('<template id="ad-template">'), 1, name)
            self.assertNotIn("__ADS_", h, name)
            self.assertGreater(h.rindex("syncAds();"), h.index("var AD_EVERY"), name)
            # ヘッダー下1枠 + 雛形1つ。実際の差し込み(最大3枠)はJS
            self.assertEqual(h.split("<body>")[1].count('<ins class="adsbygoogle"'), 2, name)
        self.assertEqual((g.ADS_EVERY, g.ADS_MAX_PER_GRID), (12, 3))

    def test_item_page_has_two_ads(self):
        # ヘッダー下(トップと同じ枠)＋本文中1枠(mid/bottom)。パンくずより上がヘッダー広告
        h = self.pages()["item"]
        body = h.split("<body>")[1]
        self.assertEqual(body.count('<ins class="adsbygoogle"'), 2)
        self.assertNotIn("<template", h)
        self.assertEqual(h.count("adsbygoogle || []).push"), 1)  # syncAdsの1回だけ(枠ごとのinline pushなし)
        head_ad = body.split("</header>")[1].split('<nav class="crumbs">')[0]
        self.assertEqual(head_ad.count('<ins class="adsbygoogle"'), 1)
        # ヘッダー広告の枠はトップページのヘッダー広告と同一マークアップ
        top_head = self.pages()["top"].split("</header>")[1].split("<main>")[0]
        self.assertEqual(re.search(r'<div class="ad-slot">.*?</div>', head_ad, re.S).group(0),
                         re.search(r'<div class="ad-slot">.*?</div>', top_head, re.S).group(0))
        h2 = g.render_item_page(item(nutrition=None, allergens=None, price_history=[]))
        self.assertEqual(h2.split("<body>")[1].count('<ins class="adsbygoogle"'), 2)

    def test_nothing_when_unset(self):
        from unittest import mock
        with mock.patch.dict(g.CONFIG, {"adsense_client_id": "", "adsense_ad_slot": ""}):
            for name, h in self.pages().items():
                self.assertNotIn("adsbygoogle", h.replace(g.CSS, ""), name)
                self.assertNotIn("function syncAds", h, name)
                self.assertNotIn("<template", h, name)
                self.assertNotIn('class="ad-slot"', h, name)
                self.assertNotIn("data-google-vignette", h, name)

    def test_one_side_unset_outputs_no_slot(self):
        from unittest import mock
        for key in ("adsense_client_id", "adsense_ad_slot"):
            with mock.patch.dict(g.CONFIG, {key: ""}):
                for name, h in self.pages().items():
                    self.assertNotIn('class="ad-slot"', h, name)

    def test_no_ads_on_empty_pages(self):
        self.assertNotIn('class="ad-slot"', g.render_grid_page("週", "d", [], "https://x/"))

    def test_scripts_are_valid_javascript(self):
        import os, shutil, subprocess, tempfile
        node = shutil.which("node") or "/opt/homebrew/opt/node@22/bin/node"
        if not os.path.exists(node):
            self.skipTest("node がない")
        for m in re.finditer(r"<script>(.*?)</script>", self.pages()["top"], re.S):
            with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
                f.write(m.group(1))
            try:
                r = subprocess.run([node, "--check", f.name], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
            finally:
                os.unlink(f.name)

    def _run_ad_plan(self, cases):
        import json, os, shutil, subprocess
        node = shutil.which("node") or "/opt/homebrew/opt/node@22/bin/node"
        if not os.path.exists(node):
            self.skipTest("node がない")
        script = (
            g.AD_PLAN_JS
            + "\nconsole.log(JSON.stringify(%s.map(function (c) { return computeAdPlan(c, %d, %d); })));"
            % (json.dumps(cases), g.ADS_EVERY, g.ADS_MAX_PER_GRID)
        )
        r = subprocess.run([node, "-e", script], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_compute_ad_plan(self):
        cases = [[0], [11], [12], [13], [30], [42, 65, 34, 11, 10],
                 [13, 13, 13, 13, 13], [212], [], [13, 5, 20]]
        got = self._run_ad_plan(cases)
        self.assertEqual(got[0], [[]])
        self.assertEqual(got[1], [[]])
        self.assertEqual(got[2], [[]])          # ちょうどAD_EVERY件は置かない
        self.assertEqual(got[3], [[12]])        # 13件: 末尾の1件手前
        self.assertEqual(got[4], [[12, 24]])    # 30件: 36は範囲外
        self.assertEqual(got[5], [[12], [12], [12], [], []])  # 置ける3社に1枠ずつ
        # 13件以上が5社: 等間隔に3社(0,1,3番目)を選び1枠ずつ
        self.assertEqual(got[6], [[12], [12], [], [12], []])
        self.assertEqual(got[7], [[12, 24, 36]])  # 単一グリッドは3枠
        self.assertEqual(got[8], [])
        self.assertEqual(got[9], [[12], [], [12]])
        for plan, counts in zip(got, cases):
            self.assertLessEqual(sum(len(p) for p in plan), g.ADS_MAX_PER_GRID)
            for p, n in zip(plan, counts):
                self.assertEqual(p, sorted(set(p)))
                for i in p:
                    self.assertTrue(0 < i < n)

    def test_place_ads_never_detaches_ad_slots(self):
        # 枠をDOMから外してよいのは「余った枠を捨てる」1か所だけ。並べ替えは.itemしか動かさない
        js = g.SORT_JS
        self.assertEqual(js.count("removeChild("), 1)
        self.assertIn("slots.pop()", js)
        self.assertNotIn("innerHTML", js)
        self.assertIn("el.classList.contains('ad-slot')", js)
        self.assertNotIn("__AD_PLAN__", js)
        self.assertIn("function computeAdPlan", js)


class TestTop(unittest.TestCase):
    def test_website_jsonld(self):
        h = g.render_top([item()])
        m = re.search(r'<script type="application/ld\+json">(.*?)</script>', h, re.S)
        ld = json.loads(m.group(1))
        self.assertEqual(ld["@type"], "WebSite")
        self.assertEqual(ld["name"], "ファストフードポチ")
        self.assertEqual(h.count("application/ld+json"), 1)

    def test_favicon_sizes(self):
        h = g.render_top([item()])
        self.assertIn('<link rel="icon" type="image/png" sizes="96x96" href="/assets/favicon.png">', h)

    def test_favicon_file_is_96px(self):
        import struct
        data = (Path(g.ROOT) / "docs/assets/favicon.png").read_bytes()
        w, h = struct.unpack(">II", data[16:24])
        self.assertEqual((w, h), (96, 96))

    def test_groups_by_chain_and_order(self):
        a = item(product_id="1", name="古い", launch_date="2026-09-01")
        b = item(product_id="2", name="新しい", launch_date="2026-10-01")
        c = item(chain="mos", product_id="3", name="モスの", launch_date="2026-09-15")
        h = g.render_top([a, b, c])
        self.assertLess(h.index("新しい"), h.index("古い"))
        self.assertLess(h.index('data-chain="mcdonalds"'), h.index('data-chain="mos"'))
        self.assertNotIn("社別", h)

    def test_sortable_grid_contains_only_cards(self):
        # 広告設定済みだと全<a>にdata-google-vignetteが付くので、外してから見る
        h = g.render_top([item(), item(product_id="2")]).replace(' data-google-vignette="false"', "")
        for m in re.finditer(r'<div class="grid" data-sortable>\n(.*?)\n</div>\n', h, re.S):
            inner = m.group(1)
            self.assertNotIn("ad-slot", inner)
            self.assertNotIn("<h", inner)
            # 直下の要素は <a class="item"> だけ
            self.assertEqual(len(re.findall(r'<a class="item"', inner)), 2)

    def test_status_filter_default_on_sale_and_ended_hidden_count(self):
        ended = item(product_id="2", status="ended", ended_observed_at="2026-10-06")
        h = g.render_top([item(), ended], today=__import__("datetime").date(2026, 10, 8))
        self.assertIn('<option value="on_sale" selected>', h)
        self.assertIn("販売中の限定メニュー (1件)", h)

    def test_old_ended_not_on_top(self):
        old = item(product_id="2", status="ended", ended_observed_at="2026-01-01", name="昔のメニュー")
        h = g.render_top([item(), old], today=__import__("datetime").date(2026, 10, 8))
        self.assertNotIn("昔のメニュー", h)

    def test_empty_site_has_no_empty_headings(self):
        h = g.render_top([])
        self.assertNotIn("<h3>", h)

    def test_about_mentions_fast_meshi_with_link(self):
        h = g.render_top([item()]).replace(' data-google-vignette="false"', "")
        # 2026-11-23の整理でaboutは目的の段落＋「ファスト飯」の一文だけにした（オーナー指示でファスト飯は残す）
        self.assertIn("ファスト飯", h)
        # 運営者の一文（「運営はブログ『ネタフル』のコグレです」）は2026-11-16にフッター・aboutから外した
        self.assertNotIn("運営はブログ", h)
        self.assertIn("非公式サイト", h)
        # 「ケンタッキーなど対象外」の1文は、aboutを短くするため2026-10-11に削除した


class TestArchive(unittest.TestCase):
    def test_empty_archive(self):
        h = g.render_archive_index([item()])
        self.assertIn("まだ販売が終わったメニューはありません", h)
        self.assertNotIn("/archive/2026", h)

    def test_months_grouped_by_start_month(self):
        e1 = item(product_id="1", status="ended", ended_observed_at="2026-10-01", launch_date="2026-09-02")
        e2 = item(product_id="2", status="ended", ended_observed_at="2026-10-02", launch_date="2026-09-20")
        e3 = item(product_id="3", status="ended", ended_observed_at="2026-10-03", launch_date="2026-08-18")
        h = g.render_archive_index([e1, e2, e3, item(product_id="4")])
        self.assertIn('/archive/2026-09/', h)
        self.assertIn('/archive/2026-08/', h)
        self.assertLess(h.index("2026-09"), h.index("2026-08"))
        self.assertIn("2026年9月に始まった限定メニュー<span class=\"n\">2件", h)

    def test_card_shows_period(self):
        e = item(status="ended", ended_observed_at="2026-10-21")
        self.assertIn("2026-09-02〜2026-10-21", g.render_card(e))
        self.assertIn('data-status="ended"', g.render_card(e))


class TestOutputs(unittest.TestCase):
    def test_robots(self):
        r = g.generate_robots()
        for bot in ["GPTBot", "CCBot", "Google-Extended", "Applebot-Extended", "anthropic-ai", "ClaudeBot",
                    "Bytespider", "meta-externalagent", "cohere-training-data-crawler", "Diffbot", "Omgilibot"]:
            self.assertIn(f"User-agent: {bot}", r)
        self.assertIn("User-agent: *\nAllow: /", r)
        self.assertNotIn("Googlebot", r)
        self.assertIn("Sitemap: https://fastfood.netaful.jp/sitemap.xml", r)

    def test_sitemap_and_no_rss(self):
        self.assertFalse(hasattr(g, "generate_rss"))
        self.assertNotIn("rss", g.render_top([item()]).lower())
        sm = g.generate_sitemap([item()], ["2026-09"])
        self.assertIn("https://fastfood.netaful.jp/items/mcdonalds-9001.html", sm)
        self.assertIn("https://fastfood.netaful.jp/archive/2026-09/", sm)

    def test_search_index(self):
        idx = g.build_search_index([item(status="ended")])
        self.assertEqual(idx[0]["s"], "ended")
        self.assertEqual(idx[0]["cn"], "マクドナルド")

    def test_main_generates_and_cleans(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            saved = (g.PRODUCTS, g.DOCS)
            g.PRODUCTS, g.DOCS = tmp / "products", tmp / "docs"
            try:
                (g.PRODUCTS / "mcdonalds").mkdir(parents=True)
                (g.PRODUCTS / "mcdonalds/9001.json").write_text(json.dumps(item()), encoding="utf-8")
                ended = item(product_id="9002", status="ended", ended_observed_at="2026-10-01")
                (g.PRODUCTS / "mcdonalds/9002.json").write_text(json.dumps(ended), encoding="utf-8")
                (g.DOCS / "items").mkdir(parents=True)
                (g.DOCS / "items/mcdonalds-old.html").write_text("x")
                (g.DOCS / "archive/2025-01").mkdir(parents=True)
                g.main()
                self.assertTrue((g.DOCS / "items/mcdonalds-9001.html").exists())
                self.assertFalse((g.DOCS / "items/mcdonalds-old.html").exists())  # 古いページは掃除
                self.assertFalse((g.DOCS / "archive/2025-01").exists())
                self.assertTrue((g.DOCS / "archive/2026-09/index.html").exists())
                self.assertEqual((g.DOCS / "CNAME").read_text().strip(), "fastfood.netaful.jp")
                self.assertTrue((g.DOCS / ".nojekyll").exists())
                # モスは0件でも空の見出しだけのページは出さない(「まだ記録がありません」の文だけ)
                mos = (g.DOCS / "chains/mos/index.html").read_text(encoding="utf-8")
                self.assertNotIn('class="chain-group"', mos)
            finally:
                g.PRODUCTS, g.DOCS = saved


class TestUpdatedLabel(unittest.TestCase):
    """トップだけに「最終更新: 2026年10月14日 07:37」(日本時間・電書/家電/林檎ポチと同じ書式)を出す。"""

    def test_label_format_is_jst(self):
        import datetime
        utc = datetime.datetime(2026, 10, 13, 22, 37, tzinfo=datetime.timezone.utc)  # 日本時間 10/14 07:37
        self.assertEqual(g.updated_label(utc.astimezone(g.JST)), "最終更新: 2026年10月14日 07:37")

    def test_top_has_label_but_other_pages_do_not(self):
        top = g.render_top([item()])
        self.assertIn("最終更新: ", top)
        shell = g.page_shell("x", "d", "<p>b</p>", "https://example.invalid/")
        self.assertNotIn("最終更新", shell)  # 全ページに入れると毎日すべてのファイルが変わる


class TestVisibleBreadcrumbs(unittest.TestCase):
    """見えるパンくず（タイトルの下）。JSON-LD と同じ trail を渡したページだけに出す（2026-11-13追加）。"""

    TRAIL = [("トップ", "https://fastfood.netaful.jp/"),
             ("マクドナルド", "https://fastfood.netaful.jp/chains/mcdonalds/")]

    def test_grid_page_with_crumbs_shows_nav_under_title(self):
        page = g.render_grid_page("マクドナルドの限定メニュー", "説明", [item()],
                                  "https://fastfood.netaful.jp/chains/mcdonalds/", crumbs=self.TRAIL)
        nav = ('<nav class="crumbs" aria-label="パンくずリスト"><a data-google-vignette="false" href="/">トップ</a>'
               ' &gt; <span aria-current="page">マクドナルド</span></nav>')
        self.assertIn(nav, page)
        self.assertLess(page.index('<h1 class="pt">'), page.index(nav))

    def test_grid_page_without_crumbs_has_no_nav(self):
        page = g.render_grid_page("2026年9月に始まった限定メニュー", "説明", [item()],
                                  "https://fastfood.netaful.jp/archive/2026-09/")
        self.assertNotIn('aria-label="パンくずリスト"', page)

    def test_empty_grid_page_with_crumbs_shows_nav(self):
        page = g.render_grid_page("モスバーガーの限定メニュー", "説明", [],
                                  "https://fastfood.netaful.jp/chains/mos/",
                                  crumbs=[("トップ", "https://fastfood.netaful.jp/"),
                                          ("モスバーガー", "https://fastfood.netaful.jp/chains/mos/")])
        self.assertIn('<span aria-current="page">モスバーガー</span>', page)


class TestCardLinksAreRootAbsolute(unittest.TestCase):
    """カードのリンクが /items/… になっている(階層のあるページ /chains/x/ などで404にならない)。"""

    def test_card_href_starts_with_slash(self):
        card = g.render_card(item())
        self.assertIn('href="/items/', card)
        self.assertNotIn('href="items/', card)

    def test_grid_page_has_no_relative_item_links(self):
        html = g.render_grid_page("チェーン", "d", [item()], "https://x/")
        self.assertNotIn('href="items/', html)


class TestSameNameVariants(unittest.TestCase):
    def pair(self):
        old = item(product_id="801706", name="食べくらべポテナゲ特大", launch_date="2026-09-16", status="ended",
                   ended_observed_at="2026-10-22", price=990, nutrition=None)
        new = item(product_id="801784", name="食べくらべポテナゲ特大", launch_date="2026-10-21", price=1000,
                   nutrition=None)
        return old, new

    def test_period_labels(self):
        old, new = self.pair()
        self.assertEqual(g.period_label(old), "2026年9〜10月販売")
        self.assertEqual(g.period_label(new), "2026年10月〜販売中")
        self.assertEqual(g.period_label(item(launch_date=None)), "2026年10月に記録開始")

    def test_variant_labels_use_period_then_price_then_kcal(self):
        old, new = self.pair()
        self.assertEqual(g.variant_labels([old, new]),
                         {"801706": "2026年9〜10月販売", "801784": "2026年10月〜販売中"})
        a = item(product_id="1", launch_date=None, price=429)
        b = item(product_id="2", launch_date=None, price=421, category="テイクアウト")
        self.assertEqual(g.variant_labels([a, b]), {"1": "429円", "2": "テイクアウト用・421円"})
        c = item(product_id="3", launch_date=None, price=250, nutrition=None)
        d = item(product_id="4", launch_date=None, price=250, nutrition={"kcal": 517.0})
        self.assertEqual(g.variant_labels([c, d]), {})      # kcalが片方しか無い=区別できない
        c["nutrition"] = {"kcal": 410.0}
        self.assertEqual(g.variant_labels([c, d]), {"3": "410kcal", "4": "517kcal"})

    def test_page_shows_variant_and_links(self):
        old, new = self.pair()
        h = g.render_item_page(new, [old, new])
        self.assertIn("「食べくらべポテナゲ特大」（2026年10月〜販売中）の価格・販売期間", h)
        self.assertIn('<span class="variant">（2026年10月〜販売中）</span></h1>', h)
        self.assertIn("<h2>同じ名前の商品</h2>", h)
        self.assertIn('href="/items/mcdonalds-801706.html"', h)

    def test_no_variant_without_same_name(self):
        h = g.render_item_page(item(), [item()])
        self.assertIn("<h1>テストバーガー</h1>", h)
        self.assertNotIn("同じ名前の商品", h)
        self.assertIn("<title>マクドナルド「テストバーガー」のカロリー・価格・栄養成分｜", h)


class TestRelatedItems(unittest.TestCase):
    def test_nearest_date_same_category_first_and_excludes_same_name(self):
        me = item(product_id="1", launch_date="2026-10-10")
        near_other_cat = item(product_id="2", name="A", launch_date="2026-10-10", category="サイド")
        far_same_cat = item(product_id="3", name="B", launch_date="2026-05-01")
        same_name = item(product_id="4", launch_date="2026-10-10")
        other_chain = item(product_id="5", name="C", chain="mos", launch_date="2026-10-10")
        got = g.related_items(me, [me, near_other_cat, far_same_cat, same_name, other_chain])
        self.assertEqual([o["product_id"] for o in got], ["3", "2"])

    def test_max_six_and_deterministic(self):
        items = [item(product_id=str(i), name=f"商品{i}", launch_date=f"2026-09-{i:02d}") for i in range(1, 15)]
        a = g.related_items(items[6], items)
        self.assertEqual(len(a), 6)
        self.assertEqual(a, g.related_items(items[6], list(reversed(items))))


class TestLastmodAndChain(unittest.TestCase):
    def test_item_lastmod_ignores_daily_fields(self):
        it = item(first_seen_at="2026-10-07T07:00:00+09:00", last_seen_at="2026-11-08",
                  price_checked_at="2026-11-08",
                  price_history=[{"date": "2026-10-07", "price": 460}, {"date": "2026-10-20", "price": 480}])
        self.assertEqual(g.item_lastmod(it), "2026-10-20")
        it["status"] = "ended"
        it["ended_observed_at"] = "2026-11-01"
        self.assertEqual(g.item_lastmod(it), "2026-11-01")

    def test_sitemap_lastmod_is_not_today(self):
        xml = g.generate_sitemap([item()], [])
        self.assertIn("<lastmod>2026-10-07</lastmod>", xml)

    def test_chain_description_matsuya_not_limited(self):
        c = {"slug": "matsuya", "name": "松屋"}
        its = [item(chain="matsuya", product_id=str(i), name=f"メニュー{i}", launch_date=f"2026-10-0{i}")
               for i in range(1, 5)]
        d = g.chain_seo_description(c, its)
        self.assertNotIn("期間限定", d)
        self.assertIn("「メニュー4」「メニュー3」「メニュー2」", d)
        self.assertLessEqual(len(d), 125)
        self.assertNotIn("期間限定", g.chain_seo_title(c))


class TestHeadings(unittest.TestCase):
    def test_only_top_has_site_name_h1(self):
        top = g.render_top([item()])
        self.assertEqual(top.count("<h1"), 1)
        self.assertIn('<h1><a ', top)
        for page in (g.render_item_page(item(), [item()]), g.render_grid_page("チェーン", "d", [item()], "https://x/"),
                     g.render_archive_index([item(status="ended", ended_observed_at="2026-10-08")]),
                     g.render_chains_top()):
            self.assertEqual(page.count("<h1"), 1)
            self.assertNotIn('<h1><a ', page)

    def test_breadcrumb_json_ld(self):
        h = g.render_item_page(item(), [item()])
        self.assertIn('"@type": "BreadcrumbList"', h)
        self.assertIn('"item": "https://fastfood.netaful.jp/items/mcdonalds-9001.html"', h)


class TestCategoryIcons(unittest.TestCase):
    """カードのカテゴリアイコン: 表にあるカテゴリはその絵、無ければ商品名から推定、決まらなければ出さない。"""

    def test_mapped_category(self):
        h = g.render_card(item(chain="mcdonalds", category="バーガー", name="テストバーガー"))
        self.assertIn('<img class="cat-icon" src="/assets/icons/cat/burger.svg"', h)
        self.assertIn('alt="ハンバーガー"', h)
        self.assertIn('<div class="ib">', h)

    def test_item_page_shows_icon_left_of_h1(self):
        it = item(chain="mcdonalds", category="バーガー", name="テストバーガー")
        h = g.render_item_page(it, [it])
        slug = g.category_icon(it)[0]
        self.assertIn(f'<div class="h1row"><img class="cat-icon" src="/assets/icons/cat/{slug}.svg"', h)
        self.assertLess(h.index('class="cat-icon"'), h.index("<h1>"))
        self.assertIn(f'/assets/icons/cat/{slug}.svg', g.render_card(it))
        self.assertEqual(h.count('class="cat-icon"'), 1)

    def test_item_page_other_icon_when_undecided(self):
        it = item(chain="marugame", category="薬味・トッピング", name="すだち")
        h = g.render_item_page(it, [it])
        self.assertIn('<div class="h1row"><img class="cat-icon" src="/assets/icons/cat/other.svg"', h)

    def test_same_category_name_differs_by_chain(self):
        self.assertEqual(g.category_icon(item(chain="matsuya", category="定食", name="x"))[0], "donburi")
        self.assertEqual(g.category_icon(item(chain="marugame", category="うどん", name="x"))[0], "noodles")

    def test_no_category_is_guessed_from_name(self):
        self.assertEqual(g.category_icon(item(chain="katsuya", category=None, name="海老トリプル丼"))[0], "bento")

    def test_mixed_category_uses_name_then_fallback(self):
        self.assertEqual(g.category_icon(item(chain="mcdonalds", category="マックカフェ", name="アイスカフェラテ"))[0], "drink")
        self.assertEqual(g.category_icon(item(chain="mcdonalds", category="マックカフェ", name="エスプレッソ"))[0], "drink")
        self.assertEqual(g.category_icon(item(chain="mcdonalds", category="マックカフェ", name="マカロン バニラ"))[0], "sweets")

    def test_unguessable_gets_other_icon(self):
        # 推定できない商品も空にせず「その他」を出す（2026-12-17 オーナー決定。新発売ポチと同じ）
        i = item(chain="marugame", category="薬味・トッピング", name="すだち")
        self.assertEqual(g.category_icon(i), ("other", "その他"))
        h = g.render_card(i)
        self.assertIn('<img class="cat-icon" src="/assets/icons/cat/other.svg"', h)
        self.assertIn('class="ib"', h)

    def test_falls_back_to_other(self):
        for it in [item(category=None, name="zzz"), item(chain="katsuya", category="未知", name="zzz"),
                   item(chain="mos", category="ドリンク／スープ", name="ソース小袋")]:  # NAME_RULES で絵を付けないもの
            self.assertEqual(g.category_icon(it)[0], "other", it["name"])

    def test_every_product_has_icon(self):
        for it in g.load_all_products():
            self.assertIn('class="cat-icon"', g.render_card(it), it["name"])

    def test_guess_is_not_shown_as_category_text(self):
        h = g.render_card(item(chain="katsuya", category=None, name="海老トリプル丼"))
        self.assertNotIn(">弁当・ごはん<", h)

    def test_every_slug_used_has_a_file(self):
        slugs = {s for m in g.CATEGORY_ICONS.values() for s in m.values()}
        slugs |= {s for s in g.CATEGORY_FALLBACK.values()} | {s for _, s in g.NAME_RULES if s}
        for s in slugs:
            self.assertTrue((g.DOCS / "assets" / "icons" / "cat" / f"{s}.svg").is_file(), s)

    def test_every_real_product_icon_file_exists(self):
        for it in g.load_all_products():
            ic = g.category_icon(it)
            if ic:
                self.assertTrue((g.DOCS / "assets" / "icons" / "cat" / f"{ic[0]}.svg").is_file(), it["name"])


class TestSafeHttpUrl(unittest.TestCase):
    """外部URLは http(s):// のときだけリンクにする（javascript: などは出さない）。"""

    def test_unsafe_scheme_rejected(self):
        for bad in ("javascript:alert(1)", "JavaScript:alert(1)", " javascript:alert(1)", "data:text/html,x", "/relative", "//evil.example/x", "", None):
            self.assertEqual(g.safe_http_url(bad), "", bad)
        self.assertEqual(g.safe_http_url("https://example.com/a"), "https://example.com/a")

    def test_sanitize_item_urls(self):
        it = {"official_url": "javascript:alert(1)", "news_url": "https://example.com/n",
              "allergen_pdf_url": "data:text/html,x", "nutrition_source": {"url": "javascript:x", "label": "L"},
              "early_end_notice": {"url": "https://example.com/e"}, "seasons": [{"news_url": "javascript:y"}]}
        g.sanitize_item_urls(it)
        self.assertIsNone(it["official_url"])
        self.assertEqual(it["news_url"], "https://example.com/n")
        self.assertIsNone(it["allergen_pdf_url"])
        self.assertIsNone(it["nutrition_source"]["url"])
        self.assertEqual(it["early_end_notice"]["url"], "https://example.com/e")
        self.assertIsNone(it["seasons"][0]["news_url"])

    def test_item_page_has_no_javascript_href(self):
        it = {"chain": "matsuya", "name": "テスト", "official_url": "javascript:alert(1)"}
        out = g.render_allergens(g.sanitize_item_urls(dict(it, allergens=None)))
        self.assertNotIn("javascript:", out)



def m_item(chain, pid, name, price, **kw):
    base = item(chain=chain, product_id=pid, name=name, price=price, limited_kind="定番", is_regular=True,
                nutrition=None, allergens=None, origin=None, launch_date=None, planned_end_text=None,
                last_seen_at="2026-12-21", official_url=f"https://example.invalid/{pid}")
    base.update(kw)
    return base


class TestMorningPages(unittest.TestCase):
    """朝食(モーニング)のページ(2026-12-21から)。判定は config の chains[].morning.match。"""

    def setUp(self):
        self.sukiya = m_item("sukiya", "s1", "たまかけ朝食", 330, category="朝食", source_list=["morning"])
        self.sukiya2 = m_item("sukiya", "s2", "牛丼", 450, category="牛丼", source_list=["gyudon"])
        self.zet_url = m_item("zetteria", "morning01", "ソーセージマフィン", 290, category="バーガー",
                              source_list=["menu"], official_url="https://www.zetteria.jp/menu/morning01.html")
        self.zet_cat = m_item("zetteria", "wakuwaku06", "わくわくセット", 490, category="わくわくセット モーニング",
                              source_list=["menu"], official_url="https://www.zetteria.jp/menu/wakuwaku06.html")
        self.zet_no = m_item("zetteria", "burger01", "バーガー", 390, category="バーガー", source_list=["menu"],
                             official_url="https://www.zetteria.jp/menu/burger01.html")
        self.mos = m_item("mos", "m1", "トースト", 200, category="朝モス", source_list=["menu_category/12"])
        self.yayoi = m_item("yayoiken", "702", "納豆朝食", 440, category="朝食", source_list=["menu"])
        # マクドナルド: 今の朝マックに載っている(morning_seen_at == last_seen_at)ものだけ
        self.mcd_on = m_item("mcdonalds", "1410", "エッグマックマフィン", 200, source_list=["/menu/morning/"],
                             morning_seen_at="2026-12-21", morning_daypart="朝マック")
        self.mcd_allday = m_item("mcdonalds", "1110", "フィレオフィッシュ", 400, source_list=["/menu/morning/"],
                                 morning_seen_at="2026-12-21", morning_daypart="24時間")
        self.mcd_stale = m_item("mcdonalds", "6520", "グラコロ", 500, source_list=["/menu/burger/", "/menu/morning/"])
        self.mcd_old = m_item("mcdonalds", "9", "外れた商品", 300, source_list=["/menu/morning/"],
                              morning_seen_at="2026-12-20", morning_daypart="朝マック")
        self.mcd_other_dp = m_item("mcdonalds", "8", "夜の商品", 300, morning_seen_at="2026-12-21",
                                   morning_daypart="夜マック")
        self.all = [self.sukiya, self.sukiya2, self.zet_url, self.zet_cat, self.zet_no, self.mos, self.yayoi,
                    self.mcd_on, self.mcd_allday, self.mcd_stale, self.mcd_old, self.mcd_other_dp]

    def test_match_rules(self):
        yes = [self.sukiya, self.zet_url, self.zet_cat, self.mos, self.yayoi, self.mcd_on, self.mcd_allday]
        no = [self.sukiya2, self.zet_no, self.mcd_stale, self.mcd_old, self.mcd_other_dp]
        for it in yes:
            self.assertTrue(g.is_morning(it), it["name"])
        for it in no:
            self.assertFalse(g.is_morning(it), it["name"])
        self.assertFalse(g.is_morning(m_item("kfc", "k", "x", 1, category="朝食", source_list=["morning"])))

    def test_chain_page_title_and_contents(self):
        c = g.CHAIN_BY_SLUG["sukiya"]
        h = g.render_morning_page(c, g.morning_items_of("sukiya", self.all))
        self.assertIn("<title>すき家の朝食（モーニング）メニューと価格一覧｜ファストフードポチ</title>", h)
        self.assertIn("すき家の朝食（モーニング）（1品）", h)
        self.assertIn("店舗により異なります", h)
        self.assertNotIn("牛丼", h)
        self.assertIn('<link rel="canonical" href="https://fastfood.netaful.jp/chains/sukiya/morning/">', h)
        self.assertEqual(len(re.findall(r"<h1[ >]", h)), 1)
        self.assertIn("午前5時〜午前11時", g.render_morning_page(g.CHAIN_BY_SLUG["matsuya"], [
            m_item("matsuya", "x", "朝定食", 400, source_list=["morning"])]))

    def test_mcd_groups_by_daypart(self):
        h = g.render_morning_page(g.CHAIN_BY_SLUG["mcdonalds"], g.morning_items_of("mcdonalds", self.all))
        self.assertIn("<h3>朝マック（1品）</h3>", h)
        self.assertIn("<h3>朝マックの時間帯にも頼める終日メニュー（1品）</h3>", h)
        self.assertNotIn("グラコロ", h)
        self.assertLess(h.index("<h3>朝マック（1品）"), h.index("終日メニュー（1品）"))

    def test_ended_section(self):
        ended = m_item("sukiya", "s3", "終わった朝食", 400, category="朝食", source_list=["morning"],
                       status="ended", ended_observed_at="2026-12-20")
        h = g.render_morning_page(g.CHAIN_BY_SLUG["sukiya"], [self.sukiya, ended])
        self.assertIn("終了した朝食メニュー（1品）", h)
        self.assertIn("330円（税込）", h)  # 価格帯は販売中だけ

    def test_hub_and_links(self):
        h = g.render_morning_hub(self.all)
        self.assertIn('href="/chains/sukiya/morning/"', h)
        self.assertIn('href="/chains/mcdonalds/morning/"', h)
        self.assertNotIn('href="/chains/matsuya/morning/"', h)  # 記録の無いチェーンは載せない
        self.assertIn('href="/chains/sukiya/morning/"', g.render_morning_item_link(self.sukiya))
        self.assertEqual(g.render_morning_item_link(self.sukiya2), "")
        self.assertIn('href="/chains/sukiya/morning/"', g.render_item_page(self.sukiya, self.all))
        self.assertNotIn("/morning/", g.render_item_page(self.sukiya2, self.all))
        link = g.render_morning_chain_link(g.CHAIN_BY_SLUG["zetteria"], [self.zet_url])
        self.assertIn("ゼッテリアの朝食（モーニング）（1品・提供時間 〜午前10時30分）", link)
        self.assertEqual(g.render_morning_chain_link(g.CHAIN_BY_SLUG["kfc"], []), "")

    def test_main_writes_pages_and_sitemap(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            saved = (g.PRODUCTS, g.DOCS)
            g.PRODUCTS, g.DOCS = tmp / "products", tmp / "docs"
            try:
                for it in self.all:
                    d = g.PRODUCTS / it["chain"]
                    d.mkdir(parents=True, exist_ok=True)
                    (d / f"{it['product_id']}.json").write_text(json.dumps(it, ensure_ascii=False), encoding="utf-8")
                (g.DOCS / "chains/matsuya/morning").mkdir(parents=True)  # 前回の残り(0品になった)
                g.main()
                for slug in ("sukiya", "zetteria", "mos", "yayoiken", "mcdonalds"):
                    self.assertTrue((g.DOCS / f"chains/{slug}/morning/index.html").exists(), slug)
                self.assertFalse((g.DOCS / "chains/matsuya/morning").exists())
                self.assertFalse((g.DOCS / "chains/kfc/morning").exists())
                self.assertTrue((g.DOCS / "morning/index.html").exists())
                sm = (g.DOCS / "sitemap.xml").read_text(encoding="utf-8")
                self.assertIn("https://fastfood.netaful.jp/morning/</loc>", sm)
                self.assertIn("https://fastfood.netaful.jp/chains/sukiya/morning/</loc>", sm)
                self.assertNotIn("chains/matsuya/morning/", sm)
                self.assertIn('href="/chains/sukiya/morning/"',
                              (g.DOCS / "chains/sukiya/index.html").read_text(encoding="utf-8"))
                self.assertIn('href="/morning/"', (g.DOCS / "index.html").read_text(encoding="utf-8"))
                self.assertIn('href="/morning/"', (g.DOCS / "chains/index.html").read_text(encoding="utf-8"))
            finally:
                g.PRODUCTS, g.DOCS = saved

    def test_config_is_complete(self):
        for slug in ("mcdonalds", "mos", "matsuya", "matsunoya", "yoshinoya", "sukiya", "zetteria", "yayoiken"):
            conf = g.morning_conf(slug)
            self.assertTrue(conf.get("match"), slug)
            self.assertTrue(g.safe_http_url(conf.get("source_url")), slug)
            self.assertRegex(conf.get("checked") or "", r"^\d{4}-\d{2}-\d{2}$")


if __name__ == "__main__":
    unittest.main()
