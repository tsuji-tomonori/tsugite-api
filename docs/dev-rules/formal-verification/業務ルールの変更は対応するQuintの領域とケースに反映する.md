# 業務ルールの変更は対応するQuintの領域とケースに反映する

ルールID：`DEV-063` · [分野：形式検証・証跡の再生](README.md)

## 対象

形式ケースを参照する業務方針の差分が対象。別領域のモデル、生成されたJSON、併記した表示のみの区分は、その方針に対応するQuint変更の代わりにならない。

## なぜ必要か

実際に判断が変わる条件を古いままにすると、旧仕様への合格が新しい業務ルールの正しさとして扱われる。

## 判定ツール

無関係なモデル、生成JSONの編集、表示段落の例外では業務ルールの変更を通さない。

- `packages/tools/tests/test_formal_changes.py::test_business_policy_requires_its_quint_domain`
