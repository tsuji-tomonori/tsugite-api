# 単体テストのassertは観測結果を比較する

ルールID：`DEV-084` · [分野：テスト・品質・CI](README.md)

## 対象

packages直下の各パッケージのtestsにあるPython単体テストが対象。ASTで常に真のリテラルと同じASTの単一等号比較を拒否し、任意の論理的恒真式やE2E全般まで判定しない。

## なぜ必要か

必ず真になる条件で合格しても、不具合を検出できない。観測した戻り値や状態を比べる検査が必要になる。

## 判定ツール

どの単体テストでも定数だけのassertや同一式同士の等価比較を検出する。

- `tests/architecture/core/test_packages.py::test_unit_assertions_check_observations`
