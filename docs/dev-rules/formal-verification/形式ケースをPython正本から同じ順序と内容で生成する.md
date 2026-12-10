# 形式ケースをPython正本から同じ順序と内容で生成する

ルールID：`DEV-074` · [分野：形式検証・証跡の再生](README.md)

## 対象

Pythonにある全ケースのID順、操作列・期待値、固定seedの1、モデルと期待値のSHA-256を対象とする。繰り返し生成の一致を要求し、手編集した中間JSONを正本としない。

## なぜ必要か

同じ版で同じケースが得られなければ、差の原因が仕様変更なのか生成のばらつきなのか区別できない。

## 数値の根拠

再生計画の生成入口は整数seed=1に固定し、同じPython正本から同一順序で同じ計画を返す。採取済みのケースIDにseedが含まれる場合はそのケース固有の値を再現情報として保持する。モデル本体と期待状態のSHA-256は各64桁（16進）で記録する。1の値そのものに品質上の意味はなく、同じ入力で再現するためのプロジェクト固定値。SHA-256の64桁はハッシュの256ビットを16進表現する仕様に由来する。

- [継手API：Python正本から直接再生する経路](https://github.com/tsuji-tomonori/tsugite-api/commit/448caa5963fd20ae3e2f837753c0fe481960cb0c)
- [継手API：固定seed、ケース固有seed、SHA-256の計算](https://github.com/tsuji-tomonori/tsugite-api/blob/5c01c20504e84ad3290d4ee366f914e977edfe2e/packages/tools/design/formal_case_generation.py)
- [NIST FIPS 180-4：SHA-256の出力長](https://csrc.nist.gov/pubs/fips/180-4/upd1/final)

## 判定ツール

全ケースのID・操作列・期待値・seed・モデルSHAをPythonから同じ順序で生成する。

- `packages/tools/tests/test_formal_case_generation.py::test_python_case_generation_is_deterministic_and_direct`
