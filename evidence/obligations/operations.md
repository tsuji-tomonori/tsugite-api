# 操作別の発行SQLと確定行

実装 `efe551ce67f077deb54b6862be69cebf3a6d9f6c`。合成データのSQLite。外部サービスは試験用の応答。
同時要求は区間全体で検査し、単独の更新実績には含めない。主キーは観測内の表別の行番号。
ロールバック・同値更新・別取引を分離する。必要・許可以外の操作は禁止する。
[全試行とSQLの原本](operations.json) の records を0から数え、sql の id で queries を引く。

```sh
uv run --locked --all-packages python -m tests.support.operation_sql /tmp/operations.json
uv run --locked --all-packages python -m tests.support.operation_contract /tmp/operations.json
```

<a id="op-12"></a>
## `api_auth.authorizer.authorize_event`

影響先　REQ-027/AC-01

成功 24件　拒否 160件
- 必要 `C audit_events`　他の試験で同じ操作を観測 154件　例 576
- 必要 `C invocation_logs`　他の試験で同じ操作を観測 154件　例 576
- 必要 `C invocation_units`　他の試験で同じ操作を観測 114件　例 576
- 必要 `R access_rights`　他の試験で同じ操作を観測 178件　例 575
- 必要 `R affiliations`　他の試験で同じ操作を観測 18件　例 575
- 必要 `R api_keys`　他の試験で同じ操作を観測 181件　例 575
- 必要 `R asset_routes`　他の試験で同じ操作を観測 178件　例 575
- 必要 `R assets`　他の試験で同じ操作を観測 178件　例 575
- 必要 `R credential_rules`　他の試験で同じ操作を観測 27件　例 575
- 必要 `R directory_tree`　他の試験で同じ操作を観測 180件　例 575
- 必要 `R portal_members`　他の試験で同じ操作を観測 178件　例 575
- 必要 `R scoped_operation_rules`　他の試験で同じ操作を観測 24件　例 575

<a id="op-31"></a>
## `app.migrate.install_catalog_sample`

影響先　REQ-079/AC-03

成功 2件
- 必要 `C asset_routes`　他の試験で同じ操作を観測 1件　例 1890
- 必要 `C assets`　他の試験で同じ操作を観測 1件　例 1890
- 必要 `C audit_events`　他の試験で同じ操作を観測 1件　例 1890
- 必要 `C spec_releases`　他の試験で同じ操作を観測 1件　例 1890
- 必要 `R assets`　他の試験で同じ操作を観測 2件　例 1890
- 必要 `R spec_releases`　他の試験で同じ操作を観測 1件　例 1890
- 許可 `R asset_routes`　他の試験で同じ操作を観測 2件　例 1890

<a id="op-45"></a>
## `GET /bundle-recipes/compact-bundles`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　bundle_code, component_sku, piece_count, series

<a id="op-52"></a>
## `GET /bundle-recipes/bundle-series`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　count, series

<a id="op-59"></a>
## `GET /bundle-recipes/bundles/{bundle_code}`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　bundle_code, component_sku, piece_count, series

<a id="op-66"></a>
## `GET /bundle-recipes/health`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 0　

<a id="op-73"></a>
## `GET /bundle-recipes/bundles`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　bundle_code, component_sku, piece_count, series

<a id="op-80"></a>
## `GET /bundle-recipes/bundle-sizes`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　maximum_piece_count, minimum_piece_count

<a id="op-87"></a>
## `GET /business-calendar/offices`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　count, office

<a id="op-94"></a>
## `GET /business-calendar/calendar/{business_date}`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　business_date, hours, office

<a id="op-101"></a>
## `GET /business-calendar/health`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 0　

<a id="op-108"></a>
## `GET /business-calendar/opening-hours`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　total

<a id="op-115"></a>
## `GET /business-calendar/calendar`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　business_date, hours, office

<a id="op-122"></a>
## `GET /business-calendar/calendar/next`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　business_date, hours, office

<a id="op-129"></a>
## `GET /count-variances/minor-variances`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　count_id, reason_code, sector, variance_units

<a id="op-136"></a>
## `GET /count-variances/count-sectors`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　count, sector

<a id="op-143"></a>
## `GET /count-variances/variances/{count_id}`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　count_id, reason_code, sector, variance_units

<a id="op-150"></a>
## `GET /count-variances/health`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 0　

<a id="op-157"></a>
## `GET /count-variances/variances`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　count_id, reason_code, sector, variance_units

<a id="op-164"></a>
## `GET /count-variances/variance-spread`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　maximum_variance_units, minimum_variance_units

<a id="op-171"></a>
## `GET /counter-holds/expiring-holds`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　counter, days_left, hold_id, pickup_code

<a id="op-178"></a>
## `GET /counter-holds/pickup-counters`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　count, counter

<a id="op-185"></a>
## `GET /counter-holds/hold-retention`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　maximum_days_left, minimum_days_left

<a id="op-192"></a>
## `GET /counter-holds/holds/{hold_id}`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　counter, days_left, hold_id, pickup_code

<a id="op-199"></a>
## `GET /counter-holds/health`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 0　

<a id="op-206"></a>
## `GET /counter-holds/holds`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　counter, days_left, hold_id, pickup_code

<a id="op-213"></a>
## `GET /emergency-dispatch/nearby-dispatches`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　depot, dispatch_id, eta_minutes, replacement_part

<a id="op-220"></a>
## `GET /emergency-dispatch/dispatch-depots`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　count, depot

<a id="op-227"></a>
## `GET /emergency-dispatch/dispatches/{dispatch_id}`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　depot, dispatch_id, eta_minutes, replacement_part

<a id="op-234"></a>
## `GET /emergency-dispatch/dispatch-times`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　maximum_eta_minutes, minimum_eta_minutes

<a id="op-241"></a>
## `GET /emergency-dispatch/health`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 0　

<a id="op-248"></a>
## `GET /emergency-dispatch/dispatches`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　depot, dispatch_id, eta_minutes, replacement_part

<a id="op-255"></a>
## `GET /exchange-rates/rates-below`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　currency, rate, region

<a id="op-262"></a>
## `GET /exchange-rates/currency-regions`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　count, region

<a id="op-269"></a>
## `GET /exchange-rates/rates/{currency}`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　currency, rate, region

<a id="op-276"></a>
## `GET /exchange-rates/health`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 0　

<a id="op-283"></a>
## `GET /exchange-rates/rates`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　currency, rate, region

<a id="op-290"></a>
## `GET /exchange-rates/rate-range`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　maximum, minimum

<a id="op-297"></a>
## `GET /library-loans/due-soon`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　branch, days_remaining, loan_id

<a id="op-304"></a>
## `GET /library-loans/library-branches`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　branch, count

<a id="op-311"></a>
## `GET /library-loans/loan-periods`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　maximum, minimum

<a id="op-318"></a>
## `GET /library-loans/loans/{loan_id}`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　branch, days_remaining, loan_id

<a id="op-325"></a>
## `GET /library-loans/health`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 0　

<a id="op-332"></a>
## `GET /library-loans/loans`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　branch, days_remaining, loan_id

<a id="op-339"></a>
## `GET /meeting-rooms/small-rooms`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　building, capacity, room_id

<a id="op-346"></a>
## `GET /meeting-rooms/buildings`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　building, count

<a id="op-353"></a>
## `GET /meeting-rooms/room-capacity`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　total

<a id="op-360"></a>
## `GET /meeting-rooms/rooms/{room_id}`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　building, capacity, room_id

<a id="op-367"></a>
## `GET /meeting-rooms/health`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 0　

<a id="op-374"></a>
## `GET /meeting-rooms/rooms`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　building, capacity, room_id

<a id="op-381"></a>
## `GET /museum-collection/early-works`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　accession, gallery, year

<a id="op-388"></a>
## `GET /museum-collection/galleries`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　count, gallery

<a id="op-395"></a>
## `GET /museum-collection/exhibits/{accession}`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　accession, gallery, year

<a id="op-402"></a>
## `GET /museum-collection/health`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 0　

<a id="op-409"></a>
## `GET /museum-collection/exhibits`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　accession, gallery, year

<a id="op-416"></a>
## `GET /museum-collection/collection-period`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　maximum, minimum

<a id="op-423"></a>
## `GET /packing-cartons/light-duty-cartons`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　carton_code, load_kg, material, size_grade

<a id="op-430"></a>
## `GET /packing-cartons/carton-materials`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　count, material

<a id="op-437"></a>
## `GET /packing-cartons/cartons/{carton_code}`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　carton_code, load_kg, material, size_grade

<a id="op-444"></a>
## `GET /packing-cartons/health`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 0　

<a id="op-451"></a>
## `GET /packing-cartons/cartons`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　carton_code, load_kg, material, size_grade

<a id="op-458"></a>
## `GET /packing-cartons/carton-loads`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　maximum_load_kg, minimum_load_kg

<a id="op-465"></a>
## `GET /parcel-tracking/light-parcels`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　parcel, status, weight_grams

<a id="op-472"></a>
## `GET /parcel-tracking/delivery-statuses`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　count, status

<a id="op-479"></a>
## `GET /parcel-tracking/parcels/{parcel}`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　parcel, status, weight_grams

<a id="op-486"></a>
## `GET /parcel-tracking/health`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 0　

<a id="op-493"></a>
## `GET /parcel-tracking/parcels`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　parcel, status, weight_grams

<a id="op-500"></a>
## `GET /parcel-tracking/shipment-weight`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　total

<a id="op-507"></a>
## `GET /pick-waves/short-waves`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　bin_code, open_lines, wave_id, zone

<a id="op-514"></a>
## `GET /pick-waves/pick-zones`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　count, zone

<a id="op-521"></a>
## `GET /pick-waves/waves/{wave_id}`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　bin_code, open_lines, wave_id, zone

<a id="op-528"></a>
## `GET /pick-waves/health`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 0　

<a id="op-535"></a>
## `GET /pick-waves/waves`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　bin_code, open_lines, wave_id, zone

<a id="op-542"></a>
## `GET /pick-waves/wave-workloads`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　maximum_open_lines, minimum_open_lines

<a id="op-549"></a>
## `DELETE /api/invoke/{key}/{environment}/{project}/{tail:path}`

影響先　REQ-027/AC-01、REQ-056/AC-06

成功 5件　拒否 30件
- 必要 `C audit_events`　他の試験で同じ操作を観測 35件　例 1823
- 必要 `C invocation_logs`　他の試験で同じ操作を観測 35件　例 1823
- 必要 `C invocation_units`　他の試験で同じ操作を観測 27件　例 1823
- 必要 `C notices`　他の試験で同じ操作を観測 1件　例 1965
- 必要 `R access_rights`　他の試験で同じ操作を観測 35件　例 1823
- 必要 `R affiliations`　他の試験で同じ操作を観測 3件　例 1823
- 必要 `R alert_rules`　他の試験で同じ操作を観測 6件　例 1823
- 必要 `R api_keys`　他の試験で同じ操作を観測 35件　例 1823
- 必要 `R asset_routes`　他の試験で同じ操作を観測 35件　例 1823
- 必要 `R assets`　他の試験で同じ操作を観測 35件　例 1823
- 必要 `R credential_rules`　他の試験で同じ操作を観測 6件　例 1823
- 必要 `R directory_tree`　他の試験で同じ操作を観測 35件　例 1823
- 必要 `R portal_members`　他の試験で同じ操作を観測 35件　例 1823
- 必要 `R scoped_operation_rules`　他の試験で同じ操作を観測 6件　例 1823
- 必要 `R spec_releases`　他の試験で同じ操作を観測 5件　例 1823
- 必要 `R upstream_limits`　他の試験で同じ操作を観測 5件　例 1823
- 必要 `U alert_rules`　他の試験で同じ操作を観測 1件　例 1965
- 必要 `U upstream_limits`　他の試験で同じ操作を観測 1件　例 1965

<a id="op-574"></a>
## `GET /api/invoke/{key}/{environment}/{project}/{tail:path}`

影響先　REQ-027/AC-01、REQ-056/AC-06

成功 154件　拒否 147件　例外 13件　同時実行 1件
- 必要 `C audit_events`　他の試験で同じ操作を観測 297件　例 139
- 必要 `C invocation_logs`　他の試験で同じ操作を観測 297件　例 139
- 必要 `C invocation_units`　他の試験で同じ操作を観測 288件　例 139
- 必要 `C notices`　他の試験で同じ操作を観測 15件　例 1210
- 必要 `R access_rights`　他の試験で同じ操作を観測 292件　例 139
- 必要 `R affiliations`　他の試験で同じ操作を観測 260件　例 139
- 必要 `R alert_rules`　他の試験で同じ操作を観測 180件　例 139
- 必要 `R api_keys`　他の試験で同じ操作を観測 305件　例 139
- 必要 `R asset_routes`　他の試験で同じ操作を観測 300件　例 139
- 必要 `R assets`　他の試験で同じ操作を観測 300件　例 139
- 必要 `R credential_rules`　他の試験で同じ操作を観測 198件　例 139
- 必要 `R directory_tree`　他の試験で同じ操作を観測 306件　例 139
- 必要 `R portal_members`　他の試験で同じ操作を観測 292件　例 139
- 必要 `R scoped_operation_rules`　他の試験で同じ操作を観測 179件　例 139
- 必要 `R spec_releases`　他の試験で同じ操作を観測 167件　例 139
- 必要 `R upstream_limits`　他の試験で同じ操作を観測 171件　例 139
- 必要 `U alert_rules`　他の試験で同じ操作を観測 26件　例 1207
- 必要 `U upstream_limits`　他の試験で同じ操作を観測 9件　例 1913

<a id="op-599"></a>
## `PATCH /api/invoke/{key}/{environment}/{project}/{tail:path}`

影響先　REQ-027/AC-01、REQ-056/AC-06

成功 5件　拒否 30件
- 必要 `C audit_events`　他の試験で同じ操作を観測 35件　例 1827
- 必要 `C invocation_logs`　他の試験で同じ操作を観測 35件　例 1827
- 必要 `C invocation_units`　他の試験で同じ操作を観測 27件　例 1827
- 必要 `C notices`　他の試験で同じ操作を観測 1件　例 1952
- 必要 `R access_rights`　他の試験で同じ操作を観測 35件　例 1827
- 必要 `R affiliations`　他の試験で同じ操作を観測 3件　例 1827
- 必要 `R alert_rules`　他の試験で同じ操作を観測 6件　例 1827
- 必要 `R api_keys`　他の試験で同じ操作を観測 35件　例 1827
- 必要 `R asset_routes`　他の試験で同じ操作を観測 35件　例 1827
- 必要 `R assets`　他の試験で同じ操作を観測 35件　例 1827
- 必要 `R credential_rules`　他の試験で同じ操作を観測 6件　例 1827
- 必要 `R directory_tree`　他の試験で同じ操作を観測 35件　例 1827
- 必要 `R portal_members`　他の試験で同じ操作を観測 35件　例 1827
- 必要 `R scoped_operation_rules`　他の試験で同じ操作を観測 6件　例 1827
- 必要 `R spec_releases`　他の試験で同じ操作を観測 5件　例 1827
- 必要 `R upstream_limits`　他の試験で同じ操作を観測 5件　例 1827
- 必要 `U alert_rules`　他の試験で同じ操作を観測 1件　例 1952
- 必要 `U upstream_limits`　他の試験で同じ操作を観測 1件　例 1952

<a id="op-624"></a>
## `POST /api/invoke/{key}/{environment}/{project}/{tail:path}`

影響先　REQ-027/AC-01、REQ-056/AC-06

拒否 31件　成功 5件
- 必要 `C audit_events`　他の試験で同じ操作を観測 36件　例 209
- 必要 `C invocation_logs`　他の試験で同じ操作を観測 36件　例 209
- 必要 `C invocation_units`　他の試験で同じ操作を観測 28件　例 209
- 必要 `C notices`　他の試験で同じ操作を観測 1件　例 1926
- 必要 `R access_rights`　他の試験で同じ操作を観測 36件　例 209
- 必要 `R affiliations`　他の試験で同じ操作を観測 4件　例 209
- 必要 `R alert_rules`　他の試験で同じ操作を観測 6件　例 1829
- 必要 `R api_keys`　他の試験で同じ操作を観測 36件　例 209
- 必要 `R asset_routes`　他の試験で同じ操作を観測 36件　例 209
- 必要 `R assets`　他の試験で同じ操作を観測 36件　例 209
- 必要 `R credential_rules`　他の試験で同じ操作を観測 6件　例 1829
- 必要 `R directory_tree`　他の試験で同じ操作を観測 36件　例 209
- 必要 `R portal_members`　他の試験で同じ操作を観測 36件　例 209
- 必要 `R scoped_operation_rules`　他の試験で同じ操作を観測 6件　例 1829
- 必要 `R spec_releases`　他の試験で同じ操作を観測 5件　例 1829
- 必要 `R upstream_limits`　他の試験で同じ操作を観測 5件　例 1829
- 必要 `U alert_rules`　他の試験で同じ操作を観測 1件　例 1926
- 必要 `U upstream_limits`　他の試験で同じ操作を観測 1件　例 1926

<a id="op-649"></a>
## `PUT /api/invoke/{key}/{environment}/{project}/{tail:path}`

影響先　REQ-027/AC-01、REQ-056/AC-06

成功 5件　拒否 30件
- 必要 `C audit_events`　他の試験で同じ操作を観測 35件　例 1831
- 必要 `C invocation_logs`　他の試験で同じ操作を観測 35件　例 1831
- 必要 `C invocation_units`　他の試験で同じ操作を観測 27件　例 1831
- 必要 `C notices`　他の試験で同じ操作を観測 1件　例 1939
- 必要 `R access_rights`　他の試験で同じ操作を観測 35件　例 1831
- 必要 `R affiliations`　他の試験で同じ操作を観測 3件　例 1831
- 必要 `R alert_rules`　他の試験で同じ操作を観測 6件　例 1831
- 必要 `R api_keys`　他の試験で同じ操作を観測 35件　例 1831
- 必要 `R asset_routes`　他の試験で同じ操作を観測 35件　例 1831
- 必要 `R assets`　他の試験で同じ操作を観測 35件　例 1831
- 必要 `R credential_rules`　他の試験で同じ操作を観測 6件　例 1831
- 必要 `R directory_tree`　他の試験で同じ操作を観測 35件　例 1831
- 必要 `R portal_members`　他の試験で同じ操作を観測 35件　例 1831
- 必要 `R scoped_operation_rules`　他の試験で同じ操作を観測 6件　例 1831
- 必要 `R spec_releases`　他の試験で同じ操作を観測 5件　例 1831
- 必要 `R upstream_limits`　他の試験で同じ操作を観測 5件　例 1831
- 必要 `U alert_rules`　他の試験で同じ操作を観測 1件　例 1939
- 必要 `U upstream_limits`　他の試験で同じ操作を観測 1件　例 1939

<a id="op-674"></a>
## `GET /api/access-logs/detail`

影響先　REQ-043/AC-03

成功 70件　拒否 19件　例外 1件
読取専用　公開仕様との照合 70 回。配列の要素 0 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　他の試験で同じ操作を観測 87件　例 1202
- 必要 `R audit_events`　他の試験で同じ操作を観測 56件　例 1772
- 必要 `R directory_tree`　他の試験で同じ操作を観測 87件　例 1202
- 必要 `R invocation_logs`　他の試験で同じ操作を観測 79件　例 1202
- 必要 `R invocation_units`　他の試験で同じ操作を観測 7件　例 1810
- 必要 `R portal_members`　他の試験で同じ操作を観測 87件　例 1202
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-689"></a>
## `GET /api/access-logs`

影響先　REQ-057/AC-02

成功 22件　拒否 8件　例外 1件
読取専用　公開仕様との照合 22 回。配列の要素 106 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　専用観測 28件　例 184
- 必要 `R directory_tree`　専用観測 28件　例 184
- 必要 `R invocation_logs`　専用観測 22件　例 184
- 必要 `R invocation_units`　専用観測 8件　例 2167
- 必要 `R portal_members`　専用観測 28件　例 184
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-703"></a>
## `POST /api/apis/{key}/requests`

影響先　REQ-055/AC-03、REQ-056/AC-06、REQ-056/AC-07、REQ-106/AC-01

成功 225件　拒否 28件　例外 1件
- 必要 `C access_rights`　専用観測 207件　例 17
- 必要 `C audit_events`　専用観測 225件　例 17
- 必要 `R access_rights`　専用観測 245件　例 17
- 必要 `R affiliations`　専用観測 250件　例 17
- 必要 `R assets`　専用観測 249件　例 17
- 必要 `R directory_tree`　専用観測 250件　例 17
- 必要 `R portal_members`　専用観測 250件　例 17
- 必要 `U access_rights`　専用観測 18件　例 231
- 許可 `R asset_routes`　専用観測 249件　例 17
- 対象外 `U assets`　公開版の同時変更を検出する自己代入。版条件付きSQLと差分なしを別途検査

<a id="op-720"></a>
## `PUT /api/workspace/memberships`

影響先　REQ-071/AC-01

成功 238件　拒否 8件　例外 1件
- 必要 `C affiliations`　専用観測 210件　例 5
- 必要 `C audit_events`　専用観測 238件　例 5
- 必要 `R affiliations`　専用観測 243件　例 5
- 必要 `R directory_tree`　専用観測 243件　例 5
- 必要 `R portal_members`　専用観測 243件　例 5
- 必要 `U affiliations`　専用観測 16件　例 5125
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-734"></a>
## `GET /api/audit`

影響先　REQ-056/AC-02、REQ-057/AC-01、REQ-057/AC-02

成功 78件　拒否 3件　例外 1件
読取専用　公開仕様との照合 78 回。配列の要素 92 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　専用観測 79件　例 219
- 必要 `R audit_events`　専用観測 78件　例 219
- 必要 `R directory_tree`　専用観測 79件　例 219
- 必要 `R invocation_logs`　専用観測 3件　例 1812
- 必要 `R invocation_units`　専用観測 3件　例 1812
- 必要 `R portal_members`　専用観測 79件　例 219
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-749"></a>
## `GET /api/notifications/count`

影響先　REQ-094/AC-03

成功 105件　拒否 2件　例外 1件
読取専用　公開仕様との照合 105 回。配列の要素 0 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R access_rights`　専用観測 105件　例 1174
- 必要 `R affiliations`　専用観測 105件　例 1174
- 必要 `R assets`　専用観測 105件　例 1174
- 必要 `R directory_tree`　専用観測 105件　例 1174
- 必要 `R inquiries`　専用観測 105件　例 1174
- 必要 `R notice_reads`　専用観測 105件　例 1174
- 必要 `R notices`　専用観測 105件　例 1174
- 必要 `R portal_members`　専用観測 105件　例 1174
- 許可 `R asset_routes`　未観測 0件

<a id="op-766"></a>
## `GET /api/apis`

影響先　REQ-008/AC-01

成功 44件　拒否 4件　例外 2件
読取専用　公開仕様との照合 44 回。配列の要素 40 件。識別子の重複検査 40 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　他の試験で同じ操作を観測 46件　例 161
- 必要 `R assets`　他の試験で同じ操作を観測 44件　例 161
- 必要 `R directory_tree`　他の試験で同じ操作を観測 46件　例 161
- 必要 `R portal_members`　他の試験で同じ操作を観測 46件　例 161
- 許可 `R asset_routes`　他の試験で同じ操作を観測 44件　例 161

<a id="op-779"></a>
## `GET /api/catalog-page`

影響先　REQ-008/AC-01、REQ-024/AC-01、REQ-024/AC-02、REQ-024/AC-08、REQ-024/AC-09、REQ-038/AC-01、REQ-038/AC-02

成功 101件　拒否 4件　例外 1件
読取専用　公開仕様との照合 101 回。配列の要素 147 件。識別子の重複検査 83 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R access_rights`　他の試験で同じ操作を観測 18件　例 269
- 必要 `R affiliations`　他の試験で同じ操作を観測 103件　例 269
- 必要 `R assets`　他の試験で同じ操作を観測 101件　例 269
- 必要 `R audit_events`　他の試験で同じ操作を観測 22件　例 269
- 必要 `R directory_tree`　他の試験で同じ操作を観測 103件　例 269
- 必要 `R portal_members`　他の試験で同じ操作を観測 103件　例 269
- 許可 `R asset_routes`　他の試験で同じ操作を観測 22件　例 269

<a id="op-794"></a>
## `GET /api/catalog-interest`

影響先　REQ-028/AC-03

成功 103件　拒否 45件　例外 2件
読取専用　公開仕様との照合 103 回。配列の要素 10 件。識別子の重複検査 3 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　専用観測 115件　例 477
- 必要 `R assets`　専用観測 103件　例 477
- 必要 `R catalog_activity`　専用観測 104件　例 477
- 必要 `R directory_tree`　専用観測 147件　例 477
- 必要 `R portal_member_profiles`　専用観測 3件　例 477
- 必要 `R portal_members`　専用観測 115件　例 477
- 許可 `R asset_routes`　未観測 0件

<a id="op-809"></a>
## `PUT /api/workspace/units/{key}/state`

影響先　REQ-004/AC-02、REQ-028/AC-03、REQ-059/AC-02

成功 32件　拒否 6件　例外 2件
- 必要 `C audit_events`　専用観測 32件　例 68
- 必要 `C directory_tree`　他の試験で同じ操作を観測 1件　例 1990
- 必要 `C stop_reasons`　専用観測 16件　例 68
- 必要 `R affiliations`　専用観測 36件　例 68
- 必要 `R directory_tree`　専用観測 36件　例 68
- 必要 `R portal_members`　専用観測 36件　例 68
- 必要 `U directory_tree`　専用観測 23件　例 68
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-824"></a>
## `GET /api/chat`

影響先　REQ-028/AC-03、REQ-033/AC-01

成功 11件　拒否 5件　例外 1件
- 必要 `C catalog_activity`　他の試験で同じ操作を観測 3件　例 421
- 必要 `R affiliations`　他の試験で同じ操作を観測 14件　例 421
- 必要 `R assets`　他の試験で同じ操作を観測 5件　例 421
- 必要 `R directory_tree`　他の試験で同じ操作を観測 14件　例 421
- 必要 `R portal_members`　他の試験で同じ操作を観測 14件　例 421
- 許可 `R asset_routes`　他の試験で同じ操作を観測 5件　例 421
- 許可 `R catalog_activity`　他の試験で同じ操作を観測 4件　例 421

<a id="op-838"></a>
## `DELETE /api/auth/session`

影響先　REQ-091/AC-07

成功 2件　拒否 1件　例外 1件
読取専用　公開仕様との照合 2 回。配列の要素 0 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。

<a id="op-846"></a>
## `GET /api/config`

影響先　REQ-078/AC-03

成功 3件　拒否 1件　例外 1件
読取専用　公開仕様との照合 3 回。配列の要素 0 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。

<a id="op-854"></a>
## `PUT /api/apis/{key}/traffic-limits/{environment}`

影響先　REQ-043/AC-02

拒否 5件　例外 1件　成功 10件
- 必要 `C audit_events`　専用観測 10件　例 1911
- 必要 `C upstream_limits`　専用観測 8件　例 1911
- 必要 `D upstream_limits`　専用観測 1件　例 6639
- 必要 `R affiliations`　専用観測 12件　例 1911
- 必要 `R assets`　専用観測 12件　例 1911
- 必要 `R directory_tree`　専用観測 12件　例 1911
- 必要 `R portal_members`　専用観測 12件　例 1911
- 必要 `R upstream_limits`　専用観測 10件　例 1911
- 必要 `U upstream_limits`　専用観測 1件　例 6638
- 許可 `R asset_routes`　専用観測 12件　例 1911

<a id="op-871"></a>
## `PUT /api/apis/{key}/policy`

影響先　REQ-061/AC-02

成功 17件　拒否 7件　例外 1件
- 必要 `C audit_events`　他の試験で同じ操作を観測 17件　例 78
- 必要 `R affiliations`　他の試験で同じ操作を観測 21件　例 78
- 必要 `R assets`　他の試験で同じ操作を観測 21件　例 78
- 必要 `R directory_tree`　他の試験で同じ操作を観測 21件　例 78
- 必要 `R portal_members`　他の試験で同じ操作を観測 21件　例 78
- 必要 `U assets`　他の試験で同じ操作を観測 16件　例 78
- 許可 `R asset_routes`　他の試験で同じ操作を観測 21件　例 78

<a id="op-885"></a>
## `PUT /api/publication-policy`

影響先　REQ-106/AC-01

拒否 18件　例外 2件　成功 20件
- 必要 `C audit_events`　他の試験で同じ操作を観測 20件　例 2306
- 必要 `C directory_tree`　他の試験で同じ操作を観測 13件　例 2306
- 必要 `R affiliations`　他の試験で同じ操作を観測 36件　例 2306
- 必要 `R directory_tree`　他の試験で同じ操作を観測 36件　例 2306
- 必要 `R portal_members`　他の試験で同じ操作を観測 36件　例 2306
- 必要 `U directory_tree`　他の試験で同じ操作を観測 7件　例 2554
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-899"></a>
## `PUT /api/inquiries/{inquiry_id}/confirmation`

影響先　REQ-016/AC-02、REQ-017/AC-01、REQ-035/AC-01、REQ-067/AC-01、REQ-094/AC-04、REQ-094/AC-06

成功 4件　拒否 8件　例外 1件
- 必要 `C audit_events`　他の試験で同じ操作を観測 3件　例 1262
- 必要 `R affiliations`　他の試験で同じ操作を観測 10件　例 1262
- 必要 `R directory_tree`　他の試験で同じ操作を観測 10件　例 1262
- 必要 `R inquiries`　他の試験で同じ操作を観測 9件　例 1262
- 必要 `R portal_members`　他の試験で同じ操作を観測 10件　例 1262
- 必要 `U inquiries`　他の試験で同じ操作を観測 3件　例 1262
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-913"></a>
## `PUT /api/provider-inquiries/{inquiry_id}/confirmation`

影響先　REQ-067/AC-04

拒否 5件　例外 1件　成功 1件
- 必要 `C audit_events`　他の試験で同じ操作を観測 1件　例 2448
- 必要 `R affiliations`　他の試験で同じ操作を観測 4件　例 1582
- 必要 `R directory_tree`　他の試験で同じ操作を観測 4件　例 1582
- 必要 `R portal_members`　他の試験で同じ操作を観測 4件　例 1582
- 必要 `R provider_inquiries`　他の試験で同じ操作を観測 3件　例 2447
- 必要 `U provider_inquiries`　他の試験で同じ操作を観測 1件　例 2448
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-927"></a>
## `GET /api/dashboard/active-entitlements`

影響先　REQ-028/AC-06

成功 19件　拒否 5件　例外 1件
読取専用　公開仕様との照合 19 回。配列の要素 0 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R access_rights`　他の試験で同じ操作を観測 19件　例 31
- 必要 `R affiliations`　他の試験で同じ操作を観測 22件　例 31
- 必要 `R assets`　他の試験で同じ操作を観測 19件　例 31
- 必要 `R credential_rules`　他の試験で同じ操作を観測 17件　例 31
- 必要 `R directory_tree`　他の試験で同じ操作を観測 22件　例 31
- 必要 `R portal_members`　他の試験で同じ操作を観測 22件　例 31
- 必要 `R scoped_operation_rules`　他の試験で同じ操作を観測 17件　例 31
- 許可 `R asset_routes`　他の試験で同じ操作を観測 19件　例 31

<a id="op-943"></a>
## `GET /api/dashboard`

影響先　REQ-078/AC-03

拒否 3件　成功 3件　例外 1件
読取専用　公開仕様との照合 3 回。配列の要素 0 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R access_rights`　他の試験で同じ操作を観測 3件　例 1194
- 必要 `R affiliations`　他の試験で同じ操作を観測 3件　例 1194
- 必要 `R assets`　他の試験で同じ操作を観測 3件　例 1194
- 必要 `R directory_tree`　他の試験で同じ操作を観測 4件　例 1121
- 必要 `R invocation_logs`　他の試験で同じ操作を観測 3件　例 1194
- 必要 `R notice_reads`　他の試験で同じ操作を観測 3件　例 1194
- 必要 `R notices`　他の試験で同じ操作を観測 3件　例 1194
- 必要 `R portal_members`　他の試験で同じ操作を観測 4件　例 1121
- 許可 `R asset_routes`　他の試験で同じ操作を観測 3件　例 1194
- 対象外 `R invocation_units`　部署指定のない集計は現在の権限で絞る

<a id="op-961"></a>
## `POST /api/requests/{key}/{project}/{environment}`

影響先　REQ-047/AC-03、REQ-056/AC-06、REQ-056/AC-07、REQ-106/AC-01

成功 190件　拒否 39件　例外 1件
- 必要 `C audit_events`　他の試験で同じ操作を観測 190件　例 18
- 必要 `R access_rights`　他の試験で同じ操作を観測 226件　例 18
- 必要 `R affiliations`　他の試験で同じ操作を観測 226件　例 18
- 必要 `R assets`　他の試験で同じ操作を観測 226件　例 18
- 必要 `R directory_tree`　他の試験で同じ操作を観測 226件　例 18
- 必要 `R portal_members`　他の試験で同じ操作を観測 226件　例 18
- 必要 `U access_rights`　他の試験で同じ操作を観測 190件　例 18
- 許可 `R asset_routes`　他の試験で同じ操作を観測 226件　例 18

<a id="op-976"></a>
## `POST /api/requests/{key}/{project}/{environment}/{principal}`

影響先　REQ-047/AC-03、REQ-056/AC-06、REQ-106/AC-01

成功 30件　拒否 15件　例外 2件
- 必要 `C audit_events`　他の試験で同じ操作を観測 30件　例 20
- 必要 `R access_rights`　他の試験で同じ操作を観測 43件　例 20
- 必要 `R affiliations`　他の試験で同じ操作を観測 43件　例 20
- 必要 `R assets`　他の試験で同じ操作を観測 43件　例 20
- 必要 `R directory_tree`　他の試験で同じ操作を観測 43件　例 20
- 必要 `R portal_members`　他の試験で同じ操作を観測 43件　例 20
- 必要 `U access_rights`　他の試験で同じ操作を観測 30件　例 20
- 許可 `R asset_routes`　他の試験で同じ操作を観測 43件　例 20

<a id="op-991"></a>
## `POST /api/apis/{key}/publication-decisions`

影響先　REQ-008/AC-01、REQ-040/AC-03、REQ-106/AC-01

成功 263件　拒否 29件　例外 7件
- 必要 `C audit_events`　専用観測 263件　例 11
- 必要 `C spec_releases`　専用観測 244件　例 11
- 必要 `R affiliations`　専用観測 295件　例 11
- 必要 `R assets`　専用観測 295件　例 11
- 必要 `R directory_tree`　専用観測 295件　例 11
- 必要 `R portal_members`　専用観測 295件　例 11
- 必要 `R spec_releases`　専用観測 250件　例 11
- 必要 `U assets`　専用観測 263件　例 11
- 許可 `R asset_routes`　専用観測 295件　例 11

<a id="op-1007"></a>
## `DELETE /api/apis/{key}`

影響先　REQ-050/AC-02、REQ-052/AC-01

成功 6件　拒否 4件　例外 1件
- 必要 `C audit_events`　専用観測 6件　例 152
- 必要 `R access_rights`　専用観測 6件　例 152
- 必要 `R affiliations`　専用観測 8件　例 152
- 必要 `R assets`　専用観測 8件　例 152
- 必要 `R directory_tree`　専用観測 8件　例 152
- 必要 `R portal_members`　専用観測 8件　例 152
- 必要 `U access_rights`　専用観測 2件　例 1146
- 必要 `U assets`　専用観測 6件　例 152
- 必要 `U provider_inquiries`　他の試験で同じ操作を観測 1件　例 2467
- 許可 `R asset_routes`　専用観測 8件　例 152
- 許可 `R provider_inquiries`　専用観測 6件　例 152

<a id="op-1025"></a>
## `DELETE /api/workspace/units/{key}`

影響先　REQ-068/AC-01

拒否 10件　例外 1件　成功 8件
- 必要 `C audit_events`　他の試験で同じ操作を観測 7件　例 1998
- 必要 `C credential_rules`　他の試験で同じ操作を観測 1件　例 1998
- 必要 `C directory_tree`　他の試験で同じ操作を観測 6件　例 1998
- 必要 `D credential_rules`　他の試験で同じ操作を観測 1件　例 1998
- 必要 `D scoped_operation_rules`　他の試験で同じ操作を観測 1件　例 1998
- 必要 `R access_rights`　他の試験で同じ操作を観測 8件　例 1998
- 必要 `R affiliations`　専用観測 16件　例 1998
- 必要 `R alert_rules`　他の試験で同じ操作を観測 8件　例 1998
- 必要 `R api_keys`　他の試験で同じ操作を観測 8件　例 1998
- 必要 `R assets`　専用観測 9件　例 1998
- 必要 `R credential_rules`　他の試験で同じ操作を観測 8件　例 1998
- 必要 `R directory_tree`　専用観測 16件　例 1998
- 必要 `R portal_members`　専用観測 16件　例 1998
- 必要 `R scoped_operation_rules`　他の試験で同じ操作を観測 8件　例 1998
- 必要 `U credential_rules`　他の試験で同じ操作を観測 1件　例 1998
- 必要 `U directory_tree`　他の試験で同じ操作を観測 7件　例 1998
- 許可 `R asset_routes`　専用観測 9件　例 1998
- 対象外 `U assets`　参照中の商品があれば移管先なしの廃止は拒否される

<a id="op-1050"></a>
## `GET /api/apis/{key}`

影響先　REQ-008/AC-01、REQ-028/AC-03、REQ-042/AC-03、REQ-049/AC-02、REQ-055/AC-03、REQ-092/AC-03、REQ-106/AC-01

成功 291件　拒否 9件　例外 1件
- 必要 `C catalog_activity`　専用観測 2件　例 5780
- 必要 `R access_rights`　専用観測 297件　例 59
- 必要 `R affiliations`　専用観測 298件　例 59
- 必要 `R assets`　専用観測 298件　例 59
- 必要 `R audit_events`　他の試験で同じ操作を観測 57件　例 984
- 必要 `R credential_rules`　専用観測 291件　例 59
- 必要 `R directory_tree`　専用観測 298件　例 59
- 必要 `R portal_member_profiles`　他の試験で同じ操作を観測 22件　例 6170
- 必要 `R portal_members`　専用観測 298件　例 59
- 必要 `R scoped_operation_rules`　専用観測 291件　例 59
- 必要 `R spec_releases`　専用観測 291件　例 59
- 許可 `R asset_routes`　専用観測 298件　例 59
- 許可 `R catalog_activity`　専用観測 2件　例 5780

<a id="op-1070"></a>
## `GET /api/metric-dimensions`

影響先　REQ-078/AC-03

拒否 3件　例外 1件　成功 1件
読取専用　公開仕様との照合 1 回。配列の要素 1 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　他の試験で同じ操作を観測 2件　例 2170
- 必要 `R assets`　他の試験で同じ操作を観測 1件　例 2171
- 必要 `R directory_tree`　他の試験で同じ操作を観測 2件　例 2170
- 必要 `R invocation_logs`　他の試験で同じ操作を観測 1件　例 2171
- 必要 `R invocation_units`　他の試験で同じ操作を観測 1件　例 2171
- 必要 `R portal_members`　他の試験で同じ操作を観測 2件　例 2170
- 許可 `R asset_routes`　未観測 0件

<a id="op-1085"></a>
## `GET /api/access-logs/download`

影響先　REQ-043/AC-03、REQ-057/AC-02

成功 24件　拒否 7件　例外 1件
読取専用　公開仕様との照合 24 回。配列の要素 288 件。識別子の重複検査 288 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　他の試験で同じ操作を観測 29件　例 1193
- 必要 `R directory_tree`　他の試験で同じ操作を観測 29件　例 1193
- 必要 `R invocation_logs`　他の試験で同じ操作を観測 24件　例 1193
- 必要 `R invocation_units`　他の試験で同じ操作を観測 8件　例 2169
- 必要 `R portal_members`　他の試験で同じ操作を観測 29件　例 1193
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-1099"></a>
## `PUT /api/apis/{key}`

影響先　REQ-008/AC-01、REQ-041/AC-02、REQ-054/AC-01、REQ-055/AC-03、REQ-106/AC-02、REQ-106/AC-03

拒否 13件　成功 36件　例外 3件
- 必要 `C asset_routes`　他の試験で同じ操作を観測 1件　例 181
- 必要 `C audit_events`　他の試験で同じ操作を観測 36件　例 151
- 必要 `C spec_releases`　他の試験で同じ操作を観測 1件　例 2002
- 必要 `R access_rights`　他の試験で同じ操作を観測 15件　例 1052
- 必要 `R affiliations`　専用観測 48件　例 150
- 必要 `R asset_routes`　専用観測 48件　例 150
- 必要 `R assets`　専用観測 48件　例 150
- 必要 `R directory_tree`　専用観測 48件　例 150
- 必要 `R portal_members`　専用観測 48件　例 150
- 必要 `R spec_releases`　他の試験で同じ操作を観測 11件　例 1139
- 必要 `U access_rights`　他の試験で同じ操作を観測 8件　例 1139
- 必要 `U assets`　他の試験で同じ操作を観測 31件　例 151

<a id="op-1118"></a>
## `POST /api/auth/token`

影響先　REQ-091/AC-07

拒否 9件　成功 17件　例外 1件
- 必要 `C audit_events`　専用観測 17件　例 531
- 必要 `C credential_leases`　専用観測 5件　例 596
- 必要 `R access_rights`　専用観測 6件　例 5677
- 必要 `R affiliations`　専用観測 8件　例 596
- 必要 `R api_keys`　専用観測 23件　例 529
- 必要 `R assets`　他の試験で同じ操作を観測 2件　例 596
- 必要 `R credential_leases`　専用観測 8件　例 596
- 必要 `R credential_rules`　専用観測 17件　例 531
- 必要 `R directory_tree`　専用観測 17件　例 531
- 必要 `R portal_members`　専用観測 8件　例 596
- 必要 `U credential_leases`　専用観測 3件　例 5681
- 許可 `R asset_routes`　他の試験で同じ操作を観測 2件　例 596

<a id="op-1137"></a>
## `GET /api/inquiries`

影響先　REQ-094/AC-01、REQ-094/AC-03、REQ-094/AC-06、REQ-094/AC-09

成功 99件　拒否 16件　例外 1件
読取専用　公開仕様との照合 99 回。配列の要素 68 件。識別子の重複検査 68 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　専用観測 113件　例 437
- 必要 `R directory_tree`　専用観測 113件　例 437
- 必要 `R inquiries`　専用観測 99件　例 437
- 必要 `R portal_member_profiles`　専用観測 21件　例 442
- 必要 `R portal_members`　専用観測 113件　例 437
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-1151"></a>
## `GET /api/credential-limits/{kind}/{key}`

影響先　REQ-078/AC-03

拒否 3件　例外 1件　成功 8件
読取専用　公開仕様との照合 8 回。配列の要素 0 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R access_rights`　他の試験で同じ操作を観測 7件　例 7886
- 必要 `R affiliations`　他の試験で同じ操作を観測 9件　例 1421
- 必要 `R assets`　他の試験で同じ操作を観測 1件　例 2017
- 必要 `R credential_rules`　他の試験で同じ操作を観測 8件　例 2017
- 必要 `R directory_tree`　他の試験で同じ操作を観測 9件　例 1421
- 必要 `R portal_members`　他の試験で同じ操作を観測 9件　例 1421
- 許可 `R asset_routes`　他の試験で同じ操作を観測 1件　例 2017

<a id="op-1166"></a>
## `GET /api/apis/{key}/operation-policy`

影響先　REQ-048/AC-01

拒否 4件　例外 1件　成功 16件
読取専用　公開仕様との照合 16 回。配列の要素 42 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R access_rights`　専用観測 16件　例 2043
- 必要 `R affiliations`　専用観測 18件　例 1413
- 必要 `R assets`　専用観測 18件　例 1413
- 必要 `R credential_rules`　他の試験で同じ操作を観測 10件　例 2043
- 必要 `R directory_tree`　専用観測 18件　例 1413
- 必要 `R portal_member_profiles`　専用観測 16件　例 2043
- 必要 `R portal_members`　専用観測 18件　例 1413
- 必要 `R scoped_operation_rules`　専用観測 6件　例 2070
- 許可 `R asset_routes`　専用観測 18件　例 1413

<a id="op-1183"></a>
## `GET /api/guide-videos/{edition}`

影響先　REQ-022/AC-05

拒否 14件　成功 10件　例外 6件
読取専用　公開仕様との照合 10 回。配列の要素 0 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　他の試験で同じ操作を観測 26件　例 1292
- 必要 `R directory_tree`　他の試験で同じ操作を観測 26件　例 1292
- 必要 `R portal_members`　他の試験で同じ操作を観測 26件　例 1292
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-1195"></a>
## `GET /api/guide-videos`

影響先　REQ-022/AC-05

拒否 8件　成功 3件　例外 3件
読取専用　公開仕様との照合 3 回。配列の要素 5 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　他の試験で同じ操作を観測 10件　例 1291
- 必要 `R directory_tree`　他の試験で同じ操作を観測 10件　例 1291
- 必要 `R portal_members`　他の試験で同じ操作を観測 10件　例 1291
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-1207"></a>
## `GET /api/health`

影響先　REQ-078/AC-03

成功 2件　拒否 1件　例外 1件
読取専用　公開仕様との照合 2 回。配列の要素 0 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。

<a id="op-1215"></a>
## `GET /api/notifications`

影響先　REQ-032/AC-02、REQ-062/AC-01

拒否 3件　例外 1件　成功 19件
読取専用　公開仕様との照合 19 回。配列の要素 19 件。識別子の重複検査 19 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　専用観測 20件　例 1540
- 必要 `R directory_tree`　専用観測 20件　例 1540
- 必要 `R notice_reads`　専用観測 19件　例 6936
- 必要 `R notices`　専用観測 19件　例 6936
- 必要 `R portal_members`　専用観測 20件　例 1540
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-1229"></a>
## `GET /api/inquiry-board`

影響先　REQ-016/AC-02、REQ-017/AC-01、REQ-035/AC-01、REQ-067/AC-01、REQ-094/AC-04、REQ-094/AC-06

拒否 10件　例外 1件　成功 36件
読取専用　公開仕様との照合 36 回。配列の要素 0 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　専用観測 43件　例 1528
- 必要 `R directory_tree`　専用観測 43件　例 1528
- 必要 `R inquiries`　専用観測 36件　例 4867
- 必要 `R portal_members`　専用観測 43件　例 1528
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-1242"></a>
## `POST /api/members`

影響先　REQ-063/AC-01

成功 37件　拒否 13件　例外 4件
- 必要 `C audit_events`　専用観測 37件　例 682
- 必要 `C portal_member_profiles`　専用観測 37件　例 682
- 必要 `C portal_members`　専用観測 37件　例 682
- 必要 `R affiliations`　専用観測 50件　例 682
- 必要 `R directory_tree`　専用観測 50件　例 682
- 必要 `R portal_members`　専用観測 50件　例 682
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-1256"></a>
## `POST /api/credentials`

影響先　REQ-001/AC-01、REQ-006/AC-01、REQ-011/AC-01、REQ-037/AC-01、REQ-041/AC-01

拒否 20件　成功 116件　例外 2件
- 必要 `C api_keys`　専用観測 116件　例 177
- 必要 `C audit_events`　専用観測 116件　例 177
- 必要 `C credential_leases`　専用観測 102件　例 177
- 必要 `R access_rights`　専用観測 130件　例 177
- 必要 `R affiliations`　専用観測 133件　例 177
- 必要 `R assets`　専用観測 130件　例 177
- 必要 `R credential_leases`　専用観測 102件　例 177
- 必要 `R credential_rules`　専用観測 120件　例 177
- 必要 `R directory_tree`　専用観測 134件　例 124
- 必要 `R portal_member_profiles`　他の試験で同じ操作を観測 3件　例 7016
- 必要 `R portal_members`　専用観測 133件　例 177
- 許可 `R asset_routes`　専用観測 130件　例 177
- 対象外 `U credential_leases`　新規キーだけを使うため既存枠は更新しない

<a id="op-1276"></a>
## `POST /api/keys`

影響先　REQ-091/AC-07

成功 19件　拒否 4件　例外 1件
- 必要 `C api_keys`　他の試験で同じ操作を観測 19件　例 138
- 必要 `C audit_events`　他の試験で同じ操作を観測 19件　例 138
- 必要 `R access_rights`　他の試験で同じ操作を観測 10件　例 525
- 必要 `R affiliations`　他の試験で同じ操作を観測 20件　例 138
- 必要 `R assets`　他の試験で同じ操作を観測 11件　例 525
- 必要 `R directory_tree`　他の試験で同じ操作を観測 20件　例 138
- 必要 `R portal_members`　他の試験で同じ操作を観測 20件　例 138
- 許可 `R asset_routes`　他の試験で同じ操作を観測 11件　例 525

<a id="op-1291"></a>
## `GET /api/key-assets`

影響先　REQ-018/AC-01

拒否 2件　例外 1件　成功 2件
読取専用　公開仕様との照合 2 回。配列の要素 2 件。識別子の重複検査 2 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R access_rights`　他の試験で同じ操作を観測 2件　例 7157
- 必要 `R affiliations`　他の試験で同じ操作を観測 2件　例 7157
- 必要 `R assets`　他の試験で同じ操作を観測 2件　例 7157
- 必要 `R directory_tree`　他の試験で同じ操作を観測 2件　例 7157
- 必要 `R portal_members`　他の試験で同じ操作を観測 2件　例 7157
- 許可 `R asset_routes`　他の試験で同じ操作を観測 2件　例 7157

<a id="op-1305"></a>
## `GET /api/keys`

影響先　REQ-018/AC-04

成功 30件　拒否 2件　例外 1件
読取専用　公開仕様との照合 30 回。配列の要素 27 件。識別子の重複検査 27 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　他の試験で同じ操作を観測 30件　例 572
- 必要 `R api_keys`　他の試験で同じ操作を観測 30件　例 572
- 必要 `R directory_tree`　他の試験で同じ操作を観測 30件　例 572
- 必要 `R portal_members`　他の試験で同じ操作を観測 30件　例 572
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-1318"></a>
## `GET /api/members`

影響先　REQ-063/AC-01

拒否 74件　成功 100件　例外 4件
読取専用　公開仕様との照合 100 回。配列の要素 547 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　他の試験で同じ操作を観測 46件　例 390
- 必要 `R directory_tree`　他の試験で同じ操作を観測 110件　例 390
- 必要 `R portal_member_profiles`　他の試験で同じ操作を観測 98件　例 392
- 必要 `R portal_members`　他の試験で同じ操作を観測 110件　例 390
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-1331"></a>
## `GET /api/provider-inquiries`

影響先　REQ-067/AC-04

拒否 4件　例外 2件　成功 21件
読取専用　公開仕様との照合 21 回。配列の要素 11 件。識別子の重複検査 11 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　専用観測 24件　例 1562
- 必要 `R assets`　専用観測 10件　例 2434
- 必要 `R directory_tree`　専用観測 24件　例 1562
- 必要 `R portal_members`　専用観測 24件　例 1562
- 必要 `R provider_inquiries`　専用観測 21件　例 2419
- 許可 `R asset_routes`　未観測 0件

<a id="op-1345"></a>
## `POST /api/demo/{persona}`

影響先　REQ-078/AC-03

成功 1068件　拒否 3件　例外 1件
読取専用　公開仕様との照合 1068 回。配列の要素 0 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R portal_members`　他の試験で同じ操作を観測 19件　例 683

<a id="op-1354"></a>
## `GET /api/access-logs/dimensions`

影響先　REQ-078/AC-03

拒否 6件　例外 1件　成功 2件
読取専用　公開仕様との照合 2 回。配列の要素 2 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　他の試験で同じ操作を観測 6件　例 1402
- 必要 `R assets`　他の試験で同じ操作を観測 2件　例 6966
- 必要 `R directory_tree`　他の試験で同じ操作を観測 6件　例 1402
- 必要 `R invocation_logs`　他の試験で同じ操作を観測 2件　例 6966
- 必要 `R invocation_units`　他の試験で同じ操作を観測 2件　例 6966
- 必要 `R portal_members`　他の試験で同じ操作を観測 6件　例 1402
- 許可 `R asset_routes`　未観測 0件

<a id="op-1369"></a>
## `GET /api/managed-grants`

影響先　REQ-047/AC-03

拒否 2件　例外 2件　成功 35件
読取専用　公開仕様との照合 35 回。配列の要素 22 件。識別子の重複検査 22 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R access_rights`　他の試験で同じ操作を観測 35件　例 5205
- 必要 `R affiliations`　他の試験で同じ操作を観測 36件　例 5205
- 必要 `R assets`　他の試験で同じ操作を観測 35件　例 5205
- 必要 `R directory_tree`　他の試験で同じ操作を観測 36件　例 5205
- 必要 `R portal_member_profiles`　他の試験で同じ操作を観測 10件　例 5214
- 必要 `R portal_members`　他の試験で同じ操作を観測 36件　例 5205
- 許可 `R asset_routes`　未観測 0件

<a id="op-1384"></a>
## `GET /api/members/{subject}/profile`

影響先　REQ-063/AC-01

拒否 6件　例外 1件　成功 5件
読取専用　公開仕様との照合 5 回。配列の要素 0 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　他の試験で同じ操作を観測 9件　例 1845
- 必要 `R directory_tree`　他の試験で同じ操作を観測 9件　例 1845
- 必要 `R portal_member_profiles`　他の試験で同じ操作を観測 5件　例 1877
- 必要 `R portal_members`　他の試験で同じ操作を観測 9件　例 1845
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-1397"></a>
## `GET /api/management-targets`

影響先　REQ-078/AC-03

成功 4件　拒否 2件　例外 1件
読取専用　公開仕様との照合 4 回。配列の要素 3 件。識別子の重複検査 3 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R access_rights`　他の試験で同じ操作を観測 4件　例 1166
- 必要 `R affiliations`　他の試験で同じ操作を観測 4件　例 1166
- 必要 `R assets`　他の試験で同じ操作を観測 4件　例 1166
- 必要 `R directory_tree`　他の試験で同じ操作を観測 4件　例 1166
- 必要 `R portal_members`　他の試験で同じ操作を観測 4件　例 1166
- 許可 `R asset_routes`　未観測 0件

<a id="op-1411"></a>
## `PUT /api/notifications/{key}/read`

影響先　REQ-078/AC-03

拒否 3件　成功 10件　例外 1件
- 必要 `C notice_reads`　専用観測 8件　例 1172
- 必要 `R affiliations`　専用観測 11件　例 1171
- 必要 `R directory_tree`　専用観測 11件　例 1171
- 必要 `R notice_reads`　専用観測 10件　例 1172
- 必要 `R notices`　専用観測 11件　例 1171
- 必要 `R portal_members`　専用観測 11件　例 1171
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-1425"></a>
## `GET /api/me`

影響先　REQ-028/AC-03、REQ-061/AC-01

成功 1030件　拒否 8件　例外 1件
- 必要 `C catalog_activity`　他の試験で同じ操作を観測 150件　例 16
- 必要 `R affiliations`　他の試験で同じ操作を観測 134件　例 16
- 必要 `R directory_tree`　他の試験で同じ操作を観測 1033件　例 16
- 必要 `R portal_members`　他の試験で同じ操作を観測 135件　例 16
- 許可 `R catalog_activity`　他の試験で同じ操作を観測 1030件　例 16
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-1438"></a>
## `GET /api/metrics`

影響先　REQ-005/AC-02

成功 8件　拒否 4件　例外 1件
読取専用　公開仕様との照合 8 回。配列の要素 1042 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　他の試験で同じ操作を観測 10件　例 1195
- 必要 `R directory_tree`　他の試験で同じ操作を観測 10件　例 1195
- 必要 `R invocation_logs`　他の試験で同じ操作を観測 8件　例 1195
- 必要 `R invocation_units`　他の試験で同じ操作を観測 2件　例 2165
- 必要 `R portal_members`　他の試験で同じ操作を観測 10件　例 1195
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-1452"></a>
## `GET /api/metrics/monthly`

影響先　REQ-091/AC-08

拒否 5件　例外 1件　成功 6件
読取専用　公開仕様との照合 6 回。配列の要素 0 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　他の試験で同じ操作を観測 9件　例 1680
- 必要 `R directory_tree`　他の試験で同じ操作を観測 9件　例 1680
- 必要 `R invocation_logs`　他の試験で同じ操作を観測 6件　例 1896
- 必要 `R invocation_units`　他の試験で同じ操作を観測 2件　例 2021
- 必要 `R portal_members`　他の試験で同じ操作を観測 9件　例 1680
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-1466"></a>
## `GET /api/me/profile`

影響先　REQ-078/AC-03

拒否 4件　例外 1件　成功 16件
読取専用　公開仕様との照合 16 回。配列の要素 0 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　専用観測 16件　例 1843
- 必要 `R directory_tree`　専用観測 17件　例 1843
- 必要 `R portal_member_profiles`　専用観測 16件　例 1843
- 必要 `R portal_members`　専用観測 17件　例 1843
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-1479"></a>
## `POST /api/credentials/{key_id}/token-exchange`

影響先　REQ-091/AC-07

拒否 9件　成功 9件　例外 1件
- 必要 `C audit_events`　他の試験で同じ操作を観測 9件　例 552
- 必要 `C credential_leases`　他の試験で同じ操作を観測 1件　例 552
- 必要 `R access_rights`　他の試験で同じ操作を観測 3件　例 7284
- 必要 `R affiliations`　他の試験で同じ操作を観測 11件　例 551
- 必要 `R api_keys`　他の試験で同じ操作を観測 11件　例 551
- 必要 `R assets`　他の試験で同じ操作を観測 3件　例 1978
- 必要 `R credential_leases`　他の試験で同じ操作を観測 9件　例 552
- 必要 `R credential_rules`　他の試験で同じ操作を観測 9件　例 552
- 必要 `R directory_tree`　他の試験で同じ操作を観測 11件　例 551
- 必要 `R portal_members`　他の試験で同じ操作を観測 11件　例 551
- 必要 `U credential_leases`　他の試験で同じ操作を観測 1件　例 1980
- 許可 `R asset_routes`　他の試験で同じ操作を観測 3件　例 1978

<a id="op-1498"></a>
## `POST /api/auth/session`

影響先　REQ-091/AC-07

成功 1件　拒否 4件　例外 2件
読取専用　公開仕様との照合 1 回。配列の要素 0 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。

<a id="op-1506"></a>
## `GET /api/credentials/options`

影響先　REQ-006/AC-01

成功 19件　拒否 4件　例外 1件
読取専用　公開仕様との照合 19 回。配列の要素 50 件。識別子の重複検査 22 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R access_rights`　他の試験で同じ操作を観測 19件　例 568
- 必要 `R affiliations`　他の試験で同じ操作を観測 21件　例 568
- 必要 `R assets`　他の試験で同じ操作を観測 19件　例 568
- 必要 `R credential_rules`　他の試験で同じ操作を観測 19件　例 568
- 必要 `R directory_tree`　他の試験で同じ操作を観測 21件　例 568
- 必要 `R portal_member_profiles`　他の試験で同じ操作を観測 19件　例 568
- 必要 `R portal_members`　他の試験で同じ操作を観測 21件　例 568
- 許可 `R asset_routes`　他の試験で同じ操作を観測 19件　例 568

<a id="op-1522"></a>
## `POST /api/credentials/{key_id}/token`

影響先　REQ-011/AC-01、REQ-041/AC-01

拒否 3件　成功 8件　例外 1件
- 必要 `C audit_events`　他の試験で同じ操作を観測 8件　例 507
- 必要 `C credential_leases`　他の試験で同じ操作を観測 1件　例 1977
- 必要 `R access_rights`　他の試験で同じ操作を観測 1件　例 7296
- 必要 `R affiliations`　他の試験で同じ操作を観測 8件　例 507
- 必要 `R api_keys`　他の試験で同じ操作を観測 8件　例 507
- 必要 `R assets`　他の試験で同じ操作を観測 2件　例 661
- 必要 `R credential_leases`　他の試験で同じ操作を観測 8件　例 507
- 必要 `R credential_rules`　他の試験で同じ操作を観測 8件　例 507
- 必要 `R directory_tree`　他の試験で同じ操作を観測 8件　例 507
- 必要 `R portal_members`　他の試験で同じ操作を観測 8件　例 507
- 必要 `U credential_leases`　他の試験で同じ操作を観測 2件　例 508
- 許可 `R asset_routes`　他の試験で同じ操作を観測 2件　例 661

<a id="op-1541"></a>
## `POST /api/definition-preview`

影響先　REQ-042/AC-02

成功 14件　拒否 31件　例外 1件
読取専用　公開仕様との照合 14 回。配列の要素 0 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　他の試験で同じ操作を観測 42件　例 940
- 必要 `R directory_tree`　他の試験で同じ操作を観測 42件　例 940
- 必要 `R portal_members`　他の試験で同じ操作を観測 42件　例 940
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-1553"></a>
## `POST /api/apis/{key}/change-preview`

影響先　REQ-041/AC-02、REQ-050/AC-03、REQ-054/AC-01

成功 4件　拒否 8件　例外 2件
読取専用　公開仕様との照合 4 回。配列の要素 2 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R access_rights`　他の試験で同じ操作を観測 4件　例 156
- 必要 `R affiliations`　他の試験で同じ操作を観測 10件　例 156
- 必要 `R assets`　他の試験で同じ操作を観測 10件　例 156
- 必要 `R directory_tree`　他の試験で同じ操作を観測 10件　例 156
- 必要 `R portal_members`　他の試験で同じ操作を観測 10件　例 156
- 許可 `R asset_routes`　他の試験で同じ操作を観測 10件　例 156

<a id="op-1567"></a>
## `POST /api/tag-preview`

影響先　REQ-008/AC-04

成功 103件　拒否 37件　例外 1件
読取専用　公開仕様との照合 103 回。配列の要素 102 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　他の試験で同じ操作を観測 9件　例 320
- 必要 `R directory_tree`　他の試験で同じ操作を観測 105件　例 320
- 必要 `R portal_members`　他の試験で同じ操作を観測 9件　例 320
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-1579"></a>
## `GET /api/provider-inquiries/{inquiry_id}`

影響先　REQ-067/AC-04

拒否 12件　例外 2件　成功 9件
読取専用　公開仕様との照合 9 回。配列の要素 0 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　他の試験で同じ操作を観測 20件　例 1566
- 必要 `R assets`　他の試験で同じ操作を観測 6件　例 2436
- 必要 `R directory_tree`　他の試験で同じ操作を観測 20件　例 1566
- 必要 `R portal_members`　他の試験で同じ操作を観測 20件　例 1566
- 必要 `R provider_inquiries`　他の試験で同じ操作を観測 19件　例 2416
- 許可 `R asset_routes`　他の試験で同じ操作を観測 6件　例 2436

<a id="op-1593"></a>
## `GET /api/provider-inquiries/{inquiry_id}/assignment`

影響先　REQ-067/AC-04

拒否 5件　例外 2件　成功 1件
読取専用　公開仕様との照合 1 回。配列の要素 2 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　他の試験で同じ操作を観測 5件　例 1570
- 必要 `R assets`　他の試験で同じ操作を観測 2件　例 2428
- 必要 `R directory_tree`　他の試験で同じ操作を観測 5件　例 1570
- 必要 `R portal_member_profiles`　他の試験で同じ操作を観測 1件　例 2428
- 必要 `R portal_members`　他の試験で同じ操作を観測 5件　例 1570
- 必要 `R provider_inquiries`　他の試験で同じ操作を観測 3件　例 2428
- 許可 `R asset_routes`　他の試験で同じ操作を観測 2件　例 2428

<a id="op-1608"></a>
## `GET /api/publication-requests`

影響先　REQ-008/AC-01、REQ-008/AC-03、REQ-008/AC-04、REQ-022/AC-01、REQ-024/AC-10、REQ-031/AC-01、REQ-055/AC-01、REQ-055/AC-02、REQ-106/AC-01

拒否 2件　例外 1件　成功 30件
読取専用　公開仕様との照合 30 回。配列の要素 28 件。識別子の重複検査 28 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　他の試験で同じ操作を観測 30件　例 2556
- 必要 `R assets`　他の試験で同じ操作を観測 30件　例 2556
- 必要 `R directory_tree`　他の試験で同じ操作を観測 30件　例 2556
- 必要 `R portal_members`　他の試験で同じ操作を観測 30件　例 2556
- 許可 `R asset_routes`　他の試験で同じ操作を観測 30件　例 2556

<a id="op-1621"></a>
## `PUT /api/apis/{key}/publication`

影響先　REQ-008/AC-01、REQ-106/AC-01

成功 276件　拒否 6件　例外 2件
- 必要 `C audit_events`　他の試験で同じ操作を観測 274件　例 9
- 必要 `R affiliations`　他の試験で同じ操作を観測 281件　例 9
- 必要 `R assets`　他の試験で同じ操作を観測 281件　例 9
- 必要 `R directory_tree`　他の試験で同じ操作を観測 281件　例 9
- 必要 `R portal_members`　他の試験で同じ操作を観測 281件　例 9
- 必要 `U assets`　他の試験で同じ操作を観測 274件　例 9
- 許可 `R asset_routes`　他の試験で同じ操作を観測 281件　例 9

<a id="op-1635"></a>
## `GET /api/apis/{key}/policy`

影響先　REQ-002/AC-01、REQ-044/AC-01、REQ-051/AC-01

拒否 68件　成功 68件　例外 1件
読取専用　公開仕様との照合 68 回。配列の要素 5 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　他の試験で同じ操作を観測 6件　例 397
- 必要 `R assets`　他の試験で同じ操作を観測 134件　例 397
- 必要 `R directory_tree`　他の試験で同じ操作を観測 6件　例 397
- 必要 `R portal_members`　他の試験で同じ操作を観測 6件　例 397
- 許可 `R asset_routes`　他の試験で同じ操作を観測 134件　例 397

<a id="op-1648"></a>
## `GET /api/publication-policy`

影響先　REQ-106/AC-01

拒否 2件　例外 1件　成功 5件
読取専用　公開仕様との照合 5 回。配列の要素 14 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　他の試験で同じ操作を観測 5件　例 2551
- 必要 `R directory_tree`　他の試験で同じ操作を観測 5件　例 2551
- 必要 `R portal_members`　他の試験で同じ操作を観測 5件　例 2551
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-1660"></a>
## `POST /api/apis`

影響先　REQ-008/AC-01、REQ-040/AC-03、REQ-054/AC-01、REQ-055/AC-03、REQ-106/AC-01

成功 398件　拒否 95件　例外 3件
- 必要 `C asset_routes`　専用観測 398件　例 8
- 必要 `C assets`　専用観測 398件　例 8
- 必要 `C audit_events`　専用観測 398件　例 8
- 必要 `R affiliations`　専用観測 364件　例 8
- 必要 `R asset_routes`　専用観測 403件　例 8
- 必要 `R assets`　他の試験で同じ操作を観測 6件　例 49
- 必要 `R directory_tree`　専用観測 428件　例 8
- 必要 `R portal_members`　専用観測 364件　例 8
- 必要 `U assets`　他の試験で同じ操作を観測 6件　例 49

<a id="op-1676"></a>
## `DELETE /api/members/{subject}`

影響先　REQ-063/AC-01

拒否 5件　成功 14件　例外 1件
- 必要 `C audit_events`　他の試験で同じ操作を観測 12件　例 1117
- 必要 `C directory_tree`　他の試験で同じ操作を観測 11件　例 1117
- 必要 `C portal_member_profiles`　他の試験で同じ操作を観測 2件　例 5177
- 必要 `C portal_members`　他の試験で同じ操作を観測 2件　例 5177
- 必要 `R affiliations`　他の試験で同じ操作を観測 17件　例 1116
- 必要 `R directory_tree`　他の試験で同じ操作を観測 17件　例 1116
- 必要 `R portal_member_profiles`　他の試験で同じ操作を観測 12件　例 1117
- 必要 `R portal_members`　他の試験で同じ操作を観測 17件　例 1116
- 必要 `U directory_tree`　他の試験で同じ操作を観測 1件　例 1985
- 必要 `U portal_member_profiles`　他の試験で同じ操作を観測 10件　例 1117
- 必要 `U portal_members`　他の試験で同じ操作を観測 10件　例 1117
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-1695"></a>
## `PUT /api/inquiries/{inquiry_id}/reply`

影響先　REQ-016/AC-02、REQ-017/AC-01、REQ-035/AC-01、REQ-067/AC-01、REQ-094/AC-04、REQ-094/AC-06

拒否 11件　成功 12件　例外 1件
- 必要 `C audit_events`　他の試験で同じ操作を観測 11件　例 444
- 必要 `R affiliations`　他の試験で同じ操作を観測 20件　例 443
- 必要 `R directory_tree`　他の試験で同じ操作を観測 20件　例 443
- 必要 `R inquiries`　他の試験で同じ操作を観測 16件　例 444
- 必要 `R portal_members`　他の試験で同じ操作を観測 20件　例 443
- 必要 `U inquiries`　他の試験で同じ操作を観測 11件　例 444
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-1709"></a>
## `PUT /api/provider-inquiries/{inquiry_id}/reply`

影響先　REQ-067/AC-04

拒否 6件　例外 2件　成功 1件
- 必要 `C audit_events`　他の試験で同じ操作を観測 1件　例 2444
- 必要 `R affiliations`　他の試験で同じ操作を観測 5件　例 2437
- 必要 `R assets`　他の試験で同じ操作を観測 3件　例 2444
- 必要 `R directory_tree`　他の試験で同じ操作を観測 5件　例 2437
- 必要 `R portal_members`　他の試験で同じ操作を観測 5件　例 2437
- 必要 `R provider_inquiries`　他の試験で同じ操作を観測 5件　例 2437
- 必要 `U provider_inquiries`　他の試験で同じ操作を観測 1件　例 2444
- 許可 `R asset_routes`　他の試験で同じ操作を観測 3件　例 2444

<a id="op-1724"></a>
## `GET /api/requests`

影響先　REQ-106/AC-01

成功 134件　拒否 3件　例外 1件
読取専用　公開仕様との照合 134 回。配列の要素 153 件。識別子の重複検査 153 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R access_rights`　他の試験で同じ操作を観測 134件　例 221
- 必要 `R affiliations`　他の試験で同じ操作を観測 135件　例 221
- 必要 `R assets`　他の試験で同じ操作を観測 134件　例 221
- 必要 `R audit_events`　他の試験で同じ操作を観測 134件　例 221
- 必要 `R directory_tree`　他の試験で同じ操作を観測 135件　例 221
- 必要 `R portal_members`　他の試験で同じ操作を観測 135件　例 221
- 許可 `R asset_routes`　他の試験で同じ操作を観測 134件　例 221

<a id="op-1739"></a>
## `DELETE /api/keys/{key}`

影響先　REQ-078/AC-03

成功 12件　拒否 3件　例外 1件
- 必要 `C audit_events`　他の試験で同じ操作を観測 12件　例 554
- 必要 `R affiliations`　他の試験で同じ操作を観測 13件　例 554
- 必要 `R api_keys`　他の試験で同じ操作を観測 13件　例 554
- 必要 `R directory_tree`　他の試験で同じ操作を観測 13件　例 554
- 必要 `R portal_members`　他の試験で同じ操作を観測 13件　例 554
- 必要 `U api_keys`　他の試験で同じ操作を観測 11件　例 554
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-1753"></a>
## `POST /api/credentials/{key_id}/rotate`

影響先　REQ-078/AC-03

拒否 4件　例外 1件　成功 6件
- 必要 `C audit_events`　他の試験で同じ操作を観測 6件　例 5679
- 必要 `R affiliations`　他の試験で同じ操作を観測 8件　例 5679
- 必要 `R api_keys`　他の試験で同じ操作を観測 8件　例 5679
- 必要 `R directory_tree`　他の試験で同じ操作を観測 8件　例 5679
- 必要 `R portal_members`　他の試験で同じ操作を観測 8件　例 5679
- 必要 `U api_keys`　他の試験で同じ操作を観測 6件　例 5679
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-1767"></a>
## `GET /api/alerts`

影響先　REQ-043/AC-03

成功 47件　拒否 2件　例外 1件
読取専用　公開仕様との照合 47 回。配列の要素 49 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　他の試験で同じ操作を観測 47件　例 1234
- 必要 `R alert_rules`　他の試験で同じ操作を観測 47件　例 1234
- 必要 `R assets`　他の試験で同じ操作を観測 47件　例 1234
- 必要 `R directory_tree`　他の試験で同じ操作を観測 47件　例 1234
- 必要 `R invocation_logs`　他の試験で同じ操作を観測 47件　例 1234
- 必要 `R portal_members`　他の試験で同じ操作を観測 47件　例 1234
- 許可 `R asset_routes`　未観測 0件

<a id="op-1782"></a>
## `PUT /api/workspace/product-tags`

影響先　REQ-008/AC-02

拒否 9件　成功 7件　例外 1件
- 必要 `C audit_events`　他の試験で同じ操作を観測 7件　例 304
- 必要 `C directory_tree`　他の試験で同じ操作を観測 5件　例 304
- 必要 `R affiliations`　他の試験で同じ操作を観測 13件　例 303
- 必要 `R directory_tree`　他の試験で同じ操作を観測 13件　例 303
- 必要 `R portal_members`　他の試験で同じ操作を観測 13件　例 303
- 必要 `U directory_tree`　他の試験で同じ操作を観測 1件　例 310
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-1796"></a>
## `PUT /api/workspace/metadata/{key}`

影響先　REQ-061/AC-01

成功 61件　拒否 15件　例外 2件
- 必要 `C audit_events`　他の試験で同じ操作を観測 61件　例 41
- 必要 `C directory_tree`　他の試験で同じ操作を観測 18件　例 41
- 必要 `R affiliations`　他の試験で同じ操作を観測 74件　例 41
- 必要 `R directory_tree`　他の試験で同じ操作を観測 74件　例 41
- 必要 `R portal_members`　他の試験で同じ操作を観測 74件　例 41
- 必要 `U directory_tree`　他の試験で同じ操作を観測 39件　例 5924
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-1810"></a>
## `PUT /api/alerts`

影響先　REQ-043/AC-03

拒否 4件　成功 28件　例外 1件
- 必要 `C alert_rules`　専用観測 19件　例 1189
- 必要 `C audit_events`　専用観測 28件　例 1189
- 必要 `R access_rights`　専用観測 28件　例 1189
- 必要 `R affiliations`　専用観測 29件　例 1188
- 必要 `R alert_rules`　専用観測 28件　例 1189
- 必要 `R assets`　専用観測 29件　例 1188
- 必要 `R directory_tree`　専用観測 29件　例 1188
- 必要 `R portal_members`　専用観測 29件　例 1188
- 必要 `U alert_rules`　専用観測 9件　例 1209
- 許可 `R asset_routes`　専用観測 29件　例 1188

<a id="op-1827"></a>
## `PUT /api/apis/{key}/version-retirement/{environment}`

影響先　REQ-032/AC-02

成功 5件　拒否 10件　例外 1件
- 必要 `C audit_events`　他の試験で同じ操作を観測 5件　例 60
- 必要 `C notices`　他の試験で同じ操作を観測 5件　例 60
- 必要 `R access_rights`　他の試験で同じ操作を観測 5件　例 60
- 必要 `R affiliations`　他の試験で同じ操作を観測 12件　例 60
- 必要 `R asset_routes`　他の試験で同じ操作を観測 12件　例 60
- 必要 `R assets`　他の試験で同じ操作を観測 12件　例 60
- 必要 `R directory_tree`　他の試験で同じ操作を観測 12件　例 60
- 必要 `R portal_members`　他の試験で同じ操作を観測 12件　例 60
- 必要 `U assets`　他の試験で同じ操作を観測 5件　例 60

<a id="op-1843"></a>
## `POST /api/notifications`

影響先　REQ-062/AC-01

拒否 5件　成功 10件　例外 1件
- 必要 `C audit_events`　専用観測 10件　例 1170
- 必要 `C notices`　専用観測 10件　例 1170
- 必要 `R access_rights`　他の試験で同じ操作を観測 3件　例 1169
- 必要 `R affiliations`　専用観測 12件　例 1168
- 必要 `R assets`　他の試験で同じ操作を観測 4件　例 1168
- 必要 `R directory_tree`　専用観測 12件　例 1168
- 必要 `R portal_members`　専用観測 12件　例 1168
- 許可 `R asset_routes`　他の試験で同じ操作を観測 4件　例 1168

<a id="op-1858"></a>
## `PUT /api/task-assignment`

影響先　REQ-094/AC-05

拒否 11件　例外 1件　成功 6件
- 必要 `C audit_events`　他の試験で同じ操作を観測 6件　例 6452
- 必要 `R access_rights`　他の試験で同じ操作を観測 7件　例 6491
- 必要 `R affiliations`　他の試験で同じ操作を観測 14件　例 6436
- 必要 `R assets`　他の試験で同じ操作を観測 13件　例 6436
- 必要 `R directory_tree`　他の試験で同じ操作を観測 14件　例 6436
- 必要 `R portal_member_profiles`　他の試験で同じ操作を観測 8件　例 6442
- 必要 `R portal_members`　他の試験で同じ操作を観測 14件　例 6436
- 必要 `U access_rights`　他の試験で同じ操作を観測 3件　例 6507
- 必要 `U assets`　他の試験で同じ操作を観測 3件　例 6452
- 許可 `R asset_routes`　他の試験で同じ操作を観測 13件　例 6436

<a id="op-1875"></a>
## `PUT /api/credential-limits/{kind}/{key}`

影響先　REQ-078/AC-03

成功 32件　拒否 7件　例外 1件
- 必要 `C audit_events`　他の試験で同じ操作を観測 32件　例 494
- 必要 `C credential_rules`　他の試験で同じ操作を観測 30件　例 494
- 必要 `R access_rights`　他の試験で同じ操作を観測 18件　例 495
- 必要 `R affiliations`　他の試験で同じ操作を観測 36件　例 494
- 必要 `R assets`　他の試験で同じ操作を観測 17件　例 494
- 必要 `R credential_rules`　他の試験で同じ操作を観測 35件　例 494
- 必要 `R directory_tree`　他の試験で同じ操作を観測 36件　例 494
- 必要 `R portal_members`　他の試験で同じ操作を観測 36件　例 494
- 必要 `U credential_rules`　他の試験で同じ操作を観測 2件　例 512
- 許可 `R asset_routes`　他の試験で同じ操作を観測 17件　例 494

<a id="op-1892"></a>
## `PUT /api/apis/{key}/operation-policy`

影響先　REQ-048/AC-01

成功 36件　拒否 9件　例外 2件
- 必要 `C audit_events`　専用観測 36件　例 71
- 必要 `C credential_rules`　専用観測 11件　例 71
- 必要 `C scoped_operation_rules`　専用観測 7件　例 105
- 必要 `D credential_rules`　専用観測 6件　例 107
- 必要 `D scoped_operation_rules`　専用観測 6件　例 107
- 必要 `R access_rights`　専用観測 27件　例 71
- 必要 `R affiliations`　専用観測 43件　例 71
- 必要 `R assets`　専用観測 43件　例 71
- 必要 `R credential_rules`　専用観測 37件　例 71
- 必要 `R directory_tree`　専用観測 43件　例 71
- 必要 `R portal_member_profiles`　専用観測 25件　例 71
- 必要 `R portal_members`　専用観測 43件　例 71
- 必要 `R scoped_operation_rules`　専用観測 18件　例 105
- 必要 `U credential_rules`　専用観測 21件　例 73
- 必要 `U scoped_operation_rules`　専用観測 1件　例 2111
- 許可 `R asset_routes`　専用観測 43件　例 71

<a id="op-1915"></a>
## `PUT /api/provider-inquiries/{inquiry_id}/assignment`

影響先　REQ-067/AC-04

拒否 7件　例外 2件　成功 8件
- 必要 `C audit_events`　他の試験で同じ操作を観測 8件　例 2432
- 必要 `R affiliations`　他の試験で同じ操作を観測 13件　例 2430
- 必要 `R assets`　他の試験で同じ操作を観測 7件　例 2432
- 必要 `R directory_tree`　他の試験で同じ操作を観測 13件　例 2430
- 必要 `R portal_members`　他の試験で同じ操作を観測 13件　例 2430
- 必要 `R provider_inquiries`　他の試験で同じ操作を観測 13件　例 2430
- 必要 `U provider_inquiries`　他の試験で同じ操作を観測 8件　例 2432
- 許可 `R asset_routes`　他の試験で同じ操作を観測 7件　例 2432

<a id="op-1930"></a>
## `PUT /api/apis/{key}/suspension`

影響先　REQ-004/AC-02、REQ-059/AC-02

成功 11件　拒否 4件　例外 2件
- 必要 `C audit_events`　専用観測 10件　例 65
- 必要 `C stop_reasons`　専用観測 8件　例 65
- 必要 `R affiliations`　専用観測 13件　例 65
- 必要 `R assets`　専用観測 12件　例 65
- 必要 `R directory_tree`　専用観測 13件　例 65
- 必要 `R portal_members`　専用観測 13件　例 65
- 必要 `U assets`　専用観測 10件　例 65
- 許可 `R asset_routes`　専用観測 12件　例 65

<a id="op-1945"></a>
## `POST /api/chat`

影響先　REQ-028/AC-03、REQ-033/AC-01

拒否 5件　成功 6件　例外 3件
読取専用　公開仕様との照合 6 回。配列の要素 0 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　他の試験で同じ操作を観測 9件　例 420
- 必要 `R assets`　他の試験で同じ操作を観測 1件　例 420
- 必要 `R directory_tree`　他の試験で同じ操作を観測 9件　例 420
- 必要 `R portal_members`　他の試験で同じ操作を観測 9件　例 420
- 許可 `R asset_routes`　他の試験で同じ操作を観測 1件　例 420

<a id="op-1958"></a>
## `GET /api/audit/stop-reason`

影響先　REQ-004/AC-02、REQ-059/AC-02

拒否 25件　例外 2件　成功 151件
読取専用　公開仕様との照合 151 回。配列の要素 0 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　専用観測 46件　例 1698
- 必要 `R audit_events`　専用観測 151件　例 3072
- 必要 `R directory_tree`　専用観測 62件　例 1698
- 必要 `R portal_members`　専用観測 46件　例 1698
- 必要 `R stop_reasons`　専用観測 151件　例 3072
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-1972"></a>
## `POST /api/inquiries`

影響先　REQ-016/AC-02、REQ-017/AC-01、REQ-035/AC-01、REQ-067/AC-01、REQ-094/AC-04、REQ-094/AC-06

成功 29件　拒否 13件　例外 1件
- 必要 `C inquiries`　専用観測 20件　例 438
- 必要 `R affiliations`　専用観測 39件　例 438
- 必要 `R directory_tree`　専用観測 39件　例 438
- 必要 `R inquiries`　専用観測 34件　例 438
- 必要 `R portal_members`　専用観測 39件　例 438
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-1985"></a>
## `POST /api/provider-inquiries`

影響先　REQ-067/AC-04

拒否 10件　例外 1件　成功 7件
- 必要 `C provider_inquiries`　専用観測 6件　例 2420
- 必要 `R affiliations`　専用観測 14件　例 2417
- 必要 `R assets`　専用観測 11件　例 2420
- 必要 `R directory_tree`　専用観測 14件　例 2417
- 必要 `R portal_members`　専用観測 14件　例 2417
- 必要 `R provider_inquiries`　専用観測 9件　例 2420
- 許可 `R asset_routes`　専用観測 11件　例 2420

<a id="op-1999"></a>
## `GET /api/task-assignment`

影響先　REQ-094/AC-05

拒否 9件　例外 1件　成功 2件
読取専用　公開仕様との照合 2 回。配列の要素 5 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R access_rights`　他の試験で同じ操作を観測 4件　例 6488
- 必要 `R affiliations`　他の試験で同じ操作を観測 9件　例 1590
- 必要 `R assets`　他の試験で同じ操作を観測 7件　例 6433
- 必要 `R directory_tree`　他の試験で同じ操作を観測 9件　例 1590
- 必要 `R portal_member_profiles`　他の試験で同じ操作を観測 2件　例 6433
- 必要 `R portal_members`　他の試験で同じ操作を観測 9件　例 1590
- 許可 `R asset_routes`　他の試験で同じ操作を観測 7件　例 6433

<a id="op-2014"></a>
## `GET /api/tasks/{task_key}`

影響先　REQ-094/AC-09

拒否 14件　例外 1件　成功 12件
読取専用　公開仕様との照合 12 回。配列の要素 0 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R access_rights`　他の試験で同じ操作を観測 4件　例 8633
- 必要 `R affiliations`　他の試験で同じ操作を観測 24件　例 464
- 必要 `R assets`　他の試験で同じ操作を観測 17件　例 5836
- 必要 `R audit_events`　他の試験で同じ操作を観測 17件　例 5836
- 必要 `R directory_tree`　他の試験で同じ操作を観測 24件　例 464
- 必要 `R inquiries`　他の試験で同じ操作を観測 7件　例 464
- 必要 `R portal_members`　他の試験で同じ操作を観測 24件　例 464
- 許可 `R asset_routes`　他の試験で同じ操作を観測 10件　例 8622

<a id="op-2030"></a>
## `GET /api/task-reviews`

影響先　REQ-094/AC-02

拒否 3件　例外 1件　成功 26件
読取専用　公開仕様との照合 26 回。配列の要素 15 件。識別子の重複検査 15 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　他の試験で同じ操作を観測 27件　例 1554
- 必要 `R assets`　他の試験で同じ操作を観測 26件　例 5822
- 必要 `R audit_events`　他の試験で同じ操作を観測 26件　例 5822
- 必要 `R directory_tree`　他の試験で同じ操作を観測 27件　例 1554
- 必要 `R portal_members`　他の試験で同じ操作を観測 27件　例 1554
- 許可 `R asset_routes`　未観測 0件

<a id="op-2044"></a>
## `GET /api/apis/{key}/traffic-limits`

影響先　REQ-043/AC-02

拒否 2件　例外 1件　成功 3件
読取専用　公開仕様との照合 3 回。配列の要素 0 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　専用観測 3件　例 6631
- 必要 `R assets`　専用観測 3件　例 6631
- 必要 `R directory_tree`　専用観測 3件　例 6631
- 必要 `R portal_members`　専用観測 3件　例 6631
- 必要 `R upstream_limits`　専用観測 3件　例 6631
- 許可 `R asset_routes`　専用観測 3件　例 6631

<a id="op-2058"></a>
## `POST /api/workspace/units/{key}/transfer`

影響先　REQ-070/AC-01、REQ-070/AC-03

成功 22件　拒否 19件　例外 1件
- 必要 `C access_rights`　専用観測 2件　例 7881
- 必要 `C affiliations`　専用観測 6件　例 7387
- 必要 `C alert_rules`　専用観測 1件　例 7881
- 必要 `C audit_events`　専用観測 18件　例 1050
- 必要 `C credential_rules`　専用観測 1件　例 7881
- 必要 `C directory_tree`　専用観測 17件　例 1050
- 必要 `C scoped_operation_rules`　他の試験で同じ操作を観測 1件　例 8875
- 必要 `D access_rights`　専用観測 2件　例 7881
- 必要 `D affiliations`　専用観測 8件　例 7387
- 必要 `D alert_rules`　専用観測 1件　例 7881
- 必要 `D credential_rules`　専用観測 1件　例 7881
- 必要 `D scoped_operation_rules`　他の試験で同じ操作を観測 1件　例 8875
- 必要 `R access_rights`　専用観測 23件　例 1050
- 必要 `R affiliations`　専用観測 38件　例 1050
- 必要 `R alert_rules`　専用観測 21件　例 1050
- 必要 `R api_keys`　専用観測 21件　例 1050
- 必要 `R assets`　専用観測 23件　例 1050
- 必要 `R credential_rules`　専用観測 21件　例 1050
- 必要 `R directory_tree`　専用観測 38件　例 1050
- 必要 `R portal_members`　専用観測 38件　例 1050
- 必要 `R scoped_operation_rules`　専用観測 23件　例 1050
- 必要 `U access_rights`　他の試験で同じ操作を観測 1件　例 1995
- 必要 `U affiliations`　他の試験で同じ操作を観測 1件　例 8318
- 必要 `U api_keys`　他の試験で同じ操作を観測 1件　例 1995
- 必要 `U assets`　専用観測 7件　例 1050
- 必要 `U directory_tree`　専用観測 18件　例 1050
- 必要 `U provider_inquiries`　他の試験で同じ操作を観測 1件　例 1995
- 許可 `R asset_routes`　専用観測 23件　例 1050
- 許可 `R provider_inquiries`　他の試験で同じ操作を観測 4件　例 1995
- 対象外 `U credential_rules`　移管では本人別の追加制限が残るため旧版保護の解除処理は呼ばない

<a id="op-2095"></a>
## `POST /api/review-flow-trial`

影響先　REQ-106/AC-03

拒否 68件　例外 2件　成功 67件
読取専用　公開仕様との照合 67 回。配列の要素 73 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　他の試験で同じ操作を観測 69件　例 2303
- 必要 `R directory_tree`　他の試験で同じ操作を観測 69件　例 2303
- 必要 `R portal_member_profiles`　他の試験で同じ操作を観測 68件　例 2304
- 必要 `R portal_members`　他の試験で同じ操作を観測 69件　例 2303
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-2108"></a>
## `DELETE /api/workspace/memberships`

影響先　REQ-071/AC-01

成功 24件　拒否 4件　例外 1件
- 必要 `C affiliations`　他の試験で同じ操作を観測 2件　例 402
- 必要 `C audit_events`　専用観測 24件　例 35
- 必要 `R affiliations`　専用観測 26件　例 35
- 必要 `R directory_tree`　専用観測 26件　例 35
- 必要 `R portal_members`　専用観測 26件　例 35
- 必要 `U affiliations`　専用観測 22件　例 35
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-2122"></a>
## `PUT /api/workspace/units/{key}`

影響先　REQ-028/AC-03、REQ-071/AC-01

成功 291件　拒否 17件　例外 1件
- 必要 `C audit_events`　専用観測 291件　例 4
- 必要 `C directory_tree`　専用観測 103件　例 4
- 必要 `R affiliations`　専用観測 305件　例 4
- 必要 `R directory_tree`　専用観測 305件　例 4
- 必要 `R portal_members`　専用観測 305件　例 4
- 必要 `U directory_tree`　専用観測 187件　例 6
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-2136"></a>
## `PUT /api/members/{subject}/admin-role`

影響先　REQ-066/AC-02

拒否 12件　成功 8件　例外 2件
- 必要 `C audit_events`　他の試験で同じ操作を観測 6件　例 686
- 必要 `C directory_tree`　他の試験で同じ操作を観測 4件　例 686
- 必要 `R affiliations`　他の試験で同じ操作を観測 18件　例 684
- 必要 `R directory_tree`　他の試験で同じ操作を観測 18件　例 684
- 必要 `R portal_members`　他の試験で同じ操作を観測 18件　例 684
- 必要 `U directory_tree`　他の試験で同じ操作を観測 2件　例 688
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-2150"></a>
## `PATCH /api/members/{subject}/profile`

影響先　REQ-063/AC-01

拒否 8件　例外 1件　成功 6件
- 必要 `C audit_events`　他の試験で同じ操作を観測 5件　例 1859
- 必要 `C portal_member_profiles`　他の試験で同じ操作を観測 1件　例 1878
- 必要 `R affiliations`　他の試験で同じ操作を観測 11件　例 1847
- 必要 `R directory_tree`　他の試験で同じ操作を観測 11件　例 1847
- 必要 `R portal_member_profiles`　他の試験で同じ操作を観測 7件　例 1859
- 必要 `R portal_members`　他の試験で同じ操作を観測 11件　例 1847
- 必要 `U portal_member_profiles`　他の試験で同じ操作を観測 4件　例 1859
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-2165"></a>
## `PATCH /api/me/profile`

影響先　REQ-078/AC-03

拒否 13件　成功 11件　例外 1件
- 必要 `C audit_events`　専用観測 11件　例 449
- 必要 `C portal_member_profiles`　他の試験で同じ操作を観測 9件　例 449
- 必要 `R affiliations`　専用観測 20件　例 449
- 必要 `R directory_tree`　専用観測 21件　例 123
- 必要 `R portal_member_profiles`　専用観測 15件　例 449
- 必要 `R portal_members`　専用観測 20件　例 449
- 必要 `U portal_member_profiles`　専用観測 2件　例 1851
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-2180"></a>
## `GET /api/workspace/units/{key}/usage`

影響先　REQ-005/AC-01

拒否 13件　例外 1件　成功 17件
読取専用　公開仕様との照合 17 回。配列の要素 33 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　他の試験で同じ操作を観測 28件　例 2163
- 必要 `R assets`　他の試験で同じ操作を観測 17件　例 2163
- 必要 `R directory_tree`　他の試験で同じ操作を観測 28件　例 2163
- 必要 `R invocation_logs`　他の試験で同じ操作を観測 17件　例 2163
- 必要 `R invocation_units`　他の試験で同じ操作を観測 7件　例 2163
- 必要 `R portal_member_profiles`　他の試験で同じ操作を観測 16件　例 2163
- 必要 `R portal_members`　他の試験で同じ操作を観測 28件　例 2163
- 許可 `R asset_routes`　未観測 0件

<a id="op-2196"></a>
## `GET /api/workspace/units/{key}/lifecycle-preview`

影響先　REQ-068/AC-02、REQ-070/AC-02

成功 11件　拒否 5件　例外 1件
読取専用　公開仕様との照合 11 回。配列の要素 16 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R access_rights`　他の試験で同じ操作を観測 10件　例 1049
- 必要 `R affiliations`　他の試験で同じ操作を観測 14件　例 1049
- 必要 `R alert_rules`　他の試験で同じ操作を観測 10件　例 1049
- 必要 `R api_keys`　他の試験で同じ操作を観測 10件　例 1049
- 必要 `R assets`　他の試験で同じ操作を観測 10件　例 1049
- 必要 `R credential_rules`　他の試験で同じ操作を観測 10件　例 1049
- 必要 `R directory_tree`　他の試験で同じ操作を観測 14件　例 1049
- 必要 `R portal_member_profiles`　他の試験で同じ操作を観測 1件　例 8857
- 必要 `R portal_members`　他の試験で同じ操作を観測 14件　例 1049
- 必要 `R scoped_operation_rules`　他の試験で同じ操作を観測 8件　例 1049
- 許可 `R asset_routes`　他の試験で同じ操作を観測 10件　例 1049

<a id="op-2215"></a>
## `GET /api/workspace/unit-summaries`

影響先　REQ-069/AC-05

拒否 7件　例外 1件　成功 5件
読取専用　公開仕様との照合 5 回。配列の要素 11 件。識別子の重複検査 0 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　他の試験で同じ操作を観測 10件　例 1709
- 必要 `R directory_tree`　他の試験で同じ操作を観測 10件　例 1709
- 必要 `R portal_member_profiles`　他の試験で同じ操作を観測 1件　例 8705
- 必要 `R portal_members`　他の試験で同じ操作を観測 10件　例 1709
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-2228"></a>
## `GET /api/workspace`

影響先　REQ-008/AC-02、REQ-019/AC-01、REQ-028/AC-03、REQ-061/AC-01

成功 137件　拒否 2件　例外 1件
読取専用　公開仕様との照合 137 回。配列の要素 1802 件。識別子の重複検査 427 件。公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。
- 必要 `R affiliations`　他の試験で同じ操作を観測 137件　例 44
- 必要 `R directory_tree`　他の試験で同じ操作を観測 137件　例 44
- 必要 `R portal_member_profiles`　他の試験で同じ操作を観測 119件　例 44
- 必要 `R portal_members`　他の試験で同じ操作を観測 137件　例 44
- 対象外 `R assets`　共通認可の提供者照合はこの操作の権限区分では使わない

<a id="op-2241"></a>
## `GET /power-meters/low-usage`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　kwh, meter_id, site

<a id="op-2248"></a>
## `GET /power-meters/meter-sites`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　count, site

<a id="op-2255"></a>
## `GET /power-meters/meters/{meter_id}`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　kwh, meter_id, site

<a id="op-2262"></a>
## `GET /power-meters/health`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 0　

<a id="op-2269"></a>
## `GET /power-meters/energy-total`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　total

<a id="op-2276"></a>
## `GET /power-meters/meters`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　kwh, meter_id, site

<a id="op-2283"></a>
## `GET /presale-quotas/limited-presales`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　campaign, presale_id, release_date, remaining_slots

<a id="op-2290"></a>
## `GET /presale-quotas/presale-campaigns`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　campaign, count

<a id="op-2297"></a>
## `GET /presale-quotas/presales/{presale_id}`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　campaign, presale_id, release_date, remaining_slots

<a id="op-2304"></a>
## `GET /presale-quotas/health`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 0　

<a id="op-2311"></a>
## `GET /presale-quotas/presales`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　campaign, presale_id, release_date, remaining_slots

<a id="op-2318"></a>
## `GET /presale-quotas/presale-capacities`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　maximum_remaining_slots, minimum_remaining_slots

<a id="op-2325"></a>
## `GET /purchase-orders/suppliers`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　count, supplier

<a id="op-2332"></a>
## `GET /purchase-orders/orders/{order_id}`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　order_id, supplier, units

<a id="op-2339"></a>
## `GET /purchase-orders/health`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 0　

<a id="op-2346"></a>
## `GET /purchase-orders/orders`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　order_id, supplier, units

<a id="op-2353"></a>
## `POST /purchase-orders/orders`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　order_id, supplier, units

<a id="op-2360"></a>
## `GET /purchase-orders/ordered-units`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　total

<a id="op-2367"></a>
## `GET /rail-services/on-time-services`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　delay_minutes, line, train_id

<a id="op-2374"></a>
## `GET /rail-services/rail-lines`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　count, line

<a id="op-2381"></a>
## `GET /rail-services/delay-range`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　maximum, minimum

<a id="op-2388"></a>
## `GET /rail-services/trains/{train_id}`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　delay_minutes, line, train_id

<a id="op-2395"></a>
## `GET /rail-services/health`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 0　

<a id="op-2402"></a>
## `GET /rail-services/trains`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　delay_minutes, line, train_id

<a id="op-2409"></a>
## `GET /receipt-inspections/low-defect-lots`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　defect_count, dock, inspection_id, lot_code

<a id="op-2416"></a>
## `GET /receipt-inspections/inspection-docks`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　count, dock

<a id="op-2423"></a>
## `GET /receipt-inspections/inspection-defects`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　maximum_defect_count, minimum_defect_count

<a id="op-2430"></a>
## `GET /receipt-inspections/inspections/{inspection_id}`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　defect_count, dock, inspection_id, lot_code

<a id="op-2437"></a>
## `GET /receipt-inspections/health`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 0　

<a id="op-2444"></a>
## `GET /receipt-inspections/inspections`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　defect_count, dock, inspection_id, lot_code

<a id="op-2451"></a>
## `GET /return-grading/budget-resales`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　disposition, grade, resale_yen, return_id

<a id="op-2458"></a>
## `GET /return-grading/return-grades`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　count, grade

<a id="op-2465"></a>
## `GET /return-grading/appraisals/{return_id}`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　disposition, grade, resale_yen, return_id

<a id="op-2472"></a>
## `GET /return-grading/health`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 0　

<a id="op-2479"></a>
## `GET /return-grading/appraisals`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　disposition, grade, resale_yen, return_id

<a id="op-2486"></a>
## `GET /return-grading/resale-prices`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　maximum_resale_yen, minimum_resale_yen

<a id="op-2493"></a>
## `GET /low-stock`

影響先　REQ-078/AC-03

HTTP 200　商品DBの照合行数 1　sku, stock

<a id="op-2500"></a>
## `GET /warehouses`

影響先　REQ-078/AC-03

HTTP 200　商品DBの照合行数 1　count, warehouse

<a id="op-2507"></a>
## `GET /items/{sku}`

影響先　REQ-078/AC-03

HTTP 200　商品DBの照合行数 1　sku, stock

<a id="op-2514"></a>
## `GET /health`

影響先　REQ-078/AC-03

HTTP 200　商品DBの照合行数 0　

<a id="op-2521"></a>
## `GET /items`

影響先　REQ-078/AC-03

HTTP 200　商品DBの照合行数 1　sku, stock

<a id="op-2528"></a>
## `GET /stock-total`

影響先　REQ-078/AC-03

HTTP 200　商品DBの照合行数 1　total

<a id="op-2535"></a>
## `HEAD /`

影響先　REQ-078/AC-03

HTTP 204　商品DBの照合行数 0　

<a id="op-2542"></a>
## `GET /service-intervals/upcoming-services`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　part_number, plan_id, remaining_hours, workshop

<a id="op-2549"></a>
## `GET /service-intervals/service-workshops`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　count, workshop

<a id="op-2556"></a>
## `GET /service-intervals/service-plans/{plan_id}`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　part_number, plan_id, remaining_hours, workshop

<a id="op-2563"></a>
## `GET /service-intervals/health`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 0　

<a id="op-2570"></a>
## `GET /service-intervals/service-plans`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　part_number, plan_id, remaining_hours, workshop

<a id="op-2577"></a>
## `GET /service-intervals/service-interval-range`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　maximum_remaining_hours, minimum_remaining_hours

<a id="op-2584"></a>
## `GET /shelf-replenishment/small-refills`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　aisle, refill_id, refill_units, shelf_label

<a id="op-2591"></a>
## `GET /shelf-replenishment/refill-aisles`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　aisle, count

<a id="op-2598"></a>
## `GET /shelf-replenishment/refills/{refill_id}`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　aisle, refill_id, refill_units, shelf_label

<a id="op-2605"></a>
## `GET /shelf-replenishment/health`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 0　

<a id="op-2612"></a>
## `GET /shelf-replenishment/refills`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　aisle, refill_id, refill_units, shelf_label

<a id="op-2619"></a>
## `GET /shelf-replenishment/refill-volumes`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　maximum_refill_units, minimum_refill_units

<a id="op-2626"></a>
## `GET /store-directory/small-stores`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　city, seats, store_code

<a id="op-2633"></a>
## `GET /store-directory/service-areas`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　city, count

<a id="op-2640"></a>
## `GET /store-directory/stores/{store_code}`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　city, seats, store_code

<a id="op-2647"></a>
## `GET /store-directory/health`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 0　

<a id="op-2654"></a>
## `GET /store-directory/stores`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　city, seats, store_code

<a id="op-2661"></a>
## `GET /store-directory/seat-capacity`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　total

<a id="op-2668"></a>
## `sync_member_emails.sync`

影響先　REQ-060/AC-01

成功 3件
- 必要 `C portal_member_profiles`　他の試験で同じ操作を観測 1件　例 2003
- 必要 `R portal_member_profiles`　他の試験で同じ操作を観測 3件　例 2003
- 必要 `R portal_members`　他の試験で同じ操作を観測 3件　例 2003
- 必要 `U portal_member_profiles`　他の試験で同じ操作を観測 1件　例 2004

<a id="op-2679"></a>
## `GET /warehouse-stock/low-stock`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　sku, stock

<a id="op-2686"></a>
## `GET /warehouse-stock/warehouses`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　count, warehouse

<a id="op-2693"></a>
## `GET /warehouse-stock/items/{sku}`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　sku, stock

<a id="op-2700"></a>
## `GET /warehouse-stock/health`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 0　

<a id="op-2707"></a>
## `GET /warehouse-stock/items`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　sku, stock

<a id="op-2714"></a>
## `GET /warehouse-stock/stock-total`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　total

<a id="op-2721"></a>
## `GET /weather-stations/dry-stations`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　basin, rain_mm, station_id

<a id="op-2728"></a>
## `GET /weather-stations/river-basins`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　basin, count

<a id="op-2735"></a>
## `GET /weather-stations/observations/{station_id}`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　basin, rain_mm, station_id

<a id="op-2742"></a>
## `GET /weather-stations/health`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 0　

<a id="op-2749"></a>
## `GET /weather-stations/observations`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　basin, rain_mm, station_id

<a id="op-2756"></a>
## `GET /weather-stations/rainfall-range`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　maximum, minimum

<a id="op-2763"></a>
## `GET /web-assortments/expiring-listings`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　channel, listing_id, seller_sku, visible_days

<a id="op-2770"></a>
## `GET /web-assortments/listing-channels`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　channel, count

<a id="op-2777"></a>
## `GET /web-assortments/listings/{listing_id}`

影響先　REQ-014/AC-01、REQ-080/AC-02、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　channel, listing_id, seller_sku, visible_days

<a id="op-2784"></a>
## `GET /web-assortments/health`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 0　

<a id="op-2791"></a>
## `GET /web-assortments/listings`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 2　channel, listing_id, seller_sku, visible_days

<a id="op-2798"></a>
## `GET /web-assortments/listing-periods`

影響先　REQ-014/AC-01、REQ-088/AC-01

HTTP 200　商品DBの照合行数 1　maximum_visible_days, minimum_visible_days

