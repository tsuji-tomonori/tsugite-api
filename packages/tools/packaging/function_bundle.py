"""ハンドラーから参照するローカルモジュールと明示した資材だけを関数に同梱する。"""

import ast
import shutil
from importlib.util import resolve_name
from pathlib import Path


def imports(path, relative):
    package = ".".join(relative.parent.parts)
    for node in ast.walk(ast.parse(path.read_bytes())):
        if isinstance(node, ast.Import):
            yield from (item.name for item in node.names)
        elif isinstance(node, ast.ImportFrom):
            module = resolve_name("." * node.level + (node.module or ""), package)
            yield module
            yield from (f"{module}.{item.name}" for item in node.names)


def bundle(source, target, handler, extras=()):
    pending = [Path(handler), *extras]
    copied = set()
    if target.exists():
        shutil.rmtree(target)
    while pending:
        relative = pending.pop()
        if relative in copied:
            continue
        copied.add(relative)
        path = source / relative
        dest = target / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dest)
        if relative.suffix != ".py":
            continue
        for module in imports(path, relative):
            parts = Path(*module.split("."))
            for directory in (parts, *parts.parents):
                init = directory / "__init__.py"
                if (source / init).is_file() and init not in copied:
                    pending.append(init)
            candidate = parts.with_suffix(".py")
            if (source / candidate).is_file() and candidate not in copied:
                pending.append(candidate)
