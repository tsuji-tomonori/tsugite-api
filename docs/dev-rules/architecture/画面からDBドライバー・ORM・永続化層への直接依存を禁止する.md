# 画面からDBドライバー・ORM・永続化層への直接依存を禁止する

ルールID：`DEV-002` · [分野：アーキテクチャ・責務](README.md)

## 対象

画面のPython実装からのインポートが対象。層全体の検査を共用するが、正規のポータルAPIを使うことは対象外。

## なぜ必要か

画面からDBに依存すると、DBの構造変更が画面まで波及し、APIに集めた業務処理も保ちにくい。

## 判定ツール

画面からDBドライバー・ORM・永続化層をインポートしない。

- `tests/architecture/core/test_dependencies.py::test_runtime_dependencies_respect_layer_boundaries`
