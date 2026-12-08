import asyncio
import io
import random
import unittest

from PIL import Image

from cyrox import boards, imaging, lastfm_parse, roleplay_data
from cyrox.db import Database
from cyrox.music_queue import MAX_QUEUE, MusicQueue, Track, fmt_length


def T(name, requester=1):
    return Track(name, f"https://x/{name}", 60, requester)


class MusicQueueTests(unittest.TestCase):
    def test_basic_flow(self):
        q = MusicQueue()
        for n in "abc":
            q.add(T(n))
        self.assertEqual(q.advance().title, "a")
        self.assertEqual(q.advance().title, "b")
        self.assertEqual(q.advance().title, "c")
        self.assertIsNone(q.advance())
        self.assertIsNone(q.current)

    def test_loop_track_and_skip(self):
        q = MusicQueue()
        q.add(T("a")); q.add(T("b"))
        q.advance()
        q.loop = "track"
        self.assertEqual(q.advance().title, "a")           # natural end repeats
        self.assertEqual(q.advance(force=True).title, "b")  # skip ignores the track loop
        self.assertEqual([t.title for t in q.items], ["a"])  # the skipped track goes to the back

    def test_loop_queue(self):
        q = MusicQueue()
        q.add(T("a")); q.add(T("b"))
        q.loop = "queue"
        titles = [q.advance().title for _ in range(5)]
        self.assertEqual(titles, ["a", "b", "a", "b", "a"])

    def test_history_previous_skipto_move(self):
        q = MusicQueue()
        for n in "abcde":
            q.add(T(n))
        q.advance(); q.advance()                      # a done, b playing
        self.assertEqual([t.title for t in q.history], ["a"])
        self.assertEqual(q.previous().title, "a")      # back to a, b goes right after it
        self.assertIsNone(q.current)
        self.assertEqual([t.title for t in q.items], ["a", "b", "c", "d", "e"])
        self.assertEqual(q.advance().title, "a")
        self.assertEqual(q.skip_to(3).title, "d")      # drops b and c
        self.assertEqual([t.title for t in q.items], ["d", "e"])
        self.assertEqual(q.move(2, 1).title, "e")
        self.assertEqual([t.title for t in q.items], ["e", "d"])
        for bad in ((0, 1), (3, 1), (1, 9)):
            with self.assertRaises(IndexError):
                q.move(*bad)
        with self.assertRaises(IndexError):
            q.skip_to(5)
        q.add_front(T("z"))
        self.assertEqual(q.items[0].title, "z")
        self.assertTrue(q.restart_current())
        self.assertIsNone(q.current)
        self.assertEqual(q.items[0].title, "a")
        self.assertFalse(MusicQueue().restart_current())
        self.assertIsNone(MusicQueue().previous())

    def test_remove_clear_shuffle_stop_limits(self):
        q = MusicQueue()
        for n in "abcd":
            q.add(T(n))
        self.assertEqual(q.remove(2).title, "b")
        with self.assertRaises(IndexError):
            q.remove(0)
        with self.assertRaises(IndexError):
            q.remove(9)
        q.shuffle(random.Random(3))
        self.assertEqual(sorted(t.title for t in q.items), ["a", "c", "d"])
        q.advance()
        q.stop()
        self.assertIsNone(q.current)
        self.assertEqual(len(q), 0)
        for i in range(MAX_QUEUE):
            q.add(T(str(i)))
        with self.assertRaises(ValueError):
            q.add(T("overflow"))

    def test_fmt_length(self):
        self.assertEqual(fmt_length(None), "?")
        self.assertEqual(fmt_length(65), "1:05")
        self.assertEqual(fmt_length(3661), "1:01:01")


def png(size=(120, 80), color=(200, 30, 30, 255)):
    buf = io.BytesIO()
    Image.new("RGBA", size, color).save(buf, format="PNG")
    return buf.getvalue()


class ImagingTests(unittest.TestCase):
    def test_every_effect_keeps_size_and_returns_png(self):
        data = png()
        special = {"rotate": (80, 120), "wide": (240, 80), "tall": (120, 160), "tiny": (30, 20), "circle": (80, 80), "border": (128, 88)}
        self.assertEqual(len(imaging.EFFECTS), len(set(imaging.EFFECTS)))
        self.assertGreaterEqual(len(imaging.EFFECTS), 33)
        for name in imaging.EFFECTS:
            out = Image.open(io.BytesIO(imaging.process_effect(data, name)))
            self.assertEqual(out.size, special.get(name, (120, 80)), name)
            self.assertEqual(out.format, "PNG")

    def test_effects_do_what_they_say(self):
        img = Image.new("RGBA", (10, 10), (255, 0, 0, 255))
        self.assertEqual(imaging.apply_effect(img, "invert").getpixel((0, 0)), (0, 255, 255, 255))
        r, g, b, a = imaging.apply_effect(img, "grayscale").getpixel((0, 0))
        self.assertTrue(r == g == b and a == 255)
        left_right = Image.new("RGBA", (4, 1)); left_right.putpixel((0, 0), (255, 0, 0, 255))
        self.assertEqual(imaging.apply_effect(left_right, "mirror").getpixel((3, 0))[:3], (255, 0, 0))

    def test_transparency_is_preserved(self):
        img = Image.new("RGBA", (6, 6), (255, 0, 0, 0))
        self.assertEqual(imaging.apply_effect(img, "invert").getpixel((0, 0))[3], 0)

    def test_meme_draws_something_and_keeps_size(self):
        base = Image.new("RGBA", (400, 300), (0, 0, 0, 255))
        out = imaging.meme(base, "top text", "bottom text that is quite a bit longer than the top one")
        self.assertEqual(out.size, base.size)
        self.assertNotEqual(out.tobytes(), base.tobytes())
        self.assertEqual(imaging.meme(base, "", "").tobytes(), base.tobytes())

    def test_wrap_text(self):
        measure = lambda s: len(s) * 10
        self.assertEqual(imaging.wrap_text("aa bb cc dd", None, 55, measure), ["aa bb", "cc dd"])
        self.assertEqual(imaging.wrap_text("superlongword x", None, 30, measure), ["superlongword", "x"])
        self.assertEqual(imaging.wrap_text("", None, 30, measure), [])

    def test_new_effects_do_what_they_say(self):
        red = Image.new("RGBA", (40, 40), (200, 50, 50, 255))
        r, g, b, a = imaging.apply_effect(red, "duotone").getpixel((5, 5))
        self.assertTrue(b > 30 and a == 255)
        self.assertEqual(imaging.apply_effect(red, "rotate180").getpixel((0, 0)), (200, 50, 50, 255))
        circle = imaging.apply_effect(Image.new("RGBA", (50, 30), (255, 255, 255, 255)), "circle")
        self.assertEqual(circle.size, (30, 30))
        self.assertEqual(circle.getpixel((0, 0))[3], 0)       # corner is transparent
        self.assertEqual(circle.getpixel((15, 15))[3], 255)   # centre is opaque
        rounded = imaging.apply_effect(Image.new("RGBA", (80, 80), (255, 255, 255, 255)), "rounded")
        self.assertEqual(rounded.getpixel((0, 0))[3], 0)
        self.assertEqual(rounded.getpixel((40, 40))[3], 255)
        gray = Image.new("RGBA", (30, 30), (120, 120, 120, 255))
        self.assertGreater(imaging.apply_effect(gray, "brighten").getpixel((3, 3))[0], 120)
        self.assertLess(imaging.apply_effect(gray, "darken").getpixel((3, 3))[0], 120)
        with_alpha = Image.new("RGBA", (20, 20), (255, 0, 0, 0))
        for name in imaging.EXTRA_EFFECTS:
            if name not in ("border", "circle", "rounded", "wide", "tall", "tiny"):
                self.assertEqual(imaging.apply_effect(with_alpha, name).getpixel((2, 2))[3], 0, name)

    def test_palette_and_resize(self):
        img = Image.new("RGB", (100, 100), (255, 0, 0))
        img.paste((0, 0, 255), (0, 0, 100, 30))
        pal = imaging.palette(img, 3)
        self.assertEqual(len(pal), len(set(pal)))
        self.assertTrue(any(c[0] > 200 for c in pal) and any(c[2] > 200 for c in pal))
        self.assertEqual(imaging.palette_image(pal).size, (80 * len(pal), 80))
        self.assertEqual(imaging.resize_to(img, 50, 20).size, (50, 20))
        for bad in ((0, 10), (10, 3000), (-1, 5)):
            with self.assertRaises(imaging.ImageError):
                imaging.resize_to(img, *bad)

    def test_bad_inputs_are_rejected_with_safe_messages(self):
        with self.assertRaises(imaging.ImageError):
            imaging.load_image(b"not an image")
        with self.assertRaises(imaging.ImageError):
            imaging.load_image(b"x" * (imaging.MAX_BYTES + 1))
        with self.assertRaises(imaging.ImageError):
            imaging.apply_effect(Image.new("RGBA", (2, 2)), "nope")

    def test_big_image_is_downscaled_and_pixel_cap_enforced(self):
        big = imaging.load_image(png((3000, 1500)))
        self.assertLessEqual(max(big.size), imaging.MAX_SIDE)
        old = imaging.MAX_PIXELS
        imaging.MAX_PIXELS = 100
        try:
            with self.assertRaises(imaging.ImageError):
                imaging.load_image(png((50, 50)))
        finally:
            imaging.MAX_PIXELS = old

    def test_animated_gif_uses_first_frame(self):
        frames = [Image.new("RGB", (20, 20), c) for c in ("red", "blue")]
        buf = io.BytesIO()
        frames[0].save(buf, format="GIF", save_all=True, append_images=frames[1:])
        self.assertEqual(imaging.load_image(buf.getvalue()).size, (20, 20))


class LastFmParseTests(unittest.TestCase):
    # Fixtures follow the documented Last.fm 2.0 JSON layout (written from the docs, not captured live).
    RECENT = {"recenttracks": {"track": [
        {"artist": {"#text": "Artist A"}, "name": "Song", "album": {"#text": "Album"}, "url": "https://last.fm/x",
         "image": [{"#text": "s.png", "size": "small"}, {"#text": "l.png", "size": "large"}], "@attr": {"nowplaying": "true"}},
        {"artist": {"#text": "B"}, "name": "Older", "album": {"#text": ""}, "url": "", "image": [], "date": {"uts": "1"}}]}}

    def test_recent(self):
        a, b = lastfm_parse.parse_recent(self.RECENT)
        self.assertTrue(a.now_playing and a.artist == "Artist A" and a.cover == "l.png")
        self.assertFalse(b.now_playing)
        self.assertIsNone(b.cover)

    def test_single_item_not_wrapped_in_list(self):
        one = {"recenttracks": {"track": self.RECENT["recenttracks"]["track"][0]}}
        self.assertEqual(len(lastfm_parse.parse_recent(one)), 1)
        self.assertEqual(lastfm_parse.parse_recent({"recenttracks": {}}), [])

    def test_top(self):
        data = {"toptracks": {"track": [{"name": "T", "playcount": "12", "artist": {"name": "Z"}}, {"name": "U", "playcount": "x", "artist": {"name": "Y"}}]}}
        self.assertEqual(lastfm_parse.parse_top(data, "tracks"), [("T", 12, "Z"), ("U", 0, "Y")])
        artists = {"topartists": {"artist": [{"name": "A", "playcount": "5"}]}}
        self.assertEqual(lastfm_parse.parse_top(artists, "artists"), [("A", 5, "")])

    def test_errors_and_usernames(self):
        with self.assertRaises(lastfm_parse.LastFmError):
            lastfm_parse.parse_recent({"error": 6, "message": "User not found"})
        with self.assertRaises(lastfm_parse.LastFmError):
            lastfm_parse.check_error({"error": 26})
        for ok in ("rj", "Some_User-1"):
            self.assertTrue(lastfm_parse.valid_username(ok), ok)
        for bad in ("", "a", "1abc", "has space", "x" * 16, "a/b", "a&b=c"):
            self.assertFalse(lastfm_parse.valid_username(bad), bad)
        self.assertEqual(set(lastfm_parse.PERIODS.values()), {"7day", "1month", "3month", "6month", "12month", "overall"})


class RoleplayDataTests(unittest.TestCase):
    def test_table(self):
        for name, (with_target, solo) in roleplay_data.ACTIONS.items():
            self.assertIn("{a}", with_target)
            self.assertIn("{b}", with_target, name)
            if solo is not None:
                self.assertNotIn("{b}", solo)
        self.assertTrue(roleplay_data.API_BASE.startswith("https://nekos.best/"))
        self.assertGreaterEqual(len(roleplay_data.ACTIONS), 45)
        self.assertTrue(all(n.isalpha() and n == n.lower() for n in roleplay_data.ACTIONS))

    def test_first_result(self):
        ok = {"results": [{"url": "https://nekos.best/api/v2/hug/1.gif", "anime_name": "Show"}]}
        self.assertEqual(roleplay_data.first_result(ok), ("https://nekos.best/api/v2/hug/1.gif", "Show"))
        for bad in ({}, {"results": []}, {"results": [{"url": "http://insecure/x.gif"}]}, {"results": [{}]}, None, []):
            self.assertIsNone(roleplay_data.first_result(bad))


class BoardsTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.db = Database(":memory:")
        await self.db.init()
        g = 1
        for uid, xp in ((10, 500), (11, 900), (12, 50)):
            await self.db.execute("INSERT INTO xp (guild_id,user_id,xp,level,last_msg) VALUES (?,?,?,0,0)", (g, uid, xp))
        await self.db.execute("INSERT INTO xp (guild_id,user_id,xp,level,last_msg) VALUES (2,99,9999,0,0)")
        await self.db.execute("INSERT INTO msg_counts VALUES (1,10,7)")
        await self.db.execute("INSERT INTO voice_time VALUES (1,10,3700)")
        for i, inviter in enumerate((10, 10, 11, None)):
            await self.db.execute("INSERT INTO invite_joins VALUES (1,?,?,?,0)", (100 + i, inviter, "c"))

    async def asyncTearDown(self):
        await self.db.close()

    async def test_top_rows_per_kind_and_guild_isolation(self):
        self.assertEqual(await boards.top_rows(self.db, 1, "xp"), [(11, 900), (10, 500), (12, 50)])
        self.assertEqual(await boards.top_rows(self.db, 1, "messages"), [(10, 7)])
        self.assertEqual(await boards.top_rows(self.db, 1, "voice"), [(10, 3700)])
        self.assertEqual(await boards.top_rows(self.db, 1, "invites"), [(10, 2), (11, 1)])  # NULL inviter ignored
        self.assertEqual(await boards.top_rows(self.db, 1, "xp", limit=1), [(11, 900)])
        with self.assertRaises(ValueError):
            await boards.top_rows(self.db, 1, "bogus; DROP TABLE xp")

    async def test_render(self):
        text = boards.render("voice", await boards.top_rows(self.db, 1, "voice"))
        self.assertIn("<@10>", text)
        self.assertIn("1h 1m 40s", text)
        self.assertEqual(boards.render("xp", []), "Nothing recorded yet.")
        self.assertIn("level 4", boards.format_value("xp", 900))


if __name__ == "__main__":
    unittest.main()
