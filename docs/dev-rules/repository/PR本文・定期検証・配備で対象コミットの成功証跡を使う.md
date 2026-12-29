# PR本文・定期検証・配備で対象コミットの成功証跡を使う

ルールID：`DEV-082` · [分野：リポジトリ・依存関係](README.md)

## 対象

PR本文編集ではPR Gate、main更新・定期実行ではmain品質、配備前はGitツリーと必須実行結果、配備後通知はE2Eとの接続を検査する。本文編集だけでVerifyを再実行する規則ではない。

## なぜ必要か

古い差分の結果で別の変更を通したり、配備後の失敗を成功として報告したりすることを防ぐ。

## 判定ツール

本文編集、定期検証、デプロイで対応するコミットの検査と証跡を必要とする。動画は同じコミットの配備と配備後試験が成功したときだけ発行し、失敗や並行実行で新しい版を失わない。マージ版では配備先の再生を確認し、検査済みの完成品だけを GitHub Releases の通常リリースにZIPで添付して、匿名で取得した全ファイルを照合する。

- `tests/architecture/core/test_ci_scope.py::test_release_policy_workflows`
- `tests/architecture/frontend/test_video_release.py::test_guide_publication_workflow`
- `tests/architecture/frontend/test_video_release.py::test_guide_requires_matching_deployment`
- `tests/architecture/frontend/test_video_release.py::test_guide_activation_order`
- `tests/architecture/frontend/test_video_release.py::test_guide_upload_before_activation`
- `tests/architecture/frontend/test_video_zip.py::test_guide_zip_source`
- `tests/architecture/frontend/test_video_zip.py::test_guide_zip_contents`
- `tests/architecture/frontend/test_video_zip.py::test_guide_zip_release`
- `tests/architecture/frontend/test_video_zip.py::test_guide_zip_latest`
