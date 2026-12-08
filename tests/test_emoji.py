import asyncio
import re
import sys
import unittest
from pathlib import Path

from PIL import Image

from cyrox import catalog, emoji

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))


class PackIntegrityTests(unittest.TestCase):
    def test_every_file_is_a_valid_uploadable_emoji(self):
        files = emoji.pack_files()
        self.assertGreaterEqual(len(files), 97)
        for key, path in files.items():
            self.assertRegex(emoji.PREFIX + key, r"^[A-Za-z0-9_]{2,32}$", key)
            self.assertLessEqual(path.stat().st_size, emoji.MAX_UPLOAD_BYTES, f"{path.name} is over 256 KB")
            img = Image.open(path)
            self.assertEqual(img.size, (128, 128), path.name)
            if path.suffix == ".gif":
                self.assertGreater(getattr(img, "n_frames", 1), 1, f"{path.name} is not animated")
            else:
                self.assertEqual(img.mode, "RGBA", path.name)
                self.assertEqual(img.getpixel((0, 0))[3], 0, f"{path.name} corner should be transparent")
                self.assertGreater(img.getpixel((64, 64))[3], 0)

    def test_original_pack_is_intact_and_new_icons_were_added(self):
        import make_emojis
        generated = set(make_emojis.STATIC) | {fname for _, fname in make_emojis.ANIMATED.values()}
        keys = set(emoji.pack_files())
        self.assertTrue(generated <= keys)
        self.assertEqual(len(keys - generated), 71, "the 71 emojis of the original pack must all be present")
        for original in ("tick", "cross", "warning", "online", "lock", "bell_ring", "gear_spin", "security", "shield_pulse", "loading_spin"):
            self.assertIn(original, keys)

    def test_no_name_collisions_between_png_and_gif(self):
        stems = [p.stem for sub in ("png", "gif") for p in (emoji.ASSETS / sub).glob("*") if p.suffix in (".png", ".gif")]
        self.assertEqual(len(stems), len(set(stems)))


class ManifestTests(unittest.TestCase):
    def test_every_category_has_a_pack_icon(self):
        keys = set(emoji.pack_files())
        self.assertEqual({c.key for c in catalog.CATEGORIES}, set(emoji.CATEGORY_ICON))
        for cat, (static, animated) in emoji.CATEGORY_ICON.items():
            self.assertIn(static, keys, cat)
            if animated:
                self.assertIn(animated, keys, cat)

    def test_every_key_has_a_standard_fallback(self):
        for key in emoji.pack_files():
            self.assertTrue(emoji.e(key), f"{key} has no fallback")

    def test_every_pack_emoji_is_used_somewhere(self):
        keys = set(emoji.pack_files())
        used = {v for pair in emoji.CATEGORY_ICON.values() for v in pair if v} | set(emoji.UNICODE_MAP.values()) | set(emoji.BUTTON_MAP.values())
        sources = "\n".join(p.read_text(encoding="utf-8") for p in list((ROOT / "cyrox").glob("*.py")) + list((ROOT / "cyrox" / "cogs").glob("*.py"))
                            if p.name not in ("emoji.py",))
        for key in keys - used:
            if re.search(r"""['"]""" + re.escape(key) + r"""['"]""", sources):
                used.add(key)
        self.assertEqual(sorted(keys - used), [], "pack emojis that nothing uses")

    def test_unicode_map_values_exist_and_buttons_keep_next_arrow(self):
        keys = set(emoji.pack_files())
        self.assertTrue(set(emoji.UNICODE_MAP.values()) <= keys)
        self.assertEqual(emoji.BUTTON_MAP["▶️"], "arrow_right")
        self.assertEqual(emoji.UNICODE_MAP["▶️"], "play")
        for protected in ("🔴", "🟡", "⚪"):  # Connect Four pieces must never be swapped
            self.assertNotIn(protected, emoji.UNICODE_MAP)


class SubstitutionTests(unittest.TestCase):
    def setUp(self):
        emoji.REGISTRY.clear()

    def tearDown(self):
        emoji.REGISTRY.clear()

    def test_without_registry_nothing_changes(self):
        self.assertEqual(emoji.sub("✅ done 🔒"), "✅ done 🔒")
        self.assertEqual(emoji.e("tick"), "✅")
        self.assertEqual(emoji.e("tick_pulse"), "✅")
        self.assertEqual(emoji.category_icon("games"), "🎮")
        self.assertIsNone(emoji.sub(None))

    def test_with_registry_unicode_is_swapped(self):
        emoji.REGISTRY.update({"tick": "<:cx_tick:1>", "lock": "<:cx_lock:2>", "online": "<:cx_online:3>", "offline": "<:cx_offline:4>", "bell_ring": "<a:cx_bell_ring:5>"})
        self.assertEqual(emoji.sub("✅ done 🔒"), "<:cx_tick:1> done <:cx_lock:2>")
        self.assertEqual(emoji.sub("🔔 ding"), "<a:cx_bell_ring:5> ding")
        self.assertEqual(emoji.sub("Status: 🟢 On / 🔴 Off"), "Status: <:cx_online:3> On / <:cx_offline:4> Off")
        self.assertEqual(emoji.sub("🟢 `antilink`"), "<:cx_online:3> `antilink`")
        # icons that are not uploaded stay as they were
        self.assertEqual(emoji.sub("❌ nope"), "❌ nope")
        # game pieces and roulette colours are untouched
        self.assertEqual(emoji.sub("🔴🟡⚪ 🟢 **0**"), "🔴🟡⚪ 🟢 **0**")
        self.assertEqual(emoji.e("tick"), "<:cx_tick:1>")

    def test_length_guard_keeps_original_when_the_result_would_not_fit(self):
        emoji.REGISTRY["tick"] = "<:cx_tick:123456789012345678>"
        text = "✅" * 100
        self.assertEqual(emoji.sub(text, limit=150), text)
        self.assertEqual(len(emoji.sub(text, limit=4096)), 100 * len("<:cx_tick:123456789012345678>"))

    def test_category_icon_prefers_animated_when_asked(self):
        emoji.REGISTRY.update({"music": "<:cx_music:1>", "music_bounce": "<a:cx_music_bounce:2>"})
        self.assertEqual(emoji.category_icon("music"), "<:cx_music:1>")
        self.assertEqual(emoji.category_icon("music", animated=True), "<a:cx_music_bounce:2>")
        self.assertEqual(emoji.category_icon("moderation", animated=True), emoji.e("moderation"))  # no animation exists


class FakeEmoji:
    def __init__(self, name, animated=False, id_=1):
        self.name, self.animated, self.id, self.deleted = name, animated, id_, False

    def __str__(self):
        return f"<{'a' if self.animated else ''}:{self.name}:{self.id}>"

    async def delete(self):
        self.deleted = True


class FakeBot:
    def __init__(self, existing=(), fail_names=(), list_fails=False):
        self.existing, self.created, self.fail_names, self.list_fails = list(existing), [], set(fail_names), list_fails

    async def fetch_application_emojis(self):
        if self.list_fails:
            raise RuntimeError("forbidden")
        return self.existing

    async def create_application_emoji(self, *, name, image):
        if name in self.fail_names:
            raise RuntimeError("rate limited")
        self.created.append((name, len(image)))
        return FakeEmoji(name, name.endswith(("_pulse", "_blink")) or image[:3] == b"GIF", 100 + len(self.created))


class SyncTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        emoji.REGISTRY.clear()

    def tearDown(self):
        emoji.REGISTRY.clear()

    async def test_uploads_only_what_is_missing_and_reuses_the_rest(self):
        bot = FakeBot(existing=[FakeEmoji("cx_tick", id_=77), FakeEmoji("someone_elses", id_=5)])
        await emoji.sync(bot, delay=0)
        total = len(emoji.pack_files())
        self.assertEqual(len(emoji.REGISTRY), total)
        self.assertEqual(len(bot.created), total - 1)
        self.assertNotIn("cx_tick", [n for n, _ in bot.created])
        self.assertEqual(emoji.REGISTRY["tick"], "<:cx_tick:77>")
        self.assertTrue(all(n.startswith("cx_") for n, _ in bot.created))
        again = FakeBot(existing=[FakeEmoji(emoji.PREFIX + k, id_=i) for i, k in enumerate(emoji.pack_files(), 1)])
        await emoji.sync(again, delay=0)
        self.assertEqual(again.created, [])

    async def test_one_failed_upload_does_not_stop_the_rest(self):
        bot = FakeBot(fail_names={"cx_ban"})
        await emoji.sync(bot, delay=0)
        self.assertNotIn("ban", emoji.REGISTRY)
        self.assertEqual(emoji.e("ban"), "🚫")
        self.assertEqual(len(emoji.REGISTRY), len(emoji.pack_files()) - 1)

    async def test_listing_failure_keeps_standard_emoji(self):
        await emoji.sync(FakeBot(list_fails=True), delay=0)
        self.assertEqual(emoji.REGISTRY, {})
        self.assertEqual(emoji.e("tick"), "✅")

    async def test_force_replaces_existing(self):
        old = FakeEmoji("cx_tick", id_=9)
        bot = FakeBot(existing=[old])
        await emoji.sync(bot, force=True, delay=0)
        self.assertTrue(old.deleted)
        self.assertIn("cx_tick", [n for n, _ in bot.created])


if __name__ == "__main__":
    unittest.main()
