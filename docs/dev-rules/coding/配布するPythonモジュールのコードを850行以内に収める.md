# 配布するPythonモジュールのコードを850行以内に収める

ルールID：`DEV-164` · [分野：コードの書き方・型](README.md)

## 対象

各パッケージの配布用Pythonソース。テストは対象外とし、AST上の末尾行で判定するため末尾の空行やコメントだけでは上限を数えない。

## なぜ必要か

一つのファイルに異なる責務が集まると、変更箇所・呼び出し先・影響範囲を追いにくくなり、別の動作を意図せず壊しやすくなります。

## 数値の根拠

上限は配布するPythonモジュール1ファイルごとに850行目。AST上で最後の構文が終わる行番号を用い、途中の空行等は番号に入るが末尾の空行・コメントは入らない。レビューや保守が広い範囲に及ぶ前に責務分割を促す当リポジトリの目安で、850を決めた比較・実測は確認できていない。モジュールの行数だけで凝集性や保守性を評価するものではない。

- [継手API：配布モジュールの最終構文位置を850行で判定](https://github.com/tsuji-tomonori/tsugite-api/blob/5c01c20504e84ad3290d4ee366f914e977edfe2e/tests/architecture/core/test_development_policy.py)
- [継手API：850行の初期設定](https://github.com/tsuji-tomonori/tsugite-api/commit/c9cd2b911c0a83b76ab609c692363a78f55c59b1)
- [NASA技術報告：モジュールの長さと凝集性を分けて検討](https://ntrs.nasa.gov/citations/19870016351)

## 判定ツール

配布モジュールのコードを850行以内に収める。

- `tests/architecture/core/test_development_policy.py::test_runtime_file_size`
