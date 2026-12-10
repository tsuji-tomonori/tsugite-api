# APIとDBの業務名を旧用語集や別辞書に置かない

ルールID：`DEV-093` · [分野：要件・設計書・操作ガイド](README.md)

## 対象

廃止したAPI・DBの名前辞書と旧labels.pyの復活、および設計生成パッケージ内のJSON・YAML・TOML・CSV等の辞書形式が対象。プロジェクト全体の既存設定や配備用データは一律禁止ではない。

## なぜ必要か

定義と別の場所で和名を持つと、名称変更の片方だけが反映され、別名のまま新しい文書が生成される。

## 判定ツール

廃止した用語集の復活と設計書生成パッケージへの外部辞書の追加を検出する。

- `tests/architecture/tools/test_design_sources.py::test_design_source_directories_contain_no_sidecar_data`
