# **開発者**は、**実装設計書**を更新するとき、**API**とデータベースの仕様を自動生成できる
<!-- REQ-085 -->

## 背景

**開発者**が参照する設計は、実装変更に追随する必要がある。

## なぜ必要か

APIの入出力やデータ操作と設計書の食い違いを減らすため。

## 決めた方針

<!-- AC-01 -->
**実装設計書**はOpenAPI、モデル、ソースの構文解析から生成する。和名は定義元で記述し、テーブルとAWSサービスのCRUD表を分ける。

> 実装検証 test_all_routes_inputs_outputs_and_cleanup test_crud_matrices_cover_all_routes_and_match_per_api_evidence — FastAPIの登録情報、モデル・SQLの定義と生成文書を照合する。

<!-- AC-02 -->
各PRでAPI・DB設計書を実装から再生成し、掲載版との差分を検査する。DB定義書の各テーブルから、物理名に対応する形式仕様を開ける。

> 実装検証 test_all_routes_inputs_outputs_and_cleanup test_database_definitions_link_each_table_model — 開発工程：再生成されるページとテーブル別の仕様へのリンクを照合する。

### 受入テスト

- 受入テスト `packages/tools/tests/test_design.py::test_all_routes_inputs_outputs_and_cleanup`
- 受入テスト `packages/tools/tests/test_design.py::test_crud_matrices_cover_all_routes_and_match_per_api_evidence`
- 受入テスト `packages/tools/tests/test_design.py::test_database_definitions_link_each_table_model`

## 却下した方針

文書用の対応表を別に保守する方法や、正規表現でコードを解析する方法は採用しない。

### 変更履歴

- 2026-11-25 開発ツールとアーキテクチャテストをパッケージ構成に合わせて移設したため、受入テストの参照先を更新した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-28 実装と掲載版の差分検査を追加し、各テーブルから形式仕様を参照できるようにした。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
