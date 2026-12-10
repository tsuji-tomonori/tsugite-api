# 配布するPython関数の分岐は65以下に収める

ルールID：`DEV-007` · [分野：コードの書き方・型](README.md)

## 対象

配布Pythonの通常・非同期関数内の条件、ループ、例外節、内包表記、matchの分岐等を構文で数える。テストとJavaScriptは対象外。

## なぜ必要か

一つの関数に判断が集中すると、例外経路の見落としやテスト漏れが増える。

## 数値の根拠

上限は配布対象のPython関数ごとに65個。If、条件式、For、While、例外ハンドラー、内包表記の節、matchの各caseを抽象構文木で数える。論理演算子やasync forの加算などはなく、McCabeの循環的複雑度とは同じ指標ではない。分岐の多い処理を分割する目安として当リポジトリが設けた値であり、65を選んだ実測・研究根拠は確認できていない。NISTは制御フローに沿って検査経路を選ぶ考え方の参考で、65の出典ではない。

- [継手API：分岐の計数対象と65個の判定](https://github.com/tsuji-tomonori/tsugite-api/blob/5c01c20504e84ad3290d4ee366f914e977edfe2e/tests/architecture/core/test_development_policy.py)
- [継手API：65分岐の初期設定](https://github.com/tsuji-tomonori/tsugite-api/commit/c9cd2b911c0a83b76ab609c692363a78f55c59b1)
- [NIST SP 500-235：制御フローの構造とテスト](https://www.nist.gov/publications/structured-testing-testing-methodology-using-cyclomatic-complexity-metric)

## 判定ツール

配布関数の分岐数を65以下に収める。

- `tests/architecture/core/test_development_policy.py::test_runtime_complexity`
