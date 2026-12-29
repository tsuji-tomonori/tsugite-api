# 要件間の決定表と再生した業務例

実装 `efe551ce67f077deb54b6862be69cebf3a6d9f6c`　[入力、出力、全条件の根拠](decisions.json)

## 有限範囲と判断の前提

認証情報と操作は有効。対象版・利用先・所属・本人専用・公開範囲・掲載・商品停止・所属停止の二値と、利用権の承認待ち・承認・取消、二環境、他環境の承認有無、提供終了時点との差を組み合わせる。
最終確認の時点で取消が確定していれば転送しない。権限のない場合は期限にかかわらず403。権限があり提供終了に達した場合は410。掲載終了だけでは既存の利用権は失効しない。
承認は独立した二段階と合流の計三段階まで。二番目を省く場合はその承認済み状態を除き、前提が揃わない完了状態も除外する。
遷移対は一申請の作成から取消までの全到達状態から連続二操作を列挙。再申請以降の長い履歴と全並行順序は探索していない。最終確認後に確定した取消の原子性は保証範囲外。

呼出 9216入力。許容集合が空になる業務上の矛盾、未分類、必須判定の未決はいずれも0件。運用実績の判断は別に残す。
前提が重なる組 34件、含意の候補 3件。判断が必要な候補は[要件レビュー](https://github.com/tsuji-tomonori/tsugite-api/issues/301)に渡す。

## 実装で観測した範囲

期限前後 6例、遷移対 27組。各判定を単独で反転した入力の対を保存する。
- REQ-027/AC-01　MC/DC 5条件　approved、personal、member、audience、stopped
- REQ-106/AC-01　MC/DC 6条件　first、reviewer、finished、applicant、required、second

## 業務例とモデルの各段階

業務表の変更件数に監査と呼出履歴は含めない。上流は合成した応答を返す。

### administrators.handoverTest

| 操作 | HTTP 業務例 / モデル / 実測 | 保存状態 | 変更行 | 転送 |
| --- | --- | --- | --- | --- |
| first-first-remove | 409 / 409 / 409 | first | 0 | 0 |
| second-second-add | 403 / 403 / 403 | first | 0 | 0 |
| first-second-add | 200 / 200 / 200 | first second | 1 | 0 |
| first-second-add | 200 / 200 / 200 | first second | 0 | 0 |
| second-first-remove | 200 / 200 / 200 | second | 1 | 0 |
| first-second-remove | 403 / 403 / 403 | second | 0 | 0 |
| second-second-remove | 409 / 409 / 409 | second | 0 | 0 |

### grants.handoffTest

| 操作 | HTTP 業務例 / モデル / 実測 | 保存状態 | 変更行 | 転送 |
| --- | --- | --- | --- | --- |
| apply | 201 / 201 / 201 | pending | 1 | 0 |
| approve | 200 / 200 / 200 | approved | 1 | 0 |
| revokeBeforeForward | 403 / 403 / 403 | revoked | 1 | 0 |

### grants.lifecycleTest

| 操作 | HTTP 業務例 / モデル / 実測 | 保存状態 | 変更行 | 転送 |
| --- | --- | --- | --- | --- |
| apply | 201 / 201 / 201 | pending | 1 | 0 |
| invoke | 403 / 403 / 403 | pending | 0 | 0 |
| approve | 200 / 200 / 200 | approved | 1 | 0 |
| invoke | 200 / 200 / 200 | approved | 0 | 1 |
| unpublish | 200 / 200 / 200 | approved | 0 | 0 |
| invoke | 200 / 200 / 200 | approved | 0 | 1 |
| revoke | 200 / 200 / 200 | revoked | 1 | 0 |
| invoke | 403 / 403 / 403 | revoked | 0 | 0 |

## 意図的な欠陥と最初の違反

ここに挙げる反例を実際の業務違反に集計しない。

- 矛盾　`{'REQ-027/AC-01': [200], 'REQ-045/AC-01': [403]}`
- 未分類入力　`['REQ-027/AC-01', 'REQ-059/AC-01']`
- 必須判定が未決　`['REQ-053/AC-02']`
- 環境間干渉　`['REQ-027/AC-01', 'REQ-032/AC-02']`
- 承認遷移不一致　`['REQ-106/AC-01', 'REQ-047/AC-01']`
- REQ-066/AC-01/administrators.handoverTest　モデルのみ　操作1 first-first-remove　model-http　業務例 409 / モデル 200 / 実測 409
- REQ-066/AC-01/administrators.handoverTest　実装のみ　操作1 first-first-remove　model-http　業務例 409 / モデル 409 / 実測 200
- REQ-066/AC-01/administrators.handoverTest　同時　操作1 first-first-remove　independent-example　業務例 409 / モデル 200 / 実測 200
- REQ-027/AC-01/grants.handoffTest　モデルのみ　操作3 revokeBeforeForward　model-http　業務例 403 / モデル 200 / 実測 403
- REQ-027/AC-01/grants.handoffTest　実装のみ　操作3 revokeBeforeForward　model-http　業務例 403 / モデル 403 / 実測 200
- REQ-027/AC-01/grants.handoffTest　同時　操作3 revokeBeforeForward　independent-example　業務例 403 / モデル 200 / 実測 200

## 回帰試験

一操作ずつ不要な入力を除いた結果　apply → approve → revokeBeforeForward。
同じ実装版の `packages/backend/tests/test_generated_16d1ebc6ad5be5f6.py` として保存し、`pytest` で再生できる。正常版で成功。最終確認を除いた版で `generated-revocation` が失敗した。

```python
"""受信中に別の取引で利用権を取り消す回帰例を再生する。"""

from tests.support.business_examples import Outcome
from tests.support.decision_replay import grants


def test_committed_revocation(portal, monkeypatch):
    """申請前の利用権なしから承認し、本文受信中の取消確定後は転送しない。"""
    claim = "REQ-027/AC-01/grants.handoffTest"
    perform = grants(portal, monkeypatch)
    for operation, expected in (('apply', Outcome(http=201, stored='pending', changed=1, forwarded=0)), ('approve', Outcome(http=200, stored='approved', changed=1, forwarded=0)), ('revokeBeforeForward', Outcome(http=403, stored='revoked', changed=1, forwarded=0))):
        observed = perform(operation)
        assert observed.http == expected.http, f"[generated-revocation] {claim} {operation}"
        assert observed.stored == expected.stored and observed.changed == expected.changed
        assert observed.forwarded == expected.forwarded
```
