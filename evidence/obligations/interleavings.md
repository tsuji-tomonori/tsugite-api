# 異なる操作の競合と再試行

対象 `3e9a7ec16f4ed61e637545d2070ee7128081d2fc`　[接続別の応答、確定前後・再送後の行と列](interleavings.json)

## 許容する結果と前提

二接続の要求を0と1で示す。管理者は自己剥奪と他方の削除、承認は第1と第2の担当、移管は取消と移管、呼出は転送と取消の順。各数字で同じ接続を読取・判定・書込準備・確定・応答の順に一段進める。xは40001による確定の失敗。応答欄の0は要求なし。
同じ版を読んでから、書込み直前で両方を止め、先行側を確定する。SQLiteの独立接続と楽観的排他を利用し、同じ版を再利用する側は409。通知の新規配信はない。
管理者自身の剥奪と後継者の削除では必ず一人残す。並列の異なる承認では一方だけ確定し、応答消失を想定した再送を拒否。再読込し、担当権限が残っている場合に限り未完了の承認が進む。
移管が先なら移管先で同じ承認版を取り消す。取消が先なら権限は移管せず、再送時に移管対象を決め直す。競合後の再送は競合相手が進み続けず、再度の認可・接続が成功する前提。
取消が受信完了前または再認可前に確定した場合は403で転送しない。予約は初回を含め4回まで。失敗が続けば429で呼出元へ返す。40001は局所的な障害注入で、DSQLの実測ではない。
最終認可・予約確定と外部送信・結果記録は非原子的。予約後に取り消した場合は上流への送信が1回起こり得る。応答消失時の上流の一度限りの処理は保証しない。上流は試験用の応答で代替する。

## 操作順と結果

| ケース | 順序 | 応答0 / 1 | 40001模擬 | 転送 | 監査 |
| --- | --- | --- | --- | --- | --- |
| approve | 0001110011 | 200 / 409 | 0 | 0 | approve 1、step.approve 2 |
| cancel | 0011111000 | 403 / 200 | 0 | 0 | invoke.denied 1、revoke 1 |
| delete | 0001111100 | 409 / 200 | 0 | 0 | member.delete 1 |
| demote | 0001110011 | 200 / 409 | 0 | 0 | admin.revoke 1 |
| limit | 000x0x0x0x0 | 429 / 0 | 4 | 0 | invoke.denied 1 |
| retry | 000x000 | 200 / 0 | 1 | 1 | invoke.end 1、invoke.start 1 |
| retryCancel | 000x11111000 | 403 / 200 | 1 | 0 | invoke.denied 1、revoke 1 |
| revoke | 0001110011 | 200 / 409 | 0 | 0 | revoke 1、unit.transfer 1 |
| sent | 0000111110 | 200 / 200 | 0 | 1 | invoke.end 1、invoke.start 1、revoke 1 |
| transfer | 0001111100 | 409 / 200 | 0 | 0 | revoke 1、unit.transfer 1 |

## 再現手順

```sh
uv run --locked --all-packages python -m tests.recovery.verify
uv run --locked --all-packages pytest -q tests/recovery/test_interleavings.py --junitxml=/tmp/interleavings.xml
uv run --locked --all-packages python -m tests.recovery.interleaving_evidence /tmp/interleavings.xml /tmp/interleavings.json
```
