"""Static checks that run without discord.py installed."""
import ast
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = ROOT / "cyrox"
COGS = sorted((PKG / "cogs").glob("*.py"))
COGS = [p for p in COGS if p.name != "__init__.py"]


def tree(path):
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


class StaticTests(unittest.TestCase):
    def test_every_embed_goes_through_embeds_py(self):
        for path in list(PKG.rglob("*.py")):
            if path.name == "embeds.py":
                continue
            src = path.read_text(encoding="utf-8")
            self.assertNotRegex(src, r"discord\.Embed\(|\bEmbed\(", f"{path.name} builds an Embed directly (no credit footer)")

    def test_embeds_py_always_sets_footer(self):
        src = (PKG / "embeds.py").read_text(encoding="utf-8")
        self.assertIn("return branded(embed, page)", src)
        self.assertIn("config.BRAND", src)
        self.assertEqual((PKG / "config.py").read_text().count('BRAND = "Made By Shiv"'), 1)

    def test_no_raw_embed_footer_overrides(self):
        for path in COGS:
            self.assertNotIn("set_footer", path.read_text(encoding="utf-8"), path.name)

    def test_every_extension_exists_with_setup(self):
        src = (PKG / "bot.py").read_text(encoding="utf-8")
        exts = re.findall(r'"cyrox\.cogs\.(\w+)"', src)
        self.assertTrue(exts)
        self.assertEqual(sorted(set(exts)), sorted(p.stem for p in COGS), "bot.EXTENSIONS and cogs/ differ")
        for p in COGS:
            self.assertTrue(any(isinstance(n, ast.AsyncFunctionDef) and n.name == "setup" for n in tree(p).body), p.name)

    def test_categories_are_in_catalog(self):
        from cyrox.catalog import CATEGORY_BY_KEY, CATEGORIES

        self.assertEqual(len({c.key for c in CATEGORIES}), len(CATEGORIES))
        for c in CATEGORIES:
            self.assertLessEqual(len(c.description), 100, c.key)  # Discord select-option limit
        self.assertLessEqual(len(CATEGORIES), 100)  # help splits them over several 25-option dropdowns
        used = set()
        for p in COGS:
            for node in ast.walk(tree(p)):
                if isinstance(node, ast.ClassDef):
                    for stmt in node.body:
                        if isinstance(stmt, ast.Assign) and any(getattr(t, "id", "") == "category" for t in stmt.targets):
                            used.add(stmt.value.value)
        self.assertTrue(used)
        self.assertTrue(used <= set(CATEGORY_BY_KEY), used - set(CATEGORY_BY_KEY))
        self.assertLessEqual(len(used), 100)

    def test_commands_have_docstrings_and_guild_checks(self):
        for p in COGS:
            if p.name in ("errors.py",):
                continue
            for node in ast.walk(tree(p)):
                if not isinstance(node, ast.AsyncFunctionDef):
                    continue
                decos = [ast.unparse(d) for d in node.decorator_list]
                is_cmd = any(re.search(r"(commands\.(command|group)|\.command|\.group)\(", d + "(") and "listener" not in d for d in decos)
                if is_cmd:
                    has_help = any("help=" in d for d in decos)
                    self.assertTrue(ast.get_docstring(node) or has_help, f"{p.name}:{node.name} has no docstring or help= (help shows it)")
                    # config-changing commands must carry their own permission check
                    uses_db_write = "update_config" in ast.unparse(node) or "set_json" in ast.unparse(node)
                    if uses_db_write and node.name not in ("prefix",):
                        self.assertTrue(any("has_permissions" in d or "manage_guild" in d or "manage_roles" in d or "guild_owner_only" in d for d in decos),
                                        f"{p.name}:{node.name} writes settings without a permission check")

    def test_persistent_custom_ids_unique_and_prefixed(self):
        ids = []
        for p in COGS:
            ids += re.findall(r'custom_id="([^"]+)"', p.read_text(encoding="utf-8"))
        self.assertTrue(ids)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(i.startswith("cyrox:") for i in ids))

    def test_no_secrets_in_repo(self):
        for p in ROOT.rglob("*.py"):
            self.assertNotRegex(p.read_text(encoding="utf-8"), r"[MN][A-Za-z\d]{23}\.[\w-]{6}\.[\w-]{27}", p.name)


if __name__ == "__main__":
    unittest.main()
