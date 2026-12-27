"""テストの日本語説明をpytestの結果に反映する。"""

import inspect
import os
import subprocess
from collections import Counter

import pytest

from tests.architecture.core.case_text import is_japanese_case_text
from tests.support.formal_observation import ObservedTrace, observe

pytest_plugins = ("tests.support.item_observations", "tests.support.screen_traffic")


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    checkout = subprocess.run(["git", "rev-parse", "--verify", "HEAD"], capture_output=True, text=True)
    commit = checkout.stdout.strip() if checkout.returncode == 0 else "working-tree"
    variants = Counter(item.nodeid.split("[", 1)[0] for item in items)
    invalid = []
    for item in items:
        description = inspect.getdoc(getattr(item, "obj", None)) or ""
        details = [mark.args for mark in item.iter_markers("case_detail")]
        if not is_japanese_case_text(description):
            invalid.append(f"{item.nodeid}: 条件と期待結果を簡潔な日本語のdocstringで書いてください")
        if hasattr(item, "callspec") and not details:
            invalid.append(
                f"{item.nodeid}: パラメーターごとに case_detail で日本語の説明を付けてください"
            )
        for args in details:
            if len(args) != 1 or not isinstance(args[0], str) or not is_japanese_case_text(args[0]):
                invalid.append(f"{item.nodeid}: case_detail に簡潔な日本語の説明を1つ指定してください")
            else:
                description += f"（{args[0]}）"
        item.user_properties.append(("nodeid", item.nodeid))
        item.user_properties.append(("source_commit", commit))
        item.user_properties.append(("variants", variants[item.nodeid.split("[", 1)[0]]))
        item.user_properties.append(("case_description", description))
    if invalid:
        raise pytest.UsageError("\n".join(invalid))


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item: pytest.Item):
    """形式ケースが成功したとき、全操作で変化した期待状態の観測を必須にする。"""
    funcargs = getattr(item, "funcargs", {})
    states = funcargs.get("states")
    observed = None
    if isinstance(states, list) and states and all(isinstance(state, dict) for state in states):
        from packages.tools.design.formal_case_generation import GeneratedStates, generate_cases
        from packages.tools.design.formal_case_model import CASES

        case = getattr(getattr(item, "callspec", None), "id", item.name)
        source = CASES.get(case, states)
        try:
            plan = generate_cases({case: source})[0]
        except ValueError:
            plan = None
        if plan:
            item.user_properties.extend(
                (
                    ("formal_case_id", plan.identifier),
                    ("formal_seed", plan.seed),
                    ("formal_model_sha", plan.model_sha),
                    ("formal_expected_sha", plan.expected_sha),
                    ("formal_implementation_sha", os.getenv("GITHUB_SHA", "working-tree")),
                    ("formal_exploration", f"named-trace:{len(plan.steps)}/{len(plan.steps)}"),
                )
            )
        observed = observe(case, GeneratedStates(plan, states) if plan else states)
        funcargs["states"] = observed
    result = yield
    if isinstance(observed, ObservedTrace):
        for observation in observed.verify():
            item.user_properties.append(("observation", observation))
    return result
