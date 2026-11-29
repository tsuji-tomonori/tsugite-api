"""Argosの英日モデルでAWSの設定説明をまとめて翻訳する。"""

# /// script
# requires-python = "==3.11.*"
# dependencies = ["ctranslate2==4.6.3", "sentencepiece==0.2.1"]
# ///

import json
import sys
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile


def main(archive, batch):
    with TemporaryDirectory() as tmp, ZipFile(archive) as model:
        for member in (
            "en_ja/model/model.bin",
            "en_ja/model/shared_vocabulary.txt",
            "en_ja/sentencepiece.model",
        ):
            model.extract(member, tmp)
        root = Path(tmp) / "en_ja"
        tokenizer = import_module("sentencepiece").SentencePieceProcessor(
            model_file=str(root / "sentencepiece.model")
        )
        translator = import_module("ctranslate2").Translator(
            str(root / "model"), device="cpu", compute_type="int8", intra_threads=2
        )
        sentences = json.loads(batch.read_text(encoding="utf-8"))
        results = translator.translate_batch(
            [tokenizer.encode(s, out_type=str) for s in sentences],
            max_batch_size=16,
            beam_size=4,
            max_decoding_length=128,
        )
        batch.write_text(
            json.dumps([tokenizer.decode(r.hypotheses[0]) for r in results], ensure_ascii=False),
            encoding="utf-8",
        )


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]))
