# 開発者は、配備の資材を作るとき、固定した依存関係からLambdaのレイヤーを再生成できる

判定　合格

対象コミット　`86aa7c5c300b29fc17750d2fe1b6a5484e6a6c82`

[検証した要件と変更履歴](https://github.com/tsuji-tomonori/tsugite-api/blob/86aa7c5c300b29fc17750d2fe1b6a5484e6a6c82/docs/requirements/items/%E9%96%8B%E7%99%BA%E8%80%85%E3%81%AF%E3%80%81%E9%85%8D%E5%82%99%E3%81%AE%E8%B3%87%E6%9D%90%E3%82%92%E4%BD%9C%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81%E5%9B%BA%E5%AE%9A%E3%81%97%E3%81%9F%E4%BE%9D%E5%AD%98%E9%96%A2%E4%BF%82%E3%81%8B%E3%82%89Lambda%E3%81%AE%E3%83%AC%E3%82%A4%E3%83%A4%E3%83%BC%E3%82%92%E5%86%8D%E7%94%9F%E6%88%90%E3%81%A7%E3%81%8D%E3%82%8B.md)

## 実行したテストと証跡

### 同じ依存を別の場所で同期してもLayerが一致し、依存を更新したときだけ内容が変わる。

`packages/tools/tests/test_lambda_layer.py::test_layer_rebuild_is_reproducible`

結果　成功（0.169 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/tools/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-tools-tests.xml --given-md=artifacts/packages-tools-tests.md --given-html=artifacts/packages-tools-tests.html
```

実行結果

```text
packages/tools/tests/test_lambda_layer.py::test_layer_rebuild_is_reproducible　成功
L42 成立　first.read_bytes() == second.read_bytes()
L45 成立　'python/layer_probe.py' in names
L46 成立　all((name.startswith(('python/layer_probe.py', 'python/layer_probe-1.0.dist-info/')) for name in names))（2回）
L50 成立　not any((name.endswith(('uv_cache.json', 'INSTALLER', 'direct_url.json', '.pyc')) for name in names))（2回）
L54 成立　first.read_bytes() != second.read_bytes()
```

### ロジック変更で関数だけが更新され、依存変更で共有Layerだけが更新される。

`packages/infra/tests/test_cdk_regression.py::test_backend_layer_changes_only_with_dependencies`

結果　成功（0.855 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/infra/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-infra-tests.xml --given-md=artifacts/packages-infra-tests.md --given-html=artifacts/packages-infra-tests.html
```

実行結果

```text
packages/infra/tests/test_cdk_regression.py::test_backend_layer_changes_only_with_dependencies　成功
L99 成立　layer == baseline_layer
L100 成立　updated_code != baseline_code
L103 成立　updated_layer['Properties']['Content'] != baseline_layer['Properties']['Content']
L104 成立　code == updated_code
```


[テスト実行記録（JUnit XML）](%E9%96%8B%E7%99%BA%E8%80%85%E3%81%AF%E3%80%81%E9%85%8D%E5%82%99%E3%81%AE%E8%B3%87%E6%9D%90%E3%82%92%E4%BD%9C%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81%E5%9B%BA%E5%AE%9A%E3%81%97%E3%81%9F%E4%BE%9D%E5%AD%98%E9%96%A2%E4%BF%82%E3%81%8B%E3%82%89Lambda%E3%81%AE%E3%83%AC%E3%82%A4%E3%83%A4%E3%83%BC%E3%82%92%E5%86%8D%E7%94%9F%E6%88%90%E3%81%A7%E3%81%8D%E3%82%8B.xml)
