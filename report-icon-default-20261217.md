# 推定が外れた商品に「その他」アイコンを出す（2026-12-17、ミル）

ブランチ `miru/icon-default`（origin/main から作成。前回の `miru/icon-guess-sync` は main にマージ済みだったため新しいブランチにした）。

## 背景
新発売ポチ（shinhatsubai-pochi#21）で、カテゴリーアイコンが推定でも決まらない商品に「その他」（other.svg）を出す形にした。オーナー決定で、このサイトも同じ既定アイコンに揃える。other.svg と ICON_LABELS["other"] は既存（新しい絵は無し）。

## 変更
- `scripts/generate_site.py`
  - `category_icon()`：表・NAME_RULES・推定・CATEGORY_FALLBACK のどれでも決まらなければ `("other", "その他")` を返す。
  - NAME_RULES で slug が None のもの（ソース小袋・ポン酢・すだち等、料理の絵が合わないもの）も、アイコンなしではなく「その他」にした。依頼の「空にしない」を優先した判断。
  - 商品ページ h1 横のアイコンも同じ関数を使うので、同じく「その他」になる。
- `tests/test_generate_site.py`：「決まらなければアイコンなし」を確かめていたテストを「その他」を確かめる形に書き換えた。全商品のカードにアイコンが付くことを確かめるテスト（`test_every_product_has_icon`、`load_all_products()` の実データ）を足した。

このサイトには feed.json は無く、カテゴリーアイコンを出す経路は一覧カードと商品ページ h1 の2つだけ（どちらも `category_icon()` 経由）。

## 検証
- `python -m unittest discover -s tests`：896件、OK（skipped=169）。skip 件数は変更前と同じ。
- `load_all_products()` の全2,008件で `category_icon()` を数えた：アイコンなし 72件 → 0件。「その他」になったのはこの72件だけで、それ以外の商品のアイコンは変わらない（変更前の「その他」は0件）。
- テスト実行で `data/access_ranking.json` が書き換わるため、元に戻してからコミットした。

## やらなかったこと・未確認
- docs/ は再生成していない（毎日の更新で作り直される）。本番確認はマージ・更新の後。
- ブラウザでの目視（「その他」アイコンの見た目・カードの並び）はしていない。カードの HTML は他のアイコンと同じ形（レイアウト用のクラスも付く）であることをテストで確認した。
- 推定規則（icon_guess.py）は触っていない。下の一覧のうち規則を足せば個別アイコンにできるものもあるが、依頼範囲外。
- マージ・デプロイはマサトの確認後。

## 「その他」になる商品（変更前はアイコンなし。チェーン / カテゴリー / 商品名）
- matsuya / None / チーズ牛皿
- matsuya / None / 牛皿
- matsuya / None / キムチ牛皿
- matsuya / None / ネギたま牛皿
- matsuya / None / 鬼おろしポン酢牛皿
- matsuya / None / うまトマチーズ牛皿
- matsuya / おこさま / マミー
- matsuya / サイドメニュー / “炙り”焼鮭
- matsuya / サイドメニュー / 青ネギ
- matsuya / サイドメニュー / たっぷりチーズ
- matsuya / サイドメニュー / 単品マヨネーズ
- matsuya / サイドメニュー / ネギたま
- matsuya / サイドメニュー / 鬼おろし
- matsuya / サイドメニュー / ポテサラ
- matsuya / サイドメニュー / ポテサラ生野菜
- matsuya / サイドメニュー / 半熟玉子
- matsuya / サイドメニュー / 生玉子
- matsuya / サイドメニュー / 生野菜
- matsuya / サイドメニュー / 富士山キムチ
- matsuya / サイドメニュー / 冷奴
- matsuya / サイドメニュー / 国産とろろ
- matsuya / サイドメニュー / ミニ牛豆腐キムチチゲ
- matsuya / サイドメニュー / 納豆（ネギ付）
- matsuya / サイドメニュー / 焼きのり
- matsuya / サイドメニュー / お新香
- matsunoya / おこさま / マミー
- matsunoya / サイドメニュー / 千切りキャベツ
- matsunoya / サイドメニュー / 単品 豚バラ野菜豆腐キムチチゲ
- matsunoya / サイドメニュー / 冷奴
- matsunoya / サイドメニュー / 単品ふりかけ（さけ）
- matsunoya / サイドメニュー / 味噌ソース
- matsunoya / サイドメニュー / 単品生玉子
- matsunoya / サイドメニュー / 納豆
- matsunoya / サイドメニュー / 鬼おろしポン酢
- matsunoya / サイドメニュー / ポテキャベ
- matsunoya / サイドメニュー / ミニポテキャベ
- matsunoya / サイドメニュー / 単品マヨネーズ
- matsunoya / サイドメニュー / タルタルソース
- matsunoya / サイドメニュー / トッピングポテサラ
- matsunoya / おこさま / お子様プレート
- yoshinoya / サイドメニュー・お飲み物 / 鬼おろしポン酢
- katsuya / テイクアウト / おろしポン酢
- katsuya / テイクアウト / とんかつソース小袋
- katsuya / テイクアウト / タルタルソース小袋
- karayama / 単品 / 追加ダレ(極ダレ)
- karayama / 単品 / 追加ダレ(タルタルソース)
- karayama / 単品 / おろしダレ
- karayama / 単品 / マヨネーズ
- karayama / テイクアウト / 追加ダレ(極ダレ)
- karayama / テイクアウト / 追加ダレ(タルタルソース)
- karayama / テイクアウト / おろしダレ
- karayama / テイクアウト / マヨネーズ
- marugame / 薬味・トッピング / すだち
- kourakuen / None / メガたんめん
- kourakuen / None / 郡山ブラック
- kourakuen / None / エビ味噌つけめん
- kourakuen / お持ち帰り / お持ち帰り幸楽苑のメンマ
- kourakuen / お持ち帰り / お持ち帰り幸楽苑の味付ザーサイ
- kourakuen / None / 会津レッド
- kourakuen / None / ギガたんめん
- kourakuen / None / テラたんめん
- kourakuen / None / 会津レッド弐(味噌)
- hidakaya / おつまみ / ザーサイ
- hidakaya / おつまみ / 中華風味付けメンマ
- hidakaya / おつまみ / 枝豆
- hidakaya / おつまみ / 白菜キムチ
- hidakaya / おつまみ / ニラキムチ冷奴
- hidakaya / おつまみ / 冷奴
- hidakaya / おつまみ / チーズ巻き
- hidakaya / おつまみ / コリ旨！砂肝
- kfc / おすすめ / クリスピー1ピース半額
- kfc / おすすめ / ドゥーム バーレル
