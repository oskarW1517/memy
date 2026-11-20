"""Find project modules that are never imported (dead code candidates).

Scans launcher.py + modules/ + dashboard/ + tests/, resolves absolute and
relative imports, and reports which .py files nothing references. Files only
referenced by tests are reported separately.
"""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def collect_files():
    files = [ROOT / "launcher.py"]
    for d in ("modules", "dashboard", "tests"):
        base = ROOT / d
        if base.exists():
            files.extend(sorted(base.rglob("*.py")))
    return files


FILES = collect_files()


def dotname(p: Path) -> str:
    rel = p.relative_to(ROOT).with_suffix("")
    parts = list(rel.parts)
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


FILE_DOTS = {dotname(f): f for f in FILES}

# imported[dotted_module_path] -> set of files that import it
imported: dict[str, set[Path]] = {}


def record(name: str, src: Path) -> None:
    if name and (name in FILE_DOTS or any(k.startswith(name + ".") for k in FILE_DOTS)):
        imported.setdefault(name, set()).add(src)


for f in FILES:
    tree = ast.parse(f.read_text(encoding="utf-8"))
    pkg_parts = list(f.relative_to(ROOT).parent.parts)  # e.g. ["modules", "ranking"]

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                record(a.name, f)
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module:
                record(node.module, f)
                for a in node.names:
                    record(f"{node.module}.{a.name}", f)
            elif node.level > 0:
                base = pkg_parts[: len(pkg_parts) - (node.level - 1)]
                mod = ".".join(base + ([node.module] if node.module else []))
                record(mod, f)
                for a in node.names:
                    record(f"{mod}.{a.name}" if mod else a.name, f)

prod_files = {f for f in FILES if "tests" not in f.parts}
test_files = set(FILES) - prod_files

print("== NEVER IMPORTED (dead code candidates) ==")
for dot in sorted(FILE_DOTS):
    if FILE_DOTS[dot].name == "__init__.py":
        continue  # package init is used whenever its parent path is imported
    users = imported.get(dot, set())
    if not users:
        print(f"  {dot}   <- nothing imports it")

print("\n== ONLY USED BY TESTS (not wired into product) ==")
for dot in sorted(FILE_DOTS):
    if dot.endswith("__init__"):
        continue
    users = imported.get(dot, set())
    if users and users <= test_files:
        print(f"  {dot}   <- only tests/{sorted(u.name for u in users)}")

print("\n== ENTRY / PACKAGE INIT (always considered used) ==")
for dot in sorted(FILE_DOTS):
    if dot == "launcher" or dot.endswith("__init__"):
        print(f"  {dot}")
