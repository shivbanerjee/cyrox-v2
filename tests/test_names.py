"""Poor man's pyflakes: flags names that are read but never defined, imported or builtin.

Catches typos and forgotten imports in code that cannot be imported without discord.py installed.
"""
import ast
import builtins
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent / "cyrox"


def _stores(node):
    names = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
            names.add(n.id)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(n.name)
        elif isinstance(n, ast.arg):
            names.add(n.arg)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names:
                names.add((a.asname or a.name).split(".")[0])
        elif isinstance(n, ast.ExceptHandler) and n.name:
            names.add(n.name)
    return names


class NameTests(unittest.TestCase):
    def test_no_undefined_names(self):
        problems = []
        for path in sorted(PKG.rglob("*.py")) + [PKG.parent / "main.py"]:
            tree = ast.parse(path.read_text(encoding="utf-8"))
            known = _stores(tree) | set(dir(builtins)) | {"__file__", "__name__"}
            for n in ast.walk(tree):
                if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id not in known:
                    problems.append(f"{path.name}:{n.lineno} undefined name {n.id!r}")
        self.assertEqual(problems, [])

    def test_attribute_calls_on_embeds_exist(self):
        src = (PKG / "embeds.py").read_text(encoding="utf-8")
        defined = {n.name for n in ast.parse(src).body if isinstance(n, ast.FunctionDef)}
        for path in (PKG / "cogs").glob("*.py"):
            for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "embeds":
                    self.assertIn(n.attr, defined, f"{path.name}:{n.lineno} embeds.{n.attr} does not exist")

    def test_imports_resolve_inside_package(self):
        for path in PKG.rglob("*.py"):
            for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(n, ast.ImportFrom) and n.level:
                    base = path.parent if n.level == 1 else path.parent.parent
                    target = base / (n.module.replace(".", "/") if n.module else "")
                    if n.module:
                        self.assertTrue(target.with_suffix(".py").exists() or (target / "__init__.py").exists(), f"{path.name}: bad import {n.module}")
                        mod_src = ast.parse(target.with_suffix(".py").read_text(encoding="utf-8")) if target.with_suffix(".py").exists() else None
                        if mod_src:
                            exported = _stores(mod_src)
                            for a in n.names:
                                self.assertIn(a.name, exported, f"{path.name}: {n.module} has no {a.name}")


if __name__ == "__main__":
    unittest.main()
