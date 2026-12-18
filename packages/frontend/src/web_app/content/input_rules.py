"""入力項目の業務上の必須条件を評価する。"""

from content.input_schema import CONDITIONAL, MANDATORY, PARAMETERS

PRODUCT_DESCRIPTION_MAX = 1000
PRODUCT_DESCRIPTION_LENGTH_ERROR = f"{PRODUCT_DESCRIPTION_MAX:,}文字以内で入力してください。"


def input_rule(field: str, declared: bool = False, *, path: bool = False) -> bool:
    """固定項目、設定に従う項目、OpenAPIのパス入力を判定する。"""
    if field in PARAMETERS:
        return path or declared
    if field in CONDITIONAL:
        return declared
    return field in MANDATORY
