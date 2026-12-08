import asyncio
import random
import unittest

from cyrox import utils
from cyrox.db import Database


class UtilsTests(unittest.TestCase):
    def test_parse_duration(self):
        self.assertEqual(utils.parse_duration("10m"), 600)
        self.assertEqual(utils.parse_duration("1h30m"), 5400)
        self.assertEqual(utils.parse_duration("1d 2h"), 93600)
        self.assertEqual(utils.parse_duration("2w"), 1209600)
        for bad in ("", "abc", "10", "0s", "-5m", "5x", "m5", "1h30"):
            self.assertIsNone(utils.parse_duration(bad), bad)

    def test_fmt_duration(self):
        self.assertEqual(utils.fmt_duration(0), "0s")
        self.assertEqual(utils.fmt_duration(3661), "1h 1m 1s")
        self.assertEqual(utils.fmt_duration(86400), "1d")

    def test_render_template(self):
        out = utils.render_template("Hi {user} in {server} #{count} {unknown} {__class__}", {"user": "@a", "server": "S", "count": "5"})
        self.assertEqual(out, "Hi @a in S #5 {unknown} {__class__}")

    def test_xp_math(self):
        self.assertEqual(utils.xp_for_next(0), 100)
        self.assertEqual(utils.xp_for_next(1), 155)
        self.assertEqual(utils.level_from_xp(0), (0, 0, 100))
        self.assertEqual(utils.level_from_xp(99), (0, 99, 100))
        self.assertEqual(utils.level_from_xp(100), (1, 0, 155))
        self.assertEqual(utils.level_from_xp(255), (2, 0, utils.xp_for_next(2)))
        self.assertEqual(utils.level_from_xp(-5)[0], 0)
        lvl, prog, need = utils.level_from_xp(10_000_000)
        self.assertTrue(lvl > 100 and 0 <= prog < need)

    def test_progress_bar(self):
        self.assertEqual(utils.progress_bar(0), "▱" * 10)
        self.assertEqual(utils.progress_bar(1), "▰" * 10)
        self.assertEqual(utils.progress_bar(5), "▰" * 10)
        self.assertEqual(utils.progress_bar(0.5), "▰" * 5 + "▱" * 5)

    def test_misc(self):
        self.assertEqual(utils.clamp(50, 1, 20), 20)
        self.assertEqual(utils.truncate("abcdef", 4), "abc…")
        self.assertEqual(utils.truncate("abc", 4), "abc")
        self.assertEqual([list(c) for c in utils.chunk([1, 2, 3], 2)], [[1, 2], [3]])
        self.assertEqual(len(utils.chunk([], 5)), 1)
        self.assertEqual(utils.channel_slug("Playz!! ✨"), "playz")
        self.assertEqual(utils.channel_slug("✨"), "user")

    def test_pick_winners(self):
        rng = random.Random(1)
        w = utils.pick_winners([1, 2, 2, 3], 5, rng)
        self.assertEqual(sorted(w), [1, 2, 3])
        self.assertEqual(utils.pick_winners([], 2, rng), [])
        self.assertEqual(len(utils.pick_winners(range(100), 3, rng)), 3)


class DatabaseTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.db = Database(":memory:")
        await self.db.init()

    async def asyncTearDown(self):
        await self.db.close()

    async def test_settings_roundtrip_and_defaults(self):
        defaults = {"enabled": False, "limit": 3, "nested": [1]}
        cfg = await self.db.get_config(1, "x", defaults)
        self.assertEqual(cfg, defaults)
        cfg["nested"].append(2)  # must not leak into the shared defaults
        self.assertEqual(defaults["nested"], [1])
        await self.db.update_config(1, "x", defaults, enabled=True)
        cfg = await self.db.get_config(1, "x", defaults)
        self.assertTrue(cfg["enabled"] and cfg["limit"] == 3)
        self.assertEqual((await self.db.get_config(2, "x", defaults))["enabled"], False)  # other guild untouched
        # newly added option shows up for guilds with older stored config
        bigger = dict(defaults, newopt=7)
        self.assertEqual((await self.db.get_config(1, "x", bigger))["newopt"], 7)

    async def test_get_json_default_is_copied(self):
        d = await self.db.get_json(5, "k", {"a": []})
        d["a"].append(1)
        self.assertEqual(await self.db.get_json(5, "k", {"a": []}), {"a": []})

    async def test_warns_and_upsert(self):
        wid = await self.db.insert("INSERT INTO warns (guild_id,user_id,moderator_id,reason,created_at) VALUES (1,2,3,'r',0)")
        self.assertEqual(wid, 1)
        self.assertEqual(await self.db.execute("DELETE FROM warns WHERE id=? AND guild_id=?", (wid, 1)), 1)
        self.assertEqual(await self.db.execute("DELETE FROM warns WHERE id=? AND guild_id=?", (wid, 1)), 0)
        for xp in (10, 20):
            await self.db.execute(
                "INSERT INTO xp (guild_id,user_id,xp,level,last_msg) VALUES (1,1,?,0,0) "
                "ON CONFLICT(guild_id,user_id) DO UPDATE SET xp=excluded.xp", (xp,))
        row = await self.db.fetchone("SELECT COUNT(*) AS n, MAX(xp) AS m FROM xp")
        self.assertEqual((row["n"], row["m"]), (1, 20))
        pos = await self.db.fetchone("SELECT COUNT(*) + 1 AS pos FROM xp WHERE guild_id=1 AND xp>?", (5,))
        self.assertEqual(pos["pos"], 2)

    async def test_giveaway_end_claim_is_single_use(self):
        gid = await self.db.insert("INSERT INTO giveaways (guild_id,channel_id,message_id,prize,winners,end_at,host_id) VALUES (1,1,1,'p',1,0,1)")
        self.assertEqual(await self.db.execute("UPDATE giveaways SET ended=1 WHERE id=? AND ended=0", (gid,)), 1)
        self.assertEqual(await self.db.execute("UPDATE giveaways SET ended=1 WHERE id=? AND ended=0", (gid,)), 0)

    async def test_use_before_init(self):
        with self.assertRaises(RuntimeError):
            await Database(":memory:").fetchone("SELECT 1")


if __name__ == "__main__":
    unittest.main()
