# HTTPハンドラー内で同期ファイル読み書きをしない

ルールID：`DEV-015` · [分野：アーキテクチャ・責務](README.md)

## 対象

ポータルAPI配下でHTTPメソッドのデコレーターを持つハンドラー内の同期ファイル操作が対象。ハンドラー外の専用処理は対象外。

## なぜ必要か

要求を処理する間に同期I/Oが詰まると、別の要求も進みにくくなる。

## 判定ツール

HTTPハンドラー内で同期的なファイル読み書きを行わない。

- `tests/architecture/core/test_development_policy.py::test_handler_file_io`
