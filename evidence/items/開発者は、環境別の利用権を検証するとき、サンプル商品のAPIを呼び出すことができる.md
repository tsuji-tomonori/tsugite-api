# 開発者は、環境別の利用権を検証するとき、サンプル商品のAPIを呼び出すことができる

判定　合格

対象コミット　`c66f33f9ed94a9463169010544b08d5df02a32fb`

[検証した要件と変更履歴](https://github.com/tsuji-tomonori/tsugite-api/blob/c66f33f9ed94a9463169010544b08d5df02a32fb/docs/requirements/items/%E9%96%8B%E7%99%BA%E8%80%85%E3%81%AF%E3%80%81%E7%92%B0%E5%A2%83%E5%88%A5%E3%81%AE%E5%88%A9%E7%94%A8%E6%A8%A9%E3%82%92%E6%A4%9C%E8%A8%BC%E3%81%99%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81%E3%82%B5%E3%83%B3%E3%83%97%E3%83%AB%E5%95%86%E5%93%81%E3%81%AEAPI%E3%82%92%E5%91%BC%E3%81%B3%E5%87%BA%E3%81%99%E3%81%93%E3%81%A8%E3%81%8C%E3%81%A7%E3%81%8D%E3%82%8B.md)

## 実行したテストと証跡

### 全商品の出品仕様がFastAPIと一致し、再生成した各YAMLを同じ内容で公開できる。

`packages/sample_api/tests/test_products.py::test_generated_product_contracts`

結果　成功（0.876 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/sample_api/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-sample_api-tests.xml --given-md=artifacts/packages-sample_api-tests.md --given-html=artifacts/packages-sample_api-tests.html
```

実行結果

```text
packages/sample_api/tests/test_products.py::test_generated_product_contracts　成功
L17 成立　set(PRODUCTS) == {p['slug'] for p in CATALOG}
L18 成立　len(PRODUCTS) == 24
L19 成立　sorted((p.name for p in tmp_path.glob('*.yaml'))) == sorted((p.name for p in OUTPUT.glob('*.yaml')))（2回）
L26 成立　PRODUCTS[slug].openapi() == contract（24回）
L27 成立　product['name'] == contract['info']['title']（24回）
L28 成立　(tmp_path / f'{slug}.yaml').read_bytes() == (OUTPUT / f'{slug}.yaml').read_bytes()（24回）
```

### 全商品で5つの業務操作とヘルスチェックを実行し、商品境界とLambda応答を照合する。

`packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`

結果　成功（0.233 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/sample_api/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-sample_api-tests.xml --given-md=artifacts/packages-sample_api-tests.md --given-html=artifacts/packages-sample_api-tests.html
```

実行結果

```text
packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda　成功
GET /warehouse-stock/health → HTTP 200
GET /warehouse-stock/items → HTTP 200
GET /warehouse-stock/items/TS-01 → HTTP 200
GET /warehouse-stock/warehouses → HTTP 200
GET /warehouse-stock/low-stock → HTTP 200
GET /warehouse-stock/stock-total → HTTP 200
GET /parcel-tracking/health → HTTP 200
GET /parcel-tracking/parcels → HTTP 200
GET /parcel-tracking/parcels/JP17 → HTTP 200
GET /parcel-tracking/delivery-statuses → HTTP 200
GET /parcel-tracking/light-parcels → HTTP 200
GET /parcel-tracking/shipment-weight → HTTP 200
GET /exchange-rates/health → HTTP 200
GET /exchange-rates/rates → HTTP 200
GET /exchange-rates/rates/JPY → HTTP 200
GET /exchange-rates/currency-regions → HTTP 200
GET /exchange-rates/rates-below → HTTP 200
GET /exchange-rates/rate-range → HTTP 200
GET /store-directory/health → HTTP 200
GET /store-directory/stores → HTTP 200
GET /store-directory/stores/GF01 → HTTP 200
GET /store-directory/service-areas → HTTP 200
GET /store-directory/small-stores → HTTP 200
GET /store-directory/seat-capacity → HTTP 200
GET /purchase-orders/health → HTTP 200
GET /purchase-orders/orders → HTTP 200
POST /purchase-orders/orders → HTTP 200
GET /purchase-orders/orders/PO-17 → HTTP 200
GET /purchase-orders/suppliers → HTTP 200
GET /purchase-orders/ordered-units → HTTP 200
GET /business-calendar/health → HTTP 200
GET /business-calendar/calendar → HTTP 200
GET /business-calendar/calendar/next → HTTP 200
GET /business-calendar/calendar/2026-11-24 → HTTP 200
GET /business-calendar/offices → HTTP 200
GET /business-calendar/opening-hours → HTTP 200
GET /library-loans/health → HTTP 200
GET /library-loans/loans → HTTP 200
GET /library-loans/loans/L01 → HTTP 200
GET /library-loans/library-branches → HTTP 200
GET /library-loans/due-soon → HTTP 200
GET /library-loans/loan-periods → HTTP 200
GET /weather-stations/health → HTTP 200
GET /weather-stations/observations → HTTP 200
GET /weather-stations/observations/WX01 → HTTP 200
GET /weather-stations/river-basins → HTTP 200
GET /weather-stations/dry-stations → HTTP 200
GET /weather-stations/rainfall-range → HTTP 200
GET /meeting-rooms/health → HTTP 200
GET /meeting-rooms/rooms → HTTP 200
GET /meeting-rooms/rooms/R101 → HTTP 200
GET /meeting-rooms/buildings → HTTP 200
GET /meeting-rooms/small-rooms → HTTP 200
GET /meeting-rooms/room-capacity → HTTP 200
GET /rail-services/health → HTTP 200
GET /rail-services/trains → HTTP 200
GET /rail-services/trains/T12 → HTTP 200
GET /rail-services/rail-lines → HTTP 200
GET /rail-services/on-time-services → HTTP 200
GET /rail-services/delay-range → HTTP 200
GET /power-meters/health → HTTP 200
GET /power-meters/meters → HTTP 200
GET /power-meters/meters/M03 → HTTP 200
GET /power-meters/meter-sites → HTTP 200
GET /power-meters/low-usage → HTTP 200
GET /power-meters/energy-total → HTTP 200
GET /museum-collection/health → HTTP 200
GET /museum-collection/exhibits → HTTP 200
GET /museum-collection/exhibits/A01 → HTTP 200
GET /museum-collection/galleries → HTTP 200
GET /museum-collection/early-works → HTTP 200
GET /museum-collection/collection-period → HTTP 200
GET /web-assortments/health → HTTP 200
GET /web-assortments/listings → HTTP 200
GET /web-assortments/listings/EC01 → HTTP 200
GET /web-assortments/listing-channels → HTTP 200
GET /web-assortments/expiring-listings → HTTP 200
GET /web-assortments/listing-periods → HTTP 200
GET /bundle-recipes/health → HTTP 200
GET /bundle-recipes/bundles → HTTP 200
GET /bundle-recipes/bundles/B01 → HTTP 200
GET /bundle-recipes/bundle-series → HTTP 200
GET /bundle-recipes/compact-bundles → HTTP 200
GET /bundle-recipes/bundle-sizes → HTTP 200
GET /pick-waves/health → HTTP 200
GET /pick-waves/waves → HTTP 200
GET /pick-waves/waves/W01 → HTTP 200
GET /pick-waves/pick-zones → HTTP 200
GET /pick-waves/short-waves → HTTP 200
GET /pick-waves/wave-workloads → HTTP 200
GET /presale-quotas/health → HTTP 200
GET /presale-quotas/presales → HTTP 200
GET /presale-quotas/presales/P01 → HTTP 200
GET /presale-quotas/presale-campaigns → HTTP 200
GET /presale-quotas/limited-presales → HTTP 200
GET /presale-quotas/presale-capacities → HTTP 200
GET /receipt-inspections/health → HTTP 200
GET /receipt-inspections/inspections → HTTP 200
GET /receipt-inspections/inspections/I01 → HTTP 200
GET /receipt-inspections/inspection-docks → HTTP 200
GET /receipt-inspections/low-defect-lots → HTTP 200
GET /receipt-inspections/inspection-defects → HTTP 200
GET /shelf-replenishment/health → HTTP 200
GET /shelf-replenishment/refills → HTTP 200
GET /shelf-replenishment/refills/F01 → HTTP 200
GET /shelf-replenishment/refill-aisles → HTTP 200
GET /shelf-replenishment/small-refills → HTTP 200
GET /shelf-replenishment/refill-volumes → HTTP 200
GET /service-intervals/health → HTTP 200
GET /service-intervals/service-plans → HTTP 200
GET /service-intervals/service-plans/M01 → HTTP 200
GET /service-intervals/service-workshops → HTTP 200
GET /service-intervals/upcoming-services → HTTP 200
GET /service-intervals/service-interval-range → HTTP 200
GET /counter-holds/health → HTTP 200
GET /counter-holds/holds → HTTP 200
GET /counter-holds/holds/H01 → HTTP 200
GET /counter-holds/pickup-counters → HTTP 200
GET /counter-holds/expiring-holds → HTTP 200
GET /counter-holds/hold-retention → HTTP 200
GET /packing-cartons/health → HTTP 200
GET /packing-cartons/cartons → HTTP 200
GET /packing-cartons/cartons/C01 → HTTP 200
GET /packing-cartons/carton-materials → HTTP 200
GET /packing-cartons/light-duty-cartons → HTTP 200
GET /packing-cartons/carton-loads → HTTP 200
GET /count-variances/health → HTTP 200
GET /count-variances/variances → HTTP 200
GET /count-variances/variances/V01 → HTTP 200
GET /count-variances/count-sectors → HTTP 200
GET /count-variances/minor-variances → HTTP 200
GET /count-variances/variance-spread → HTTP 200
GET /emergency-dispatch/health → HTTP 200
GET /emergency-dispatch/dispatches → HTTP 200
GET /emergency-dispatch/dispatches/D01 → HTTP 200
GET /emergency-dispatch/dispatch-depots → HTTP 200
GET /emergency-dispatch/nearby-dispatches → HTTP 200
GET /emergency-dispatch/dispatch-times → HTTP 200
GET /return-grading/health → HTTP 200
GET /return-grading/appraisals → HTTP 200
GET /return-grading/appraisals/R01 → HTTP 200
GET /return-grading/return-grades → HTTP 200
GET /return-grading/budget-resales → HTTP 200
GET /return-grading/resale-prices → HTTP 200
L41 成立　collection not in primary_paths（24回）
GET /warehouse-stock/items → HTTP 200
L46 成立　len(operations) == 6 and ('get', '/health') in operations（24回）
L63 成立　result['statusCode'] == 200（144回）
L65 成立　data（144回）
L67 成立　data == {'status': 'ok'}（24回）
L70 成立　client.get(base + collection + '/UNKNOWN').status_code == 404（24回）
GET /warehouse-stock/items/UNKNOWN → HTTP 404
GET /parcel-tracking/parcels → HTTP 200
GET /parcel-tracking/parcels/UNKNOWN → HTTP 404
GET /exchange-rates/rates → HTTP 200
GET /exchange-rates/rates/UNKNOWN → HTTP 404
GET /store-directory/stores → HTTP 200
GET /store-directory/stores/UNKNOWN → HTTP 404
GET /purchase-orders/orders → HTTP 200
L69 成立　data['units'] == 7
GET /purchase-orders/orders/UNKNOWN → HTTP 404
GET /business-calendar/calendar → HTTP 200
GET /business-calendar/calendar/UNKNOWN → HTTP 404
GET /library-loans/loans → HTTP 200
GET /library-loans/loans/UNKNOWN → HTTP 404
GET /weather-stations/observations → HTTP 200
GET /weather-stations/observations/UNKNOWN → HTTP 404
GET /meeting-rooms/rooms → HTTP 200
GET /meeting-rooms/rooms/UNKNOWN → HTTP 404
GET /rail-services/trains → HTTP 200
GET /rail-services/trains/UNKNOWN → HTTP 404
GET /power-meters/meters → HTTP 200
GET /power-meters/meters/UNKNOWN → HTTP 404
GET /museum-collection/exhibits → HTTP 200
GET /museum-collection/exhibits/UNKNOWN → HTTP 404
GET /web-assortments/listings → HTTP 200
GET /web-assortments/listings/UNKNOWN → HTTP 404
GET /bundle-recipes/bundles → HTTP 200
GET /bundle-recipes/bundles/UNKNOWN → HTTP 404
GET /pick-waves/waves → HTTP 200
GET /pick-waves/waves/UNKNOWN → HTTP 404
GET /presale-quotas/presales → HTTP 200
GET /presale-quotas/presales/UNKNOWN → HTTP 404
GET /receipt-inspections/inspections → HTTP 200
GET /receipt-inspections/inspections/UNKNOWN → HTTP 404
GET /shelf-replenishment/refills → HTTP 200
GET /shelf-replenishment/refills/UNKNOWN → HTTP 404
GET /service-intervals/service-plans → HTTP 200
GET /service-intervals/service-plans/UNKNOWN → HTTP 404
GET /counter-holds/holds → HTTP 200
GET /counter-holds/holds/UNKNOWN → HTTP 404
GET /packing-cartons/cartons → HTTP 200
GET /packing-cartons/cartons/UNKNOWN → HTTP 404
GET /count-variances/variances → HTTP 200
GET /count-variances/variances/UNKNOWN → HTTP 404
GET /emergency-dispatch/dispatches → HTTP 200
GET /emergency-dispatch/dispatches/UNKNOWN → HTTP 404
GET /return-grading/appraisals → HTTP 200
GET /return-grading/appraisals/UNKNOWN → HTTP 404
L71 成立　client.get('/parcel-tracking/items').status_code == 404
GET /parcel-tracking/items → HTTP 404
L72 成立　client.get('/warehouse-stock/low-stock?maximum=0').json() == []
GET /warehouse-stock/low-stock → HTTP 200
```

### 承認した呼び出しを接続先へ転送し、権限取消後は遮断する（検証環境の在庫を照会する）

`tests/e2e/aws/test_portal.py::test_approved_calls_reach_upstream[cognito-lambda-staging]`

結果　成功（2.399 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q tests/e2e/aws --junitxml=artifacts/aws-emulator.xml
```

実行結果

```text
tests/e2e/aws/test_portal.py::test_approved_calls_reach_upstream[cognito-lambda-staging]　成功
却下後 GET 403 → invoke.denied（2b44b2d6e9b4444ebfc7854a8979fa95）。再申請・承認後 GET 200 → invoke.start / invoke.end（9f778f7b3d9144528497598399dbceff）。両IDをHTTPアクセスログの同一ステータスと照合。
GET /api/me → HTTP 200
L217 成立　result.status_code == 200
L219 成立　result.json()['projects'] == ['finance']
POST /api/apis → HTTP 201
L234 成立　result.status_code == 201
PUT /api/apis/da5b9abee35b47ce976e524ce7daab12/publication → HTTP 200
POST /api/apis/da5b9abee35b47ce976e524ce7daab12/publication-decisions → HTTP 200
L238 成立　result.status_code == 200
POST /api/apis/da5b9abee35b47ce976e524ce7daab12/requests → HTTP 201（2回）
L241 成立　result.status_code == 201
POST /api/credentials → HTTP 201
L246 成立　api.get(path, headers=invoker).status_code == 403
GET /api/invoke/da5b9abee35b47ce976e524ce7daab12/staging/finance/items → HTTP 403（3回）
POST /api/requests/da5b9abee35b47ce976e524ce7daab12/finance/staging → HTTP 200（3回）
L251 成立　rejected.status_code == 403
GET /api/audit → HTTP 200（2回）
L256 成立　[(e['action'], e['detail']) for e in denied] == [('invoke.denied', '403')]
L262 成立　api.post(decide, headers=user, json=approval).status_code == 403
POST /api/requests/da5b9abee35b47ce976e524ce7daab12/finance/staging → HTTP 403
L264 成立　result.status_code == 200
L266 成立　api.get(path.replace('/finance/', '/supply/'), headers=invoker).status_code == 403
GET /api/invoke/da5b9abee35b47ce976e524ce7daab12/staging/supply/items → HTTP 403
L268 成立　api.get(f'invoke/{key}/{other}/finance/items', headers=invoker).status_code == 403
GET /api/invoke/da5b9abee35b47ce976e524ce7daab12/production/finance/items → HTTP 403
GET /api/invoke/da5b9abee35b47ce976e524ce7daab12/staging/finance/items → HTTP 200
L270 成立　call.status_code == 200
L271 成立　call.json() == {'items': [{'sku': 'TS-01', 'stock': 12}]}
L273 成立　api.get(path + '/TS-01', headers=invoker).raise_for_status().json() == {'sku': 'TS-01', 'stock': 12}（2回）
GET /api/invoke/da5b9abee35b47ce976e524ce7daab12/staging/finance/items/TS-01 → HTTP 200
GET /api/invoke/da5b9abee35b47ce976e524ce7daab12/staging/finance/items/UNKNOWN → HTTP 404
L278 成立　missing.status_code == 404
L279 成立　missing.json() == {'message': '商品が見つかりません'}
L285 成立　{e['action'] for e in audit} == {'invoke.start', 'invoke.end'}
L287 成立　(e['actor'], e['asset_id'], e['environment'], e['project']) == ('batch' if identity == 'machine' else user_id, key, environment, 'finance')（4回）
L293 成立　datetime.fromisoformat(e['at'])（2回）
L295 成立　api.post(decide, headers=owner, json=revoke).status_code == 200
L296 成立　api.get(path, headers=invoker).status_code == 403
L300 成立　len(matches) == 1（2回）
L301 成立　(matches[0]['status'], matches[0]['method']) == (response.status_code, 'GET')（2回）
L302 成立　datetime.fromisoformat(matches[0]['at']).tzinfo（2回）
L303 成立　matches[0]['operation'] == ('/items' if response.is_success else None)（2回）
L304 成立　matches[0]['level'] == ('INFO' if response.is_success else 'WARN')（2回）
L305 成立　matches[0]['source'] == 'api'（2回）
L306 成立　set(matches[0]) == {'event', 'at', 'route', 'operation', 'method', 'request_id', 'status', 'source', 'level', 'reason', 'screen', 'actor_id', 'target_subject_id', 'asset_id', 'operator_action'}（2回）
```

### 承認した呼び出しを接続先へ転送し、権限取消後は遮断する（本番環境の在庫を照会する）

`tests/e2e/aws/test_portal.py::test_approved_calls_reach_upstream[cognito-lambda-production]`

結果　成功（2.587 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q tests/e2e/aws --junitxml=artifacts/aws-emulator.xml
```

実行結果

```text
tests/e2e/aws/test_portal.py::test_approved_calls_reach_upstream[cognito-lambda-production]　成功
却下後 GET 403 → invoke.denied（4f1ad18837e0421c9f98fbfac736c32f）。再申請・承認後 GET 200 → invoke.start / invoke.end（8d8b4138ae0e4b69ba9e95f0b4cc1740）。両IDをHTTPアクセスログの同一ステータスと照合。
GET /api/me → HTTP 200
L217 成立　result.status_code == 200
L219 成立　result.json()['projects'] == ['finance']
POST /api/apis → HTTP 201
L234 成立　result.status_code == 201
PUT /api/apis/fc8676b05fc740338a7d993b42bbaf35/publication → HTTP 200
POST /api/apis/fc8676b05fc740338a7d993b42bbaf35/publication-decisions → HTTP 200
L238 成立　result.status_code == 200
POST /api/apis/fc8676b05fc740338a7d993b42bbaf35/requests → HTTP 201（2回）
L241 成立　result.status_code == 201
POST /api/credentials → HTTP 201
L246 成立　api.get(path, headers=invoker).status_code == 403
GET /api/invoke/fc8676b05fc740338a7d993b42bbaf35/production/finance/items → HTTP 403（3回）
POST /api/requests/fc8676b05fc740338a7d993b42bbaf35/finance/production → HTTP 200（3回）
L251 成立　rejected.status_code == 403
GET /api/audit → HTTP 200（2回）
L256 成立　[(e['action'], e['detail']) for e in denied] == [('invoke.denied', '403')]
L262 成立　api.post(decide, headers=user, json=approval).status_code == 403
POST /api/requests/fc8676b05fc740338a7d993b42bbaf35/finance/production → HTTP 403
L264 成立　result.status_code == 200
L266 成立　api.get(path.replace('/finance/', '/supply/'), headers=invoker).status_code == 403
GET /api/invoke/fc8676b05fc740338a7d993b42bbaf35/production/supply/items → HTTP 403
L268 成立　api.get(f'invoke/{key}/{other}/finance/items', headers=invoker).status_code == 403
GET /api/invoke/fc8676b05fc740338a7d993b42bbaf35/sandbox/finance/items → HTTP 403
GET /api/invoke/fc8676b05fc740338a7d993b42bbaf35/production/finance/items → HTTP 200
L270 成立　call.status_code == 200
L271 成立　call.json() == {'items': [{'sku': 'TS-01', 'stock': 12}]}
L273 成立　api.get(path + '/TS-01', headers=invoker).raise_for_status().json() == {'sku': 'TS-01', 'stock': 12}（2回）
GET /api/invoke/fc8676b05fc740338a7d993b42bbaf35/production/finance/items/TS-01 → HTTP 200
GET /api/invoke/fc8676b05fc740338a7d993b42bbaf35/production/finance/items/UNKNOWN → HTTP 404
L278 成立　missing.status_code == 404
L279 成立　missing.json() == {'message': '商品が見つかりません'}
L285 成立　{e['action'] for e in audit} == {'invoke.start', 'invoke.end'}
L287 成立　(e['actor'], e['asset_id'], e['environment'], e['project']) == ('batch' if identity == 'machine' else user_id, key, environment, 'finance')（4回）
L293 成立　datetime.fromisoformat(e['at'])（2回）
L295 成立　api.post(decide, headers=owner, json=revoke).status_code == 200
L296 成立　api.get(path, headers=invoker).status_code == 403
L300 成立　len(matches) == 1（2回）
L301 成立　(matches[0]['status'], matches[0]['method']) == (response.status_code, 'GET')（2回）
L302 成立　datetime.fromisoformat(matches[0]['at']).tzinfo（2回）
L303 成立　matches[0]['operation'] == ('/items' if response.is_success else None)（2回）
L304 成立　matches[0]['level'] == ('INFO' if response.is_success else 'WARN')（2回）
L305 成立　matches[0]['source'] == 'api'（2回）
L306 成立　set(matches[0]) == {'event', 'at', 'route', 'operation', 'method', 'request_id', 'status', 'source', 'level', 'reason', 'screen', 'actor_id', 'target_subject_id', 'asset_id', 'operator_action'}（2回）
```

### 承認した呼び出しを接続先へ転送し、権限取消後は遮断する（利用者がLambdaへ接続する）

`tests/e2e/aws/test_portal.py::test_approved_calls_reach_upstream[cognito-lambda]`

結果　成功（2.321 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q tests/e2e/aws --junitxml=artifacts/aws-emulator.xml
```

実行結果

```text
tests/e2e/aws/test_portal.py::test_approved_calls_reach_upstream[cognito-lambda]　成功
却下後 GET 403 → invoke.denied（c70300844c0c4689981370b83236e914）。再申請・承認後 GET 200 → invoke.start / invoke.end（7bd0233d7ecc43aeaff9a47d9bd929ea）。両IDをHTTPアクセスログの同一ステータスと照合。
GET /api/me → HTTP 200
L217 成立　result.status_code == 200
L219 成立　result.json()['projects'] == ['finance']
POST /api/apis → HTTP 201
L234 成立　result.status_code == 201
PUT /api/apis/94711033c60342e09f2a3e12928b0e46/publication → HTTP 200
POST /api/apis/94711033c60342e09f2a3e12928b0e46/publication-decisions → HTTP 200
L238 成立　result.status_code == 200
POST /api/apis/94711033c60342e09f2a3e12928b0e46/requests → HTTP 201（2回）
L241 成立　result.status_code == 201
POST /api/credentials → HTTP 201
L246 成立　api.get(path, headers=invoker).status_code == 403
GET /api/invoke/94711033c60342e09f2a3e12928b0e46/sandbox/finance/items → HTTP 403（3回）
POST /api/requests/94711033c60342e09f2a3e12928b0e46/finance/sandbox → HTTP 200（3回）
L251 成立　rejected.status_code == 403
GET /api/audit → HTTP 200（2回）
L256 成立　[(e['action'], e['detail']) for e in denied] == [('invoke.denied', '403')]
L262 成立　api.post(decide, headers=user, json=approval).status_code == 403
POST /api/requests/94711033c60342e09f2a3e12928b0e46/finance/sandbox → HTTP 403
L264 成立　result.status_code == 200
L266 成立　api.get(path.replace('/finance/', '/supply/'), headers=invoker).status_code == 403
GET /api/invoke/94711033c60342e09f2a3e12928b0e46/sandbox/supply/items → HTTP 403
L268 成立　api.get(f'invoke/{key}/{other}/finance/items', headers=invoker).status_code == 403
GET /api/invoke/94711033c60342e09f2a3e12928b0e46/production/finance/items → HTTP 403
GET /api/invoke/94711033c60342e09f2a3e12928b0e46/sandbox/finance/items → HTTP 200
L270 成立　call.status_code == 200
L271 成立　call.json() == {'items': [{'sku': 'TS-01', 'stock': 12}]}
L273 成立　api.get(path + '/TS-01', headers=invoker).raise_for_status().json() == {'sku': 'TS-01', 'stock': 12}（2回）
GET /api/invoke/94711033c60342e09f2a3e12928b0e46/sandbox/finance/items/TS-01 → HTTP 200
GET /api/invoke/94711033c60342e09f2a3e12928b0e46/sandbox/finance/items/UNKNOWN → HTTP 404
L278 成立　missing.status_code == 404
L279 成立　missing.json() == {'message': '商品が見つかりません'}
L285 成立　{e['action'] for e in audit} == {'invoke.start', 'invoke.end'}
L287 成立　(e['actor'], e['asset_id'], e['environment'], e['project']) == ('batch' if identity == 'machine' else user_id, key, environment, 'finance')（4回）
L293 成立　datetime.fromisoformat(e['at'])（2回）
L295 成立　api.post(decide, headers=owner, json=revoke).status_code == 200
L296 成立　api.get(path, headers=invoker).status_code == 403
L300 成立　len(matches) == 1（2回）
L301 成立　(matches[0]['status'], matches[0]['method']) == (response.status_code, 'GET')（2回）
L302 成立　datetime.fromisoformat(matches[0]['at']).tzinfo（2回）
L303 成立　matches[0]['operation'] == ('/items' if response.is_success else None)（2回）
L304 成立　matches[0]['level'] == ('INFO' if response.is_success else 'WARN')（2回）
L305 成立　matches[0]['source'] == 'api'（2回）
L306 成立　set(matches[0]) == {'event', 'at', 'route', 'operation', 'method', 'request_id', 'status', 'source', 'level', 'reason', 'screen', 'actor_id', 'target_subject_id', 'asset_id', 'operator_action'}（2回）
```

### 承認した呼び出しを接続先へ転送し、権限取消後は遮断する（システムがLambdaへ接続する）

`tests/e2e/aws/test_portal.py::test_approved_calls_reach_upstream[machine-lambda]`

結果　成功（3.318 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q tests/e2e/aws --junitxml=artifacts/aws-emulator.xml
```

実行結果

```text
tests/e2e/aws/test_portal.py::test_approved_calls_reach_upstream[machine-lambda]　成功
却下後 GET 403 → invoke.denied（fb373cd482724c81ad53b54621d97742）。再申請・承認後 GET 200 → invoke.start / invoke.end（a306d00f7b3d46f6b918a21f6c886d50）。両IDをHTTPアクセスログの同一ステータスと照合。
GET /api/me → HTTP 200
L217 成立　result.status_code == 200
L219 成立　result.json()['projects'] == ['finance']
L221 成立　api.get('me', headers=invoker).status_code == 403
GET /api/me → HTTP 403
L222 成立　api.get('me', headers=headers('no_scope')).status_code == 401
GET /api/me → HTTP 401
POST /api/apis → HTTP 201
L234 成立　result.status_code == 201
PUT /api/apis/f0d04bfb683b499d8831ee68cbbf7293/publication → HTTP 200
POST /api/apis/f0d04bfb683b499d8831ee68cbbf7293/publication-decisions → HTTP 200
L238 成立　result.status_code == 200
POST /api/apis/f0d04bfb683b499d8831ee68cbbf7293/requests → HTTP 201（2回）
L241 成立　result.status_code == 201
L246 成立　api.get(path, headers=invoker).status_code == 403
GET /api/invoke/f0d04bfb683b499d8831ee68cbbf7293/sandbox/finance/items → HTTP 403（3回）
POST /api/requests/f0d04bfb683b499d8831ee68cbbf7293/finance/sandbox → HTTP 200（3回）
L251 成立　rejected.status_code == 403
GET /api/audit → HTTP 200（2回）
L256 成立　[(e['action'], e['detail']) for e in denied] == [('invoke.denied', '403')]
L262 成立　api.post(decide, headers=user, json=approval).status_code == 403
POST /api/requests/f0d04bfb683b499d8831ee68cbbf7293/finance/sandbox → HTTP 403
L264 成立　result.status_code == 200
L266 成立　api.get(path.replace('/finance/', '/supply/'), headers=invoker).status_code == 403
GET /api/invoke/f0d04bfb683b499d8831ee68cbbf7293/sandbox/supply/items → HTTP 403
L268 成立　api.get(f'invoke/{key}/{other}/finance/items', headers=invoker).status_code == 403
GET /api/invoke/f0d04bfb683b499d8831ee68cbbf7293/production/finance/items → HTTP 403
GET /api/invoke/f0d04bfb683b499d8831ee68cbbf7293/sandbox/finance/items → HTTP 200
L270 成立　call.status_code == 200
L271 成立　call.json() == {'items': [{'sku': 'TS-01', 'stock': 12}]}
L273 成立　api.get(path + '/TS-01', headers=invoker).raise_for_status().json() == {'sku': 'TS-01', 'stock': 12}（2回）
GET /api/invoke/f0d04bfb683b499d8831ee68cbbf7293/sandbox/finance/items/TS-01 → HTTP 200
GET /api/invoke/f0d04bfb683b499d8831ee68cbbf7293/sandbox/finance/items/UNKNOWN → HTTP 404
L278 成立　missing.status_code == 404
L279 成立　missing.json() == {'message': '商品が見つかりません'}
L285 成立　{e['action'] for e in audit} == {'invoke.start', 'invoke.end'}
L287 成立　(e['actor'], e['asset_id'], e['environment'], e['project']) == ('batch' if identity == 'machine' else user_id, key, environment, 'finance')（4回）
L293 成立　datetime.fromisoformat(e['at'])（2回）
L295 成立　api.post(decide, headers=owner, json=revoke).status_code == 200
L296 成立　api.get(path, headers=invoker).status_code == 403
L300 成立　len(matches) == 1（2回）
L301 成立　(matches[0]['status'], matches[0]['method']) == (response.status_code, 'GET')（2回）
L302 成立　datetime.fromisoformat(matches[0]['at']).tzinfo（2回）
L303 成立　matches[0]['operation'] == ('/items' if response.is_success else None)（2回）
L304 成立　matches[0]['level'] == ('INFO' if response.is_success else 'WARN')（2回）
L305 成立　matches[0]['source'] == 'api'（2回）
L306 成立　set(matches[0]) == {'event', 'at', 'route', 'operation', 'method', 'request_id', 'status', 'source', 'level', 'reason', 'screen', 'actor_id', 'target_subject_id', 'asset_id', 'operator_action'}（2回）
```

### 承認した呼び出しを接続先へ転送し、権限取消後は遮断する（利用者がHTTPS先へ接続する）

`tests/e2e/aws/test_portal.py::test_approved_calls_reach_upstream[cognito-https]`

結果　成功（2.690 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q tests/e2e/aws --junitxml=artifacts/aws-emulator.xml
```

実行結果

```text
tests/e2e/aws/test_portal.py::test_approved_calls_reach_upstream[cognito-https]　成功
却下後 GET 403 → invoke.denied（c794f19fd6984341944f540436ea36d9）。再申請・承認後 GET 200 → invoke.start / invoke.end（9a2f5967ee5140f78c95044fcb6ffebf）。両IDをHTTPアクセスログの同一ステータスと照合。
GET /api/me → HTTP 200
L217 成立　result.status_code == 200
L219 成立　result.json()['projects'] == ['finance']
POST /api/apis → HTTP 201
L234 成立　result.status_code == 201
PUT /api/apis/135e623b61234d04b3effcdc184f374c/publication → HTTP 200
POST /api/apis/135e623b61234d04b3effcdc184f374c/publication-decisions → HTTP 200
L238 成立　result.status_code == 200
POST /api/apis/135e623b61234d04b3effcdc184f374c/requests → HTTP 201（2回）
L241 成立　result.status_code == 201
POST /api/credentials → HTTP 201
L246 成立　api.get(path, headers=invoker).status_code == 403
GET /api/invoke/135e623b61234d04b3effcdc184f374c/sandbox/finance/items → HTTP 403（3回）
POST /api/requests/135e623b61234d04b3effcdc184f374c/finance/sandbox → HTTP 200（3回）
L251 成立　rejected.status_code == 403
GET /api/audit → HTTP 200（2回）
L256 成立　[(e['action'], e['detail']) for e in denied] == [('invoke.denied', '403')]
L258 成立　all((method == 'HEAD' for method, _ in calls))
L262 成立　api.post(decide, headers=user, json=approval).status_code == 403
POST /api/requests/135e623b61234d04b3effcdc184f374c/finance/sandbox → HTTP 403
L264 成立　result.status_code == 200
L266 成立　api.get(path.replace('/finance/', '/supply/'), headers=invoker).status_code == 403
GET /api/invoke/135e623b61234d04b3effcdc184f374c/sandbox/supply/items → HTTP 403
L268 成立　api.get(f'invoke/{key}/{other}/finance/items', headers=invoker).status_code == 403
GET /api/invoke/135e623b61234d04b3effcdc184f374c/production/finance/items → HTTP 403
GET /api/invoke/135e623b61234d04b3effcdc184f374c/sandbox/finance/items → HTTP 200
L270 成立　call.status_code == 200
L271 成立　call.json() == {'items': [{'sku': 'TS-01', 'stock': 12}]}
L285 成立　{e['action'] for e in audit} == {'invoke.start', 'invoke.end'}
L287 成立　(e['actor'], e['asset_id'], e['environment'], e['project']) == ('batch' if identity == 'machine' else user_id, key, environment, 'finance')（4回）
L293 成立　datetime.fromisoformat(e['at'])（2回）
L295 成立　api.post(decide, headers=owner, json=revoke).status_code == 200
L296 成立　api.get(path, headers=invoker).status_code == 403
L300 成立　len(matches) == 1（2回）
L301 成立　(matches[0]['status'], matches[0]['method']) == (response.status_code, 'GET')（2回）
L302 成立　datetime.fromisoformat(matches[0]['at']).tzinfo（2回）
L303 成立　matches[0]['operation'] == ('/items' if response.is_success else None)（2回）
L304 成立　matches[0]['level'] == ('INFO' if response.is_success else 'WARN')（2回）
L305 成立　matches[0]['source'] == 'api'（2回）
L306 成立　set(matches[0]) == {'event', 'at', 'route', 'operation', 'method', 'request_id', 'status', 'source', 'level', 'reason', 'screen', 'actor_id', 'target_subject_id', 'asset_id', 'operator_action'}（2回）
L344 成立　('HEAD', '/warehouse') in calls
L345 成立　[path for method, path in calls if method == 'GET'] == ['/warehouse/v1/items']
```

### 利用権の操作列を再生し、取消や別環境では接続先への転送が起きない。（形式仕様の操作と期待状態を照合する。）

`packages/backend/tests/test_quint_grants.py::test_grant_history[grants.closedTest]`

結果　成功（0.418 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_quint_grants.py::test_grant_history[grants.closedTest]　成功
POST /api/demo/provider → HTTP 200
POST /api/demo/consumer → HTTP 200
POST /api/apis → HTTP 201（2回）
PUT /api/apis/2dc2c21cdda0481e866e9d5925e86731/publication → HTTP 200（2回）
POST /api/demo/admin → HTTP 200（2回）
POST /api/apis/2dc2c21cdda0481e866e9d5925e86731/publication-decisions → HTTP 200
PUT /api/apis/ff765861adf349b297a52bbf3c80dd8b/publication → HTTP 200
POST /api/apis/ff765861adf349b297a52bbf3c80dd8b/publication-decisions → HTTP 200
POST /api/credentials → HTTP 201
POST /api/apis/2dc2c21cdda0481e866e9d5925e86731/requests → HTTP 201
L55 成立　resp.status_code == step['response']（4回）
L56 成立　upstream.call_count - before == int(step['forwarded'])（4回）
GET /api/requests → HTTP 200（4回）
L59 成立　(row['status'] if row else 'absent') == step['status']（4回）
L62 成立　portal.get(url, headers=owner).raise_for_status().json()['published'] == step['listed']（4回）
GET /api/apis/2dc2c21cdda0481e866e9d5925e86731 → HTTP 200（4回）
POST /api/requests/2dc2c21cdda0481e866e9d5925e86731/finance/sandbox → HTTP 200
POST /api/apis/2dc2c21cdda0481e866e9d5925e86731/requests → HTTP 409
```

### 利用権の操作列を再生し、取消や別環境では接続先への転送が起きない。（形式仕様の操作と期待状態を照合する。）

`packages/backend/tests/test_quint_grants.py::test_grant_history[grants.lifecycleTest]`

結果　成功（0.519 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_quint_grants.py::test_grant_history[grants.lifecycleTest]　成功
POST /api/demo/provider → HTTP 200
POST /api/demo/consumer → HTTP 200
POST /api/apis → HTTP 201（2回）
PUT /api/apis/e8ad22171c2f435588b1e2b778566997/publication → HTTP 200（2回）
POST /api/demo/admin → HTTP 200（2回）
POST /api/apis/e8ad22171c2f435588b1e2b778566997/publication-decisions → HTTP 200
PUT /api/apis/7febb06a7c40400ca7df11c95e0cef18/publication → HTTP 200
POST /api/apis/7febb06a7c40400ca7df11c95e0cef18/publication-decisions → HTTP 200
POST /api/credentials → HTTP 201
POST /api/apis/e8ad22171c2f435588b1e2b778566997/requests → HTTP 201
L55 成立　resp.status_code == step['response']（8回）
L56 成立　upstream.call_count - before == int(step['forwarded'])（8回）
GET /api/requests → HTTP 200（8回）
L59 成立　(row['status'] if row else 'absent') == step['status']（8回）
L62 成立　portal.get(url, headers=owner).raise_for_status().json()['published'] == step['listed']（8回）
GET /api/apis/e8ad22171c2f435588b1e2b778566997 → HTTP 200（8回）
GET /api/invoke/e8ad22171c2f435588b1e2b778566997/sandbox/finance/items → HTTP 403（2回）
POST /api/requests/e8ad22171c2f435588b1e2b778566997/finance/sandbox → HTTP 200（2回）
GET /api/invoke/e8ad22171c2f435588b1e2b778566997/sandbox/finance/items → HTTP 200（2回）
```

### 利用権の操作列を再生し、取消や別環境では接続先への転送が起きない。（形式仕様の操作と期待状態を照合する。）

`packages/backend/tests/test_quint_grants.py::test_grant_history[grants.reapplyTest]`

結果　成功（0.536 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_quint_grants.py::test_grant_history[grants.reapplyTest]　成功
POST /api/demo/provider → HTTP 200
POST /api/demo/consumer → HTTP 200
POST /api/apis → HTTP 201（2回）
PUT /api/apis/055b27e79a514c098cfb059b36f14880/publication → HTTP 200
POST /api/demo/admin → HTTP 200（2回）
POST /api/apis/055b27e79a514c098cfb059b36f14880/publication-decisions → HTTP 200
PUT /api/apis/4039b4a4fbc04ca89f5d60fdabf3fb7f/publication → HTTP 200
POST /api/apis/4039b4a4fbc04ca89f5d60fdabf3fb7f/publication-decisions → HTTP 200
POST /api/credentials → HTTP 201
POST /api/apis/055b27e79a514c098cfb059b36f14880/requests → HTTP 201（4回）
L55 成立　resp.status_code == step['response']（10回）
L56 成立　upstream.call_count - before == int(step['forwarded'])（10回）
GET /api/requests → HTTP 200（10回）
L59 成立　(row['status'] if row else 'absent') == step['status']（10回）
L62 成立　portal.get(url, headers=owner).raise_for_status().json()['published'] == step['listed']（10回）
GET /api/apis/055b27e79a514c098cfb059b36f14880 → HTTP 200（10回）
POST /api/apis/055b27e79a514c098cfb059b36f14880/requests → HTTP 409
POST /api/requests/055b27e79a514c098cfb059b36f14880/finance/sandbox → HTTP 200（4回）
POST /api/requests/055b27e79a514c098cfb059b36f14880/finance/sandbox → HTTP 409
```

### 利用権の操作列を再生し、取消や別環境では接続先への転送が起きない。（形式仕様の操作と期待状態を照合する。）

`packages/backend/tests/test_quint_grants.py::test_grant_history[grants.scopeTest]`

結果　成功（0.466 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_quint_grants.py::test_grant_history[grants.scopeTest]　成功
POST /api/demo/provider → HTTP 200
POST /api/demo/consumer → HTTP 200
POST /api/apis → HTTP 201（2回）
PUT /api/apis/9cda0497e0c4485aa7820b794d343e67/publication → HTTP 200
POST /api/demo/admin → HTTP 200（2回）
POST /api/apis/9cda0497e0c4485aa7820b794d343e67/publication-decisions → HTTP 200
PUT /api/apis/90314eb9d192434eae496c472a3a63ad/publication → HTTP 200
POST /api/apis/90314eb9d192434eae496c472a3a63ad/publication-decisions → HTTP 200
POST /api/credentials → HTTP 201
POST /api/apis/9cda0497e0c4485aa7820b794d343e67/requests → HTTP 201
L55 成立　resp.status_code == step['response']（6回）
L56 成立　upstream.call_count - before == int(step['forwarded'])（6回）
GET /api/requests → HTTP 200（6回）
L59 成立　(row['status'] if row else 'absent') == step['status']（6回）
L62 成立　portal.get(url, headers=owner).raise_for_status().json()['published'] == step['listed']（6回）
GET /api/apis/9cda0497e0c4485aa7820b794d343e67 → HTTP 200（6回）
POST /api/requests/9cda0497e0c4485aa7820b794d343e67/finance/sandbox → HTTP 200
GET /api/invoke/9cda0497e0c4485aa7820b794d343e67/sandbox/finance/items → HTTP 200
GET /api/invoke/9cda0497e0c4485aa7820b794d343e67/production/finance/items → HTTP 403
GET /api/invoke/9cda0497e0c4485aa7820b794d343e67/sandbox/supply/items → HTTP 403
GET /api/invoke/90314eb9d192434eae496c472a3a63ad/sandbox/finance/items → HTTP 403
```


[テスト実行記録（JUnit XML）](%E9%96%8B%E7%99%BA%E8%80%85%E3%81%AF%E3%80%81%E7%92%B0%E5%A2%83%E5%88%A5%E3%81%AE%E5%88%A9%E7%94%A8%E6%A8%A9%E3%82%92%E6%A4%9C%E8%A8%BC%E3%81%99%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81%E3%82%B5%E3%83%B3%E3%83%97%E3%83%AB%E5%95%86%E5%93%81%E3%81%AEAPI%E3%82%92%E5%91%BC%E3%81%B3%E5%87%BA%E3%81%99%E3%81%93%E3%81%A8%E3%81%8C%E3%81%A7%E3%81%8D%E3%82%8B.xml)
