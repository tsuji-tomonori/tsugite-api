# 開発者は、実装設計書を更新するとき、APIとデータベースの仕様を自動生成できる

判定　合格

対象コミット　`ed2219cd4de1a18762055e8a3db74b8061b6ec7d`

[検証した要件と変更履歴](https://github.com/tsuji-tomonori/tsugite-api/blob/ed2219cd4de1a18762055e8a3db74b8061b6ec7d/docs/requirements/items/%E9%96%8B%E7%99%BA%E8%80%85%E3%81%AF%E3%80%81%E5%AE%9F%E8%A3%85%E8%A8%AD%E8%A8%88%E6%9B%B8%E3%82%92%E6%9B%B4%E6%96%B0%E3%81%99%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81API%E3%81%A8%E3%83%87%E3%83%BC%E3%82%BF%E3%83%99%E3%83%BC%E3%82%B9%E3%81%AE%E4%BB%95%E6%A7%98%E3%82%92%E8%87%AA%E5%8B%95%E7%94%9F%E6%88%90%E3%81%A7%E3%81%8D%E3%82%8B.md)

## 実行したテストと証跡

### 全APIの入出力を出力し、再生成時に不要な文書を取り除く

`packages/tools/tests/test_design.py::test_all_routes_inputs_outputs_and_cleanup`

結果　成功（2.226 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/tools/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-tools-tests.xml --given-md=artifacts/packages-tools-tests.md --given-html=artifacts/packages-tools-tests.html
```

実行結果

```text
packages/tools/tests/test_design.py::test_all_routes_inputs_outputs_and_cleanup　成功
L21 成立　'](apis/README.md)' in landing and 'operationId' not in landing
L29 成立　f']({target})' in landing（5回）
L31 成立　f'[{method} `{path}`]' in index（78回）
L33 成立　len(links) == len(routes)
L34 成立　all(((pages / target).is_file() for target in links))
L38 成立　not (pages / 'removed.md').exists() and (pages / 'manual.md').exists()
L39 成立　all(((tmp_path / p).read_bytes() == content for p, content in files.items()))
L41 成立　all((t in issue for t in ['Authorization: Bearer', 'KeyInput', 'IssuedKey', '201', '422']))
L43 成立　all((t in invoke for t in ['X-API-Key', 'invocation_logs', 'secretsmanager', 'lambda', '502']))
L45 成立　all((t in exchange for t in ['client_secret', 'Authorization: Bearer', 'expires_in', 'credential_leases']))（2回）
L50 成立　'| api_keys | C | レコードを追加 | db.add |' in credential and '| api_keys | U |' not in credential（5回）
L55 成立　'| api_keys | U | 秘密値を照合するためのハッシュ値を設定 | digest に代入' in rotate
L57 成立　all((t in ndjson for t in ['application/x-ndjson', 'X-Next-Cursor', 'Content-Disposition']))
```

### CRUD表の全APIを個別設計書の根拠と照合できる

`packages/tools/tests/test_design.py::test_crud_matrices_cover_all_routes_and_match_per_api_evidence`

結果　成功（1.307 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/tools/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-tools-tests.xml --given-md=artifacts/packages-tools-tests.md --given-html=artifacts/packages-tools-tests.html
```

実行結果

```text
packages/tools/tests/test_design.py::test_crud_matrices_cover_all_routes_and_match_per_api_evidence　成功
L88 成立　(path, method) not in seen（156回）
L97 成立　len(cells) == len(resources)（156回）
L99 成立　set(expected) <= set(resources)（156回）
L103 成立　cell.strip() == ('/'.join(ordered) or '—')（1872回）
L104 成立　resources == sorted(table_names() if heading == 'SQLテーブル' else used)（2回）
L105 成立　seen == set(routes)（2回）
```

### 各テーブルの定義から同じ物理名のQuint仕様を開ける。

`packages/tools/tests/test_design.py::test_database_definitions_link_each_table_model`

結果　成功（0.003 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/tools/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-tools-tests.xml --given-md=artifacts/packages-tools-tests.md --given-html=artifacts/packages-tools-tests.html
```

実行結果

```text
packages/tools/tests/test_design.py::test_database_definitions_link_each_table_model　成功
L67 成立　f'[テーブルの形式仕様]({target})' in section（19回）
L68 成立　(directory / target).resolve().is_file()（19回）
```


[テスト実行記録（JUnit XML）](%E9%96%8B%E7%99%BA%E8%80%85%E3%81%AF%E3%80%81%E5%AE%9F%E8%A3%85%E8%A8%AD%E8%A8%88%E6%9B%B8%E3%82%92%E6%9B%B4%E6%96%B0%E3%81%99%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81API%E3%81%A8%E3%83%87%E3%83%BC%E3%82%BF%E3%83%99%E3%83%BC%E3%82%B9%E3%81%AE%E4%BB%95%E6%A7%98%E3%82%92%E8%87%AA%E5%8B%95%E7%94%9F%E6%88%90%E3%81%A7%E3%81%8D%E3%82%8B.xml)
