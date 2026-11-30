"""Architecture guard: the dependency rule is enforced by a test, not by convention.

    core -> domain -> governance -> stores -> pipeline -> orchestration -> interfaces

A module may import only from its own layer or layers to its LEFT. Inside `pipeline`, stage sN may import
only stages s1..sN. Lazy (function-level) imports count too.
"""

import ast
from pathlib import Path

PKG = Path(__file__).resolve().parents[2] / "src" / "skillpath"
LAYERS = ["core", "domain", "governance", "stores", "pipeline", "orchestration", "interfaces"]


def _imports(path: Path) -> set[str]:
    out = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("skillpath"):
            out.add(node.module)
            out.update(f"{node.module}.{a.name}" for a in node.names)
        elif isinstance(node, ast.Import):
            out.update(a.name for a in node.names if a.name.startswith("skillpath"))
    return out


def _layer(module: str) -> str | None:
    parts = module.split(".")
    return parts[1] if len(parts) > 1 and parts[1] in LAYERS else None


def _stage(module: str) -> int | None:
    parts = module.split(".")
    if len(parts) > 2 and parts[1] == "pipeline" and parts[2].startswith("s") and parts[2][1].isdigit():
        return int(parts[2][1])
    return None


def test_dependency_rule():
    violations = []
    for f in PKG.rglob("*.py"):
        me = "skillpath." + ".".join(f.relative_to(PKG).with_suffix("").parts)
        my_layer, my_stage = _layer(me), _stage(me)
        if my_layer is None:
            continue
        for imp in _imports(f):
            other = _layer(imp)
            if other and LAYERS.index(other) > LAYERS.index(my_layer):
                violations.append(f"{me} -> {imp}  ({my_layer} may not import {other})")
            if my_stage and _stage(imp) and _stage(imp) > my_stage:
                violations.append(f"{me} -> {imp}  (stage s{my_stage} may not import later stage s{_stage(imp)})")
    assert not violations, "\n".join(sorted(set(violations)))


def test_every_layer_exists():
    assert all((PKG / layer).is_dir() for layer in LAYERS)
