"""別版の受付・ワーカー間で実際のイベント、保存行、応答を受け渡す。"""

import json
import sys
from unittest.mock import Mock, patch

from app.core import chat_jobs as jobs
from app.core.auth import Actor


def exchange(stage):
    with (
        patch.object(jobs, "table", return_value=Mock()) as table,
        patch.object(jobs, "lambda_client", return_value=Mock()) as client,
    ):
        db = table()
        if stage == "submit":
            db.get_item.return_value = {}
            actor = Actor("利用者", frozenset(["project"]), frozenset(), False, False)
            jobs.submit("検索", actor, "request")
            event = json.loads(client().invoke.call_args.kwargs["Payload"])
            return [event, db.put_item.call_args.kwargs["Item"]]
        event, row = json.load(sys.stdin)
        db.get_item.return_value = {"Item": row}
        if stage == "worker":
            result = {"kind": "catalog", "keys": ["api"]}
            with patch.object(jobs, "ask", return_value=result) as ask:
                jobs.handler(event, None)
            question, _, actor, _ = ask.call_args.args
            assert question == "検索" and actor.projects == {"project"}
            update = db.update_item.call_args.kwargs
            assert update["Key"]["pk"] == row["pk"]
            row["result"] = update["ExpressionAttributeValues"][":result"]
            return [event, row]
        assert stage == "status"
        result = jobs.status("利用者", "request")
        assert db.get_item.call_args.kwargs["Key"]["pk"] == row["pk"]
        assert result == {"kind": "catalog", "keys": ["api"]}
        return result


if __name__ == "__main__":
    json.dump(exchange(sys.argv[1]), sys.stdout)
