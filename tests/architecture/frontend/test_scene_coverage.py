"""業務デモと実画面試験を照合し、場面ごとの未確認項目をCIに残す。"""

import ast
import json
import os
import re
import subprocess
from collections import Counter
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree

from packages.tools.design.requirement_model import REQUIREMENTS
from packages.tools.testing.requirement_evidence import property_values, read_results
from tests.support.screen_baseline import (
    PHASES,
    ROOT,
    registered_login_states,
    registered_routes,
    require_registry,
    screen_cases,
)
from tests.support.ui_scenes import (
    CAPTURE_THEMES,
    CAPTURE_WIDTHS,
    DEFAULT_CAPTURE_CASES,
    JOURNEYS,
    Journey,
    Scene,
    scene_image,
)

BROWSER = "tests/e2e/browser"
CASES = screen_cases("asset", "product", "log", "person")
SCENES = [scene for journey in JOURNEYS for scene in journey.scenes]


def scene_index():
    """場面の割当先を実在するテストに限定し、同名の関数を区別できない場合は止める。"""
    names = {scene.case for scene in SCENES if scene.case}
    names.update(("test_login_route_baseline", "test_logged_in_route_baseline"))
    index = {}
    for path in sorted((ROOT / BROWSER).glob("test_*.py")):
        module = ast.parse(path.read_bytes())
        functions = {fn.name: fn for fn in module.body if isinstance(fn, ast.FunctionDef)}
        for name in names.intersection(functions):
            assert name not in index, name
            index[name] = f"{BROWSER}/{path.name}::{name}"
            assigned = [scene for scene in SCENES if scene.case == name]
            nodes = list(ast.walk(functions[name]))
            references = {node.id for node in nodes if isinstance(node, ast.Name)}
            for helper in references.intersection(functions):
                nodes.extend(ast.walk(functions[helper]))
            for statement in module.body:
                if isinstance(statement, ast.Assign) and any(
                    isinstance(t, ast.Name) and t.id in references for t in statement.targets
                ):
                    nodes.extend(ast.walk(statement.value))
            if any(scene.narrow for scene in assigned):
                assert any(isinstance(item, ast.Constant) and item.value == 390 for item in nodes), name
            keys = {scene.key for scene in assigned if scene.key}
            pressed = {
                call.args[0].value
                for call in nodes
                if isinstance(call, ast.Call)
                and isinstance(call.func, ast.Attribute)
                and call.func.attr == "press"
                and call.args
                and isinstance(call.args[0], ast.Constant)
            }
            assert keys <= pressed, f"[scene-key] {name} {keys - pressed}"
    assert names == index.keys(), f"[scene-test-missing] 不明な試験 {sorted(names - index.keys())}"
    return index


def validate_inventory():
    """20業務の時刻・146場面・76要件・登録画面が欠けたり重複したりすると検出する。"""
    assert [job.issue for job in JOURNEYS] == list(range(435, 455))
    assert len(SCENES) == 146, "[scene-count] 20編の場面数が変わりました"
    routes = ["home", *(route for job in JOURNEYS for route in job.routes)]
    assert len(routes) == len(set(routes)) == 58
    require_registry(registered_routes(), set(routes))
    require_registry(set(CASES), set(routes))
    require_registry(registered_login_states(), set(PHASES))
    assert len(PHASES) == 7
    expected = {
        req.identifier
        for req in REQUIREMENTS
        if not req.path.startswith("dev-rules/")
        and req.identifier not in {"REQ-058", "REQ-060", "REQ-072", "REQ-091"}
    }
    assert {f"REQ-{n:03}" for job in JOURNEYS for n in job.requirements} == expected
    assert len(expected) == 76
    for job in JOURNEYS:
        assert job.requirements and (job.routes or job.linked)
        assert set(job.linked) <= set(routes)
        times = [scene.seconds for scene in job.scenes]
        assert times and times[0] == 0 and times == sorted(set(times)), job.issue
        for scene in job.scenes:
            assert scene.action.strip()
            assert scene.case or not (scene.key or scene.narrow or scene.boundary), scene
            assert bool(scene.capture_role) == bool(scene.capture_route)
            if scene.capture_route:
                assert scene.case and scene.capture_route in job.routes + job.linked
                assert all(
                    width in CAPTURE_WIDTHS.values() and theme in CAPTURE_THEMES
                    for _, width, theme in scene.capture_cases
                )
                sizes = [(width, theme) for _, width, theme in scene.capture_cases]
                assert len(sizes) == len(set(sizes))
            else:
                assert not scene.capture_cases
    assert not [scene for scene in SCENES if not scene.case], (
        "[scene-unassigned] 試験の割当がない場面があります"
    )
    return scene_index()


def test_scene_inventory():
    """業務デモにある全場面を登録画面・要件原本・実在する試験と照合する。"""
    validate_inventory()


def missing_cases(report, expected):
    """パラメーターの一部だけの成功で未実行・失敗を隠さない。"""
    results, errors = read_results([report])
    assert not errors, errors
    missing = set()
    for node in expected:
        cases = results.get(node, [])
        if (
            not cases
            or any(
                case.find("skipped") is not None
                or property_values(case, "variants") != [str(len(cases))]
                for case in cases
            )
            or len({tuple(property_values(case, "nodeid")) for case in cases}) != len(cases)
        ):
            missing.add(node)
    return missing


def check_baseline(routes, login, commit):
    """同じ版で撮影した全画面の役割・幅と権限拒否の実測を照合する。"""
    assert routes["provenance"]["source_sha"] == login["provenance"]["source_sha"] == commit, (
        "[scene-source] 画面証跡のコミットが異なります"
    )
    widths = (390, 1440)
    assert all(r["masked"] is True for r in login["states"])
    assert routes["provenance"]["scheme"] == login["provenance"]["scheme"] == "light"
    assert Counter((r["state"], r["width"]) for r in login["states"]) == Counter(
        (state, width) for state in PHASES for width in widths
    )
    assert Counter((r["route"], r["role"], r["width"]) for r in routes["routes"]) == Counter(
        (route, case.role, width) for route, case in CASES.items() for width in widths
    )
    allowed = routes["permissions"]
    for row in routes["routes"]:
        assert allowed[row["role"]][row["route"]] is True, "[scene-permission] 許可外画面に到達"
    for row in routes["denied"]:
        assert row["denied"] is True and allowed[row["role"]][row["route"]] is False
    assert Counter((r["role"], r["width"]) for r in routes["denied"]) == Counter(
        (role, width) for role in {case.role for case in CASES.values()} for width in widths
    )


def check_baseline_images(folder, routes, login):
    """同じ版の一覧で指定した各画像を、画面ラベルと実バイトに照合する。"""
    screenshots = []
    for row in routes["routes"]:
        route = row["route"]
        slug = route.replace("/", "-").removesuffix("-")
        if route.endswith("/"):
            slug += "-detail"
        screenshots.append((f"route-{slug}-{row['width']}.png", row))
    for row in login["states"]:
        screenshots.append((f"auth-{row['state']}-{row['width']}.png", row))
    journeys = routes["journeys"]
    assert Counter((r["role"], r["width"]) for r in journeys) == Counter(
        (role, width) for role in ("consumer", "admin") for width in (390, 1440)
    ), "[scene-image-name] 主要業務画像の役割・幅が一致しません"
    for row in journeys:
        screenshots.append((f"journey-{row['role']}-{row['width']}.png", row))
    names = [name for name, _ in screenshots]
    assert len(names) == len(set(names)), "[scene-image-name] 画像名が重複しています"
    for name, row in screenshots:
        assert re.fullmatch(r"[a-z0-9][a-z0-9_-]*\.png", name) and row.get("image") == name, (
            f"[scene-image-name] {name}: 画面・役割・幅の画像名と一致しません"
        )
        path = folder / name
        assert path.is_file() and not path.is_symlink(), f"[scene-image-missing] {name}"
        assert sha256(path.read_bytes()).hexdigest() == row.get("image_sha256"), (
            f"[scene-image-digest] {name}: 基準画像の内容が一致しません"
        )


def check_scene_captures(folder, commit, index, results, journeys=JOURNEYS):
    """場面・試験の成功・版・画面・画像を照合し、未撮影は成功と扱わない。"""
    selected = {
        (journey.issue, scene.seconds): (journey, scene)
        for journey in journeys
        for scene in journey.scenes
        if scene.capture_role
    }
    expected = {
        (issue, second, width, theme): variant
        for (issue, second), (_, scene) in selected.items()
        for variant, width, theme in scene.capture_cases or DEFAULT_CAPTURE_CASES
    }
    captures = {}
    for test, cases in results.items():
        if "[" in test:  # read_resultsはパラメーター付きのケースを関数名でも引けるよう返す。
            continue
        for case in cases:
            for value in property_values(case, "ui_scene"):
                row = json.loads(value)
                issue, seconds, width, theme = (
                    row[key] for key in ("issue", "seconds", "width", "theme")
                )
                key = (issue, seconds, width, theme)
                assert key in expected and key not in captures, f"[scene-capture-id] {key}"
                _, scene = selected[(issue, seconds)]
                variant = expected[key]
                nodeid = f"{test}[{variant}]" if variant else test
                assert test == index[scene.case] and property_values(case, "nodeid") == [nodeid], (
                    f"[scene-capture-case] {key}"
                )
                assert all(case.find(state) is None for state in ("skipped", "error", "failure")), (
                    f"[scene-capture-result] {key}"
                )
                role = scene.capture_role
                assert row["sha"] == commit and row["role"] == role, f"[scene-capture-source] {key}"
                screen = row["screen"].removeprefix("/")
                route = scene.capture_route
                assert screen.startswith(route) if route.endswith("/") else screen == route, (
                    f"[scene-capture-screen] {key}: {screen}"
                )
                image = f"screenshots/ui-scenes/{scene_image(issue, seconds, role, width, theme)}.png"
                assert row["image"] == image, f"[scene-capture-image] {key}"
                path = folder / image
                assert path.is_file() and not path.is_symlink(), f"[scene-capture-missing] {key}"
                content = path.read_bytes()
                assert (
                    content.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
                    and content.endswith(b"\x00\x00\x00\x00IEND\xaeB`\x82")
                    and int.from_bytes(content[16:20], "big") == width
                    and sha256(content).hexdigest() == row["image_sha256"]
                ), f"[scene-capture-digest] {key}"
                highlighted = image.removesuffix(".png") + "-highlight.png"
                assert row["highlight"] == highlighted, f"[scene-capture-highlight] {key}"
                marked_path = folder / highlighted
                assert marked_path.is_file() and not marked_path.is_symlink(), (
                    f"[scene-capture-highlight-missing] {key}"
                )
                marked = marked_path.read_bytes()
                assert (
                    marked[:24] == content[:24]
                    and marked.endswith(b"\x00\x00\x00\x00IEND\xaeB`\x82")
                    and sha256(marked).hexdigest() == row["highlight_sha256"]
                    and marked != content
                ), f"[scene-capture-highlight-digest] {key}"
                captures[key] = (image, highlighted)
    assert captures.keys() == expected.keys(), (
        f"[scene-capture-unobserved] {sorted(expected.keys() - captures.keys())}"
    )
    return captures


def gaps(scenes):
    return [
        sum(not scene.case for scene in scenes),
        sum(not scene.narrow for scene in scenes),
        sum(not scene.key for scene in scenes),
        sum(not scene.boundary for scene in scenes),
    ]


def render(index, commit, captures=None):
    """同じ試験で確認した別の操作を、その場面の検証には数えない。"""
    captures = captures or {}
    lines = [
        "# 業務デモと回帰試験の照合",
        "",
        f"対象コミット `{commit}`。各欄の数字は未確認の場面数。各観点の重複あり。",
        "関連試験の成功は場面全体の再現を保証しない。キーは該当操作のみ、権限は対象外の拒否・非表示などを個別に照合した範囲。実利用時の疲労は未測定。",
        "場面画像は隔離した合成データの実ブラウザー静止画のみ。デモ動画そのもの、実機、実利用の確認とは区別する。画像未照合は関連試験が成功しても撮影済みとは扱わない。 赤枠版は操作や結果を見つける案内用で、無加工の原画も同じ場面から閲覧できる。",
        "",
        "| 業務 | 場面 | 試験未割当 | 390px未確認 | キー未確認 | 権限境界未確認 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for job in JOURNEYS:
        lines.append(
            f"| #{job.issue} {job.title} | {len(job.scenes)} | "
            + " | ".join(map(str, gaps(job.scenes)))
            + " |"
        )
    lines.append(f"| 合計 | {len(SCENES)} | " + " | ".join(map(str, gaps(SCENES))) + " |")
    lines.extend(
        [
            "",
            "## 表示確認",
            "",
            "明色の390px・1440px。各ルートの代表権限での表示と、各役割の代表1画面へのアクセス拒否を確認。",
            "",
        ]
    )
    lines.append("認証前　" + "、".join(PHASES.values()))
    lines.append("共通　home（" + CASES["home"].role + "）")
    for job in JOURNEYS:
        lines.extend(
            [
                "",
                f"## 第{job.issue - 434:02}編 {job.title}（#{job.issue}）",
                "",
                "関連要件　" + "、".join(f"REQ-{n:03}" for n in job.requirements),
                "",
                "主担当　"
                + ("、".join(f"{r}（{CASES[r].role}）" for r in job.routes) or "連携画面内の操作"),
                "",
                "連携　" + "、".join(job.linked),
                "",
                "| 開始秒 | 操作 | 390px | キー | 権限境界 | 成功した関連試験 | 場面画像（幅・明暗） |",
                "|---:|---|---|---|---|---|---|",
            ]
        )
        for scene in job.scenes:
            case = f"`{index[scene.case]}`" if scene.case else "未割当"
            images = [
                f"{width} {'明' if theme == 'light' else '暗'}: [赤枠]({marked}) [原画]({raw})"
                for (issue, seconds, width, theme), (raw, marked) in sorted(captures.items())
                if issue == job.issue and seconds == scene.seconds
            ]
            if images and scene.capture_cases:
                missing_widths = set(CAPTURE_WIDTHS.values()) - {
                    width for _, width, _ in scene.capture_cases
                }
                images.extend(f"{width}pxは未照合" for width in sorted(missing_widths))
            lines.append(
                f"| {scene.seconds} | {scene.action} | {'あり' if scene.narrow else '未確認'} | "
                f"{scene.key or '未確認'} | {scene.boundary or '未確認'} | {case} | "
                + ("、".join(images) or "未照合")
                + " |"
            )
    return "\n".join(lines) + "\n"


def write_report(folder):
    """同じコミットで統合済みのJUnitと表示記録からだけ照合表を発行する。"""
    index = validate_inventory()
    missing = missing_cases(folder / "tests-e2e-browser.xml", index.values())
    assert not missing, f"[scene-run] 未実行または不合格 {sorted(missing)}"
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    baseline = folder / "screenshots/ui-baseline"
    routes, login = (
        json.loads((baseline / name).read_text(encoding="utf-8"))
        for name in ("routes.json", "login.json")
    )
    check_baseline(routes, login, commit)
    check_baseline_images(baseline, routes, login)
    results, errors = read_results([folder / "tests-e2e-browser.xml"])
    assert not errors, errors
    captures = check_scene_captures(folder, commit, index, results)
    report = render(index, commit, captures)
    (folder / "ui-scenes.md").write_text(report, encoding="utf-8")
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(summary).open("a", encoding="utf-8") as out:
            out.write(report)


def test_scene_results_require_all_variants(tmp_path):
    """狭幅の未実行・重複・スキップ・失敗を通常幅の成功で補えない。"""
    import pytest

    report = tmp_path / "browser.xml"
    suite = ElementTree.Element("testsuite")
    for width in ("desktop", "mobile"):
        case = ElementTree.SubElement(suite, "testcase")
        properties = ElementTree.SubElement(case, "properties")
        identity = ElementTree.SubElement(
            properties, "property", name="nodeid", value=f"sample[{width}]"
        )
        ElementTree.SubElement(properties, "property", name="variants", value="2")
        ElementTree.ElementTree(suite).write(report)
        assert missing_cases(report, {"sample"}) == ({"sample"} if width == "desktop" else set())
    identity.set("value", "sample[desktop]")
    ElementTree.ElementTree(suite).write(report)
    assert missing_cases(report, {"sample"}) == {"sample"}
    identity.set("value", "sample[mobile]")
    status = ElementTree.SubElement(case, "skipped")
    ElementTree.ElementTree(suite).write(report)
    assert missing_cases(report, {"sample"}) == {"sample"}
    for tag in ("failure", "error"):
        status.tag = tag
        ElementTree.ElementTree(suite).write(report)
        with pytest.raises(AssertionError, match="失敗"):
            missing_cases(report, {"sample"})


def test_scene_baseline_rejects_stale_or_forbidden():
    """古い認証前証跡と許可外の画面への到達を検出し、未割当を成功として表示しない。"""
    import pytest

    widths = (390, 1440)
    login = {
        "provenance": {"source_sha": "old", "scheme": "light"},
        "states": [{"state": state, "width": w, "masked": True} for state in PHASES for w in widths],
    }
    permissions = {case.role: {"forbidden": False} for case in CASES.values()}
    for route, case in CASES.items():
        permissions[case.role][route] = True
    routes = {
        "provenance": {"source_sha": "new", "scheme": "light"},
        "routes": [
            {"role": case.role, "route": r, "width": w} for r, case in CASES.items() for w in widths
        ],
        "permissions": permissions,
        "denied": [
            {"role": role, "route": "forbidden", "width": w, "denied": True}
            for role in permissions
            for w in widths
        ],
    }
    with pytest.raises(AssertionError, match="scene-source"):
        check_baseline(routes, login, "new")
    login["provenance"]["source_sha"] = "new"
    check_baseline(routes, login, "new")
    permissions["consumer"]["home"] = False
    with pytest.raises(AssertionError, match="scene-permission"):
        check_baseline(routes, login, "new")
    report = render(scene_index(), "new")
    assert report.count("| 未割当 |") == gaps(SCENES)[0]
    assert report.count("| 合計 | 146 |") == 1


def test_scene_baseline_checks_image_identity(tmp_path):
    """欠落、改変、別画面への付け替え、ディレクトリ付き画像名を検出する。"""
    import pytest

    def image(name):
        content = f"合成画像: {name}".encode()
        (tmp_path / name).write_bytes(content)
        return {"image": name, "image_sha256": sha256(content).hexdigest()}

    route = {"route": "example/", "width": 390, **image("route-example-detail-390.png")}
    state = {"state": "new_password", "width": 390, **image("auth-new_password-390.png")}
    routes = {
        "routes": [route],
        "journeys": [
            {"role": role, "width": width, **image(f"journey-{role}-{width}.png")}
            for role in ("consumer", "admin")
            for width in (390, 1440)
        ],
    }
    login = {"states": [state]}
    check_baseline_images(tmp_path, routes, login)

    expected_path = tmp_path / route["image"]
    original = expected_path.read_bytes()
    expected_path.unlink()
    with pytest.raises(AssertionError, match="scene-image-missing"):
        check_baseline_images(tmp_path, routes, login)
    expected_path.write_bytes(b"changed")
    with pytest.raises(AssertionError, match="scene-image-digest"):
        check_baseline_images(tmp_path, routes, login)
    expected_path.write_bytes((tmp_path / state["image"]).read_bytes())
    with pytest.raises(AssertionError, match="scene-image-digest"):
        check_baseline_images(tmp_path, routes, login)
    expected_path.write_bytes(original)
    bad_route = {**route, "image": "../" + route["image"]}
    swapped = {**route, **state, "width": route["width"]}
    for bad in (bad_route, swapped):
        with pytest.raises(AssertionError, match="scene-image-name"):
            check_baseline_images(tmp_path, {**routes, "routes": [bad]}, login)
    check_baseline_images(tmp_path, routes, login)


def test_scene_captures_reject_invalid_runs(tmp_path):
    """同じ場面の写真でも失敗・古い版・別役割・別画面・差替え・不足を拒否する。"""
    import pytest

    target = "test_sample"
    case_name = f"{BROWSER}/test_sample.py::{target}"
    scene = Scene(17.5, "試す", target, capture_role="provider", capture_route="edit/")
    journeys = (Journey(453, "審査", (106,), (), ("edit/",), (scene,)),)
    results = {case_name: []}
    properties = []
    for setting, width in CAPTURE_WIDTHS.items():
        for theme in CAPTURE_THEMES:
            name = f"screenshots/ui-scenes/{scene_image(453, 17.5, 'provider', width, theme)}.png"
            content = (
                b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
                + width.to_bytes(4, "big")
                + b"\x00\x00\x03\xac\x00\x00\x00\x00IEND\xaeB`\x82"
            )
            path = tmp_path / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            highlighted = name.removesuffix(".png") + "-highlight.png"
            marked = content[:-12] + b"marked" + content[-12:]
            (tmp_path / highlighted).write_bytes(marked)
            case = ElementTree.Element("testcase")
            entries = ElementTree.SubElement(case, "properties")
            node = f"{case_name}[{setting}-{theme}]"
            identity = ElementTree.SubElement(entries, "property", name="nodeid", value=node)
            row = {
                "issue": 453,
                "seconds": 17.5,
                "role": "provider",
                "screen": "/edit/sample",
                "width": width,
                "theme": theme,
                "sha": "current",
                "image": name,
                "image_sha256": sha256(content).hexdigest(),
                "highlight": highlighted,
                "highlight_sha256": sha256(marked).hexdigest(),
            }
            prop = ElementTree.SubElement(entries, "property", name="ui_scene", value=json.dumps(row))
            results[case_name].append(case)
            results[node] = [case]
            properties.append((case, identity, prop, row, path))

    def verify():
        return check_scene_captures(tmp_path, "current", {target: case_name}, results, journeys)

    assert len(verify()) == 6
    case, identity, prop, row, path = properties[0]
    for changed, error in (
        ({"sha": "old"}, "scene-capture-source"),
        ({"role": "admin"}, "scene-capture-source"),
        ({"screen": "/tasks"}, "scene-capture-screen"),
        ({"image": "../entry.png"}, "scene-capture-image"),
        ({"image_sha256": "replaced"}, "scene-capture-digest"),
        ({"highlight": "../wrong.png"}, "scene-capture-highlight"),
        ({"highlight_sha256": "replaced"}, "scene-capture-highlight-digest"),
        ({"seconds": 12}, "scene-capture-id"),
    ):
        prop.set("value", json.dumps({**row, **changed}))
        with pytest.raises(AssertionError, match=error):
            verify()
    prop.set("value", json.dumps(row))
    identity.set("value", f"{case_name}[wide-light]")
    with pytest.raises(AssertionError, match="scene-capture-case"):
        verify()
    identity.set("value", f"{case_name}[mobile-light]")
    status = ElementTree.SubElement(case, "skipped")
    with pytest.raises(AssertionError, match="scene-capture-result"):
        verify()
    case.remove(status)
    results[case_name].append(case)
    with pytest.raises(AssertionError, match="scene-capture-id"):
        verify()
    results[case_name].pop()
    results[case_name].pop(0)
    with pytest.raises(AssertionError, match="scene-capture-unobserved"):
        verify()
    results[case_name].insert(0, case)
    subset = [item for item in properties if item[3]["width"] in (390, 1440)]
    cases = tuple(("", row["width"], row["theme"]) for _, _, _, row, _ in subset)
    for _, node, _, _, _ in subset:
        node.set("value", case_name)
    scope = (replace(journeys[0], scenes=(replace(scene, capture_cases=cases),)),)
    assert (
        len(
            check_scene_captures(
                tmp_path,
                "current",
                {target: case_name},
                {case_name: [item[0] for item in subset]},
                scope,
            )
        )
        == 4
    )
    for _, node, _, record, _ in subset:
        size = next(label for label, width in CAPTURE_WIDTHS.items() if width == record["width"])
        node.set("value", f"{case_name}[{size}-{record['theme']}]")
    path.unlink()
    with pytest.raises(AssertionError, match="scene-capture-missing"):
        verify()


if __name__ == "__main__":
    write_report(ROOT / "artifacts")
