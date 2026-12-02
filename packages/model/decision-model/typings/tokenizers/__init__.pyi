"""tokenizers 0.22.2の判定モデルが利用する公開APIの型を補完する（実行時には配布しない）。"""

from collections.abc import Sequence
from typing import Literal

type TextInput = str | list[str] | tuple[str, str]
type PretokenizedInput = list[str] | tuple[str, ...]
type EncodeInput = TextInput | tuple[PretokenizedInput, PretokenizedInput] | list[PretokenizedInput]


class Encoding:
    @property
    def ids(self) -> list[int]: ...
    @property
    def attention_mask(self) -> list[int]: ...


class Tokenizer:
    @staticmethod
    def from_file(path: str) -> Tokenizer: ...
    def enable_truncation(
        self,
        max_length: int,
        stride: int = 0,
        strategy: Literal["longest_first", "only_first", "only_second"] = "longest_first",
        direction: Literal["left", "right"] = "right",
    ) -> None: ...
    def enable_padding(
        self,
        direction: Literal["left", "right"] = "right",
        pad_id: int = 0,
        pad_type_id: int = 0,
        pad_token: str = "[PAD]",
        length: int | None = None,
        pad_to_multiple_of: int | None = None,
    ) -> None: ...
    def encode_batch(
        self, input: Sequence[EncodeInput], is_pretokenized: bool = False, add_special_tokens: bool = True
    ) -> list[Encoding]: ...
