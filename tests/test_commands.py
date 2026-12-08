"""Static census of every bot command: names/aliases must be unique (discord.py refuses to load a duplicate)."""
import ast
import re
import unittest
from collections import defaultdict
from pathlib import Path

COGS = sorted(p for p in (Path(__file__).resolve().parent.parent / "cyrox" / "cogs").glob("*.py") if p.name != "__init__.py")
FACTORIES = {"_text_command", "_bank_command", "_action_command", "_effect_command", "_unit_command"}
MIN_TOTAL_COMMANDS = 600


def _const(node):
    return node.value if isinstance(node, ast.Constant) else None


def _aliases(node):
    return [_const(e) for e in node.elts if _const(e)] if isinstance(node, (ast.List, ast.Tuple)) else []


def census():
    """Returns (top_level: {name_or_alias: origin}, duplicates: [str], total: int, per_file: {file: count})."""
    top, dups, total, per_file = {}, [], 0, defaultdict(int)
    scoped = defaultdict(dict)

    def register(table, key, origin):
        key = key.lower()
        if key in table:
            dups.append(f"{key!r}: {origin} clashes with {table[key]}")
        table[key] = origin

    for path in COGS:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for cls in (n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)):
            for node in cls.body:
                if isinstance(node, ast.AsyncFunctionDef):
                    for deco in node.decorator_list:
                        if not (isinstance(deco, ast.Call) and isinstance(deco.func, ast.Attribute) and deco.func.attr in ("command", "group")):
                            continue
                        kw = {k.arg: k.value for k in deco.keywords}
                        name = _const(kw["name"]) if "name" in kw else node.name
                        aliases = _aliases(kw.get("aliases"))
                        owner = deco.func.value
                        if isinstance(owner, ast.Name) and owner.id == "commands":
                            table, origin = top, f"{path.name}:{node.name}"
                        else:
                            table, origin = scoped[(path.name, ast.unparse(owner))], f"{path.name}:{node.name}"
                        register(table, name, origin)
                        for a in aliases:
                            register(table, a, origin)
                        total += 1
                        per_file[path.name] += 1
                elif isinstance(node, ast.Assign) and isinstance(node.value, ast.Call) and getattr(node.value.func, "id", None) in FACTORIES:
                    call = node.value
                    name = _const(call.args[0])
                    aliases = _aliases(call.args[4]) if len(call.args) > 4 else _aliases(next((k.value for k in call.keywords if k.arg == "aliases"), None))
                    origin = f"{path.name}:{node.targets[0].id}"
                    register(top, name, origin)
                    for a in aliases:
                        register(top, a, origin)
                    total += 1
                    per_file[path.name] += 1
    return top, dups, total, per_file


class CommandCensusTests(unittest.TestCase):
    def test_no_duplicate_command_names_or_aliases(self):
        _, dups, _, _ = census()
        self.assertEqual(dups, [], "discord.py raises CommandRegistrationError on these at startup")

    def test_names_are_valid(self):
        top, _, _, _ = census()
        for name in top:
            self.assertRegex(name, r"^[a-z0-9_\-]{1,32}$", name)

    def test_total_command_count(self):
        _, _, total, per_file = census()
        self.assertGreaterEqual(total, MIN_TOTAL_COMMANDS, sorted(per_file.items(), key=lambda kv: -kv[1]))


if __name__ == "__main__":
    unittest.main()
