"""画面証跡のPDFを小分けに保存し、途中の失敗で完成版を置き換えないことを確認する。"""

from unittest.mock import MagicMock, call

import pytest

from packages.tools.testing.test_report import write_pdf


def test_pdf_receives_bounded_chunks(tmp_path):
    """バイナリとテキストの断片を順番に保存してから完成版にする。"""
    page = MagicMock()
    session = page.context.new_cdp_session.return_value
    session.send.side_effect = [
        {"stream": "report"},
        {"data": "JVBERi0=", "base64Encoded": True, "eof": False},
        {"data": "1.4\n%%EOF\n", "eof": True},
        {},
    ]
    output = tmp_path / "report.pdf"

    write_pdf(page, output)

    assert output.read_bytes() == b"%PDF-1.4\n%%EOF\n"
    assert session.send.call_args_list[0].args[1]["transferMode"] == "ReturnAsStream"
    assert session.send.call_args_list[1:] == [
        call("IO.read", {"handle": "report", "size": 262144}),
        call("IO.read", {"handle": "report", "size": 262144}),
        call("IO.close", {"handle": "report"}),
    ]
    session.detach.assert_called_once_with()


def test_pdf_stream_failure_preserves_previous_file(tmp_path):
    """読取途中で失敗した場合は一時ファイルだけを消し、失敗を返す。"""
    page = MagicMock()
    session = page.context.new_cdp_session.return_value
    session.send.side_effect = [
        {"stream": "report"},
        {"data": "%PDF-", "eof": False},
        RuntimeError("stream interrupted"),
        {},
    ]
    output = tmp_path / "report.pdf"
    output.write_bytes(b"previous PDF")

    with pytest.raises(RuntimeError, match="stream interrupted"):
        write_pdf(page, output)

    assert output.read_bytes() == b"previous PDF"
    assert list(tmp_path.iterdir()) == [output]
    session.send.assert_called_with("IO.close", {"handle": "report"})
    session.detach.assert_called_once_with()
