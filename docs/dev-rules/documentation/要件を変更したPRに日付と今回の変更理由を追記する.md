# 要件を変更したPRに日付と今回の変更理由を追記する

ルールID：`DEV-132` · [分野：要件・設計書・操作ガイド](README.md)

## 対象

既存要件を変更するPRの要件履歴。過去の理由の使い回しは認めない。

## なぜ必要か

古い変更理由を流用すると、今回どの業務上の判断を変更したのか、後から設計・テスト・障害を照合できません。

## 判定ツール

既存の履歴の使い回しを拒否し、同じPRで追記した日付と理由だけを受け付ける。

- `tests/architecture/core/test_requirement_maintenance.py::test_changed_item_requires_new_reason`
