import random
import unittest
from datetime import date

from cyrox import calcx, colorfx, datefx, birthdays, economy_db, economy_logic as el, fun_data, games_logic as gl, mathx, textfx, units
from cyrox.db import Database


class TextFxTests(unittest.TestCase):
    def test_every_transform_runs_and_returns_text(self):
        for name, (fn, desc) in textfx.TRANSFORMS.items():
            if name in ("unmorse", "unbinary", "unhex", "unbase64"):
                continue
            out = fn("Hello World 123")
            self.assertIsInstance(out, str, name)
            self.assertTrue(desc, name)
        self.assertGreaterEqual(len(textfx.TRANSFORMS), 50)

    def test_roundtrips(self):
        s = "Hello, World! 123"
        self.assertEqual(textfx.unmorse(textfx.morse("sos 2024")), "sos 2024")
        self.assertEqual(textfx.from_binary(textfx.to_binary(s)), s)
        self.assertEqual(textfx.from_hex(textfx.to_hex(s)), s)
        self.assertEqual(textfx.b64decode(textfx.b64encode(s)), s)
        self.assertEqual(textfx.rot13(textfx.rot13(s)), s)
        self.assertEqual(textfx.atbash(textfx.atbash(s)), s)
        self.assertEqual(textfx.caesar(textfx.caesar(s, 5), -5), s)
        self.assertEqual(textfx.from_binary(textfx.to_binary("héllo ✓")), "héllo ✓")

    def test_errors_are_value_errors(self):
        for fn in (textfx.from_binary, textfx.from_hex, textfx.b64decode):
            with self.assertRaises(ValueError):
                fn("zzzz!!!")

    def test_known_outputs(self):
        self.assertEqual(textfx.mock("hello world"), "hElLo WoRlD")
        self.assertEqual(textfx.reversewords("a b c"), "c b a")
        self.assertEqual(textfx.snake("Hello World-Foo"), "hello_world_foo")
        self.assertEqual(textfx.camel("hello big world"), "helloBigWorld")
        self.assertEqual(textfx.slugify("Hello,  World!"), "hello-world")
        self.assertEqual(textfx.piglatin if False else textfx.pig_latin("hello apple"), "ellohay appleway")
        self.assertEqual(textfx.vaporwave("a b"), "ａ\u3000ｂ")
        self.assertEqual(textfx.caesar("abc xyz", 3), "def abc")
        self.assertEqual(textfx.bold("A"), "\U0001D5D4")
        self.assertEqual(textfx.uniquewords("a b a c b"), "a b c")
        self.assertTrue(textfx.is_palindrome("A man, a plan, a canal: Panama"))
        self.assertFalse(textfx.is_palindrome("hello"))
        self.assertTrue(textfx.is_anagram("Listen", "Silent"))
        self.assertEqual(textfx.text_stats("ab cd\nef")["words"], 3)

    def test_unicode_maps_have_no_unassigned_code_points(self):
        import unicodedata
        for fn in (textfx.bold, textfx.italic, textfx.bolditalic, textfx.script, textfx.mono, textfx.bubble, textfx.smallcaps, textfx.flip):
            out = fn("Hello World 0123456789 abcdefghijklmnopqrstuvwxyz")
            for ch in out:
                self.assertNotEqual(unicodedata.category(ch), "Cn", f"{fn.__name__} produced unassigned {ord(ch):#x}")


class MathTests(unittest.TestCase):
    def test_calculator(self):
        self.assertEqual(mathx.calculate("2+3*4"), 14)
        self.assertEqual(mathx.calculate("(1+2)^3"), 27)
        self.assertAlmostEqual(mathx.calculate("sqrt(2)*sqrt(2)"), 2)
        self.assertEqual(mathx.calculate("factorial(5)"), 120)
        self.assertEqual(mathx.calculate("1,000 + 1"), 1001)
        self.assertEqual(mathx.format_result(mathx.calculate("10/4")), "2.5")

    def test_calculator_rejects_attacks(self):
        for bad in ("__import__('os').system('x')", "9**9**9", "().__class__", "open('f')", "1/0", "[1,2]", "'a'*5", "x+1",
                    "factorial(1000)", "2**100000", "lambda: 1", "a.b", "sqrt(-1)", "1e999*1e999"):
            with self.assertRaises(mathx.MathError, msg=bad):
                mathx.calculate(bad)

    def test_number_helpers(self):
        self.assertEqual(mathx.primes_up_to(30), [2, 3, 5, 7, 11, 13, 17, 19, 23, 29])
        self.assertTrue(mathx.is_prime(97) and not mathx.is_prime(91) and not mathx.is_prime(1))
        self.assertEqual(mathx.prime_factors(360), [2, 2, 2, 3, 3, 5])
        self.assertEqual(mathx.fibonacci(10), 55)
        self.assertEqual(mathx.to_roman(2024), "MMXXIV")
        self.assertEqual(mathx.from_roman("MMXXIV"), 2024)
        for bad in ("IIII", "VX", "", "ABC"):
            with self.assertRaises(mathx.MathError):
                mathx.from_roman(bad)
        self.assertEqual(mathx.number_to_words(0), "zero")
        self.assertEqual(mathx.number_to_words(21), "twenty-one")
        self.assertEqual(mathx.number_to_words(1001), "one thousand and one")
        self.assertEqual(mathx.number_to_words(-5), "minus five")
        self.assertEqual(mathx.convert_base("255", 10, 16), "ff")
        self.assertEqual(mathx.convert_base("-101", 2, 10), "-5")
        with self.assertRaises(mathx.MathError):
            mathx.convert_base("12", 2, 10)
        d = mathx.describe([1, 2, 2, 3, 10])
        self.assertEqual((d["median"], d["mean"], d["mode"]), (2, 3.6, 2))
        with self.assertRaises(mathx.MathError):
            mathx.parse_numbers("1 two")


class UnitsTests(unittest.TestCase):
    def test_conversions(self):
        self.assertAlmostEqual(units.convert("length", 1, "mile", "km"), 1.609344)
        self.assertAlmostEqual(units.convert("mass", 1, "kg", "lb"), 2.20462262, places=5)
        self.assertAlmostEqual(units.convert("data", 1, "gib", "mb"), 1073.741824)
        self.assertAlmostEqual(units.convert_temperature(0, "c", "f"), 32)
        self.assertAlmostEqual(units.convert_temperature(-40, "f", "c"), -40)
        self.assertAlmostEqual(units.convert_temperature(300, "k", "c"), 26.85)
        self.assertEqual(units.find_category("mph", "km/h"), "speed")
        self.assertEqual(units.find_category("celsius", "f"), "temperature")

    def test_errors(self):
        with self.assertRaises(units.UnitError):
            units.convert_temperature(-300, "c", "k")
        with self.assertRaises(units.UnitError):
            units.convert("length", 1, "kg", "m")
        with self.assertRaises(units.UnitError):
            units.find_category("kg", "m")
        self.assertEqual(units.fmt_number(1234.5), "1,234.5")


class EconomyLogicTests(unittest.TestCase):
    def test_parse_amount(self):
        self.assertEqual(el.parse_amount("all", 500), 500)
        self.assertEqual(el.parse_amount("half", 500), 250)
        self.assertEqual(el.parse_amount("25%", 400), 100)
        self.assertEqual(el.parse_amount("10k", 0), 10_000)
        self.assertEqual(el.parse_amount("1.5m", 0), 1_500_000)
        self.assertEqual(el.parse_amount("1,000", 0), 1000)
        for bad in ("0", "-5", "abc", "all", "0%", "150%", ""):
            with self.assertRaises(el.EconomyError, msg=bad):
                el.parse_amount(bad, 0)

    def test_slots_have_a_house_edge_and_known_payouts(self):
        rtp = el.slots_rtp()
        self.assertTrue(0.85 < rtp < 1.0, rtp)
        self.assertEqual(el.slots_multiplier(["💎", "💎", "💎"]), 100)
        self.assertEqual(el.slots_multiplier(["🍒", "🍒", "🍋"]), 1)
        self.assertEqual(el.slots_multiplier(["🍒", "🍋", "🍇"]), 0)
        rng = random.Random(1)
        for _ in range(200):
            reels, mult = el.slots_spin(rng)
            self.assertEqual(mult, el.slots_multiplier(reels))

    def test_roulette(self):
        total = sum(el.roulette_payout("red", n, c) for n, c in ((i, el.roulette_spin(random.Random(0))[1]) for i in range(0)))
        reds = sum(1 for n in range(37) if el.roulette_spin.__defaults__ is None and False)
        colors = {n: ("green" if n == 0 else "red" if n in {1,3,5,7,9,12,14,16,18,19,21,23,25,27,30,32,34,36} else "black") for n in range(37)}
        self.assertEqual(sum(c == "red" for c in colors.values()), 18)
        self.assertEqual(el.roulette_payout("red", 1, "red"), 2)
        self.assertEqual(el.roulette_payout("black", 1, "red"), 0)
        self.assertEqual(el.roulette_payout("17", 17, "black"), 36)
        self.assertEqual(el.roulette_payout("green", 0, "green"), 36)
        with self.assertRaises(el.EconomyError):
            el.roulette_payout("purple", 1, "red")
        for seed in range(50):
            n, color = el.roulette_spin(random.Random(seed))
            self.assertEqual(color, colors[n])

    def test_outcomes_are_bounded(self):
        rng = random.Random(5)
        for _ in range(300):
            pay, _ = el.work_payout(rng, True)
            self.assertTrue(150 <= pay <= 475)
            ok, amt, _ = el.crime_outcome(rng, False)
            self.assertTrue(100 < amt < 1000)
            res, amt = el.rob_outcome(rng, 1000, 1000, False)
            self.assertIn(res, ("success", "caught"))
            self.assertTrue(1 <= amt <= 300 if res == "success" else 0 < amt <= 150)
        self.assertEqual(el.rob_outcome(rng, 10, 10, True), ("blocked", 0))
        self.assertEqual(el.rob_outcome(random.Random(1), 0, 100, False)[1] >= 0, True)

    def test_items_and_loot(self):
        self.assertEqual(el.resolve_item("Fishing Rod").key, "fishing_rod")
        self.assertEqual(el.resolve_item("rod").key, "fishing_rod")
        self.assertEqual(el.resolve_item("golden-fish").key, "golden_fish")
        self.assertIsNone(el.resolve_item("nonsense"))
        for activity, (tool, table) in el.LOOT.items():
            self.assertIn(tool, el.ITEMS)
            self.assertTrue(all(k in el.ITEMS for k, _ in table))
            self.assertIn(el.loot_roll(random.Random(2), activity).key, [k for k, _ in table])
        for item in el.ITEMS.values():
            self.assertTrue(item.price is None or item.price > item.sell > 0, item.key)
        self.assertEqual(el.daily_amount(1), 500)
        self.assertEqual(el.daily_amount(100), 500 + 50 * 19)
        self.assertEqual(el.next_streak(0, 0, 1000), 1)
        self.assertEqual(el.next_streak(1000, 4, 1000 + 86400 + 5), 5)
        self.assertEqual(el.next_streak(1000, 4, 1000 + 3 * 86400), 1)


class EconomyDbTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.db = Database(":memory:")
        await self.db.init()
        self.G = 1

    async def asyncTearDown(self):
        await self.db.close()

    async def test_balances_and_floor(self):
        self.assertEqual(await self.db.transaction(lambda c: economy_db.balances(c, self.G, 5)), (el.START_WALLET, 0))
        self.assertEqual(await self.db.transaction(lambda c: economy_db.add_wallet(c, self.G, 5, 50)), el.START_WALLET + 50)
        with self.assertRaises(el.EconomyError):
            await self.db.transaction(lambda c: economy_db.add_wallet(c, self.G, 5, -10_000))
        self.assertEqual((await self.db.transaction(lambda c: economy_db.balances(c, self.G, 5)))[0], el.START_WALLET + 50)

    async def test_transfer_is_atomic(self):
        def run(c):
            economy_db.transfer(c, self.G, 1, 2, 60)
            return economy_db.balances(c, self.G, 1), economy_db.balances(c, self.G, 2)
        a, b = await self.db.transaction(run)
        self.assertEqual((a[0], b[0]), (el.START_WALLET - 60, el.START_WALLET + 60))
        with self.assertRaises(el.EconomyError):
            await self.db.transaction(lambda c: economy_db.transfer(c, self.G, 1, 2, 10_000))
        with self.assertRaises(el.EconomyError):
            await self.db.transaction(lambda c: economy_db.transfer(c, self.G, 1, 1, 1))
        a2 = await self.db.transaction(lambda c: economy_db.balances(c, self.G, 1))
        self.assertEqual(a2[0], el.START_WALLET - 60)

    async def test_rollback_when_second_step_fails(self):
        def run(c):
            economy_db.add_wallet(c, self.G, 7, 500)
            economy_db.add_wallet(c, self.G, 7, -99999)  # raises
        with self.assertRaises(el.EconomyError):
            await self.db.transaction(run)
        self.assertEqual((await self.db.transaction(lambda c: economy_db.balances(c, self.G, 7)))[0], el.START_WALLET)

    async def test_bank_inventory_cooldowns_daily(self):
        await self.db.transaction(lambda c: economy_db.deposit(c, self.G, 3, 40))
        self.assertEqual(await self.db.transaction(lambda c: economy_db.balances(c, self.G, 3)), (el.START_WALLET - 40, 40))
        with self.assertRaises(el.EconomyError):
            await self.db.transaction(lambda c: economy_db.withdraw(c, self.G, 3, 41))
        await self.db.transaction(lambda c: economy_db.withdraw(c, self.G, 3, 40))
        await self.db.transaction(lambda c: economy_db.buy(c, self.G, 3, "padlock", 30, 2))
        self.assertEqual(await self.db.transaction(lambda c: economy_db.inv_all(c, self.G, 3)), {"padlock": 2})
        with self.assertRaises(el.EconomyError):
            await self.db.transaction(lambda c: economy_db.buy(c, self.G, 3, "padlock", 10_000, 1))
        self.assertEqual(await self.db.transaction(lambda c: economy_db.sell(c, self.G, 3, "padlock", 10, 2)), 20)
        self.assertEqual(await self.db.transaction(lambda c: economy_db.inv_get(c, self.G, 3, "padlock")), 0)
        with self.assertRaises(el.EconomyError):
            await self.db.transaction(lambda c: economy_db.inv_remove(c, self.G, 3, "padlock", 1))
        self.assertEqual(await self.db.transaction(lambda c: economy_db.claim_cooldown(c, self.G, 3, "work", 3600, 1000.0)), 0)
        self.assertEqual(await self.db.transaction(lambda c: economy_db.claim_cooldown(c, self.G, 3, "work", 3600, 1100.0)), 3501)
        self.assertEqual(await self.db.transaction(lambda c: economy_db.claim_cooldown(c, self.G, 3, "work", 3600, 5000.0)), 0)
        rem, reward, streak = await self.db.transaction(lambda c: economy_db.claim_daily(c, self.G, 4, 100000.0))
        self.assertEqual((rem, reward, streak), (0, 500, 1))
        rem, _, _ = await self.db.transaction(lambda c: economy_db.claim_daily(c, self.G, 4, 100500.0))
        self.assertGreater(rem, 0)
        rem, reward, streak = await self.db.transaction(lambda c: economy_db.claim_daily(c, self.G, 4, 100000.0 + 86400 + 1))
        self.assertEqual((rem, reward, streak), (0, 550, 2))
        rem, reward, streak = await self.db.transaction(lambda c: economy_db.claim_daily(c, self.G, 4, 100000.0 + 86400 * 6))
        self.assertEqual((rem, reward, streak), (0, 500, 1))


class GamesTests(unittest.TestCase):
    def test_tictactoe(self):
        self.assertEqual(gl.ttt_winner(["X", "X", "X", "", "", "", "", "", ""]), "X")
        self.assertEqual(gl.ttt_winner(["O", "", "", "", "O", "", "", "", "O"]), "O")
        self.assertEqual(gl.ttt_winner(list("XOXXOOOXX")), "draw")
        self.assertIsNone(gl.ttt_winner([""] * 9))

    def test_connect4(self):
        b = gl.Connect4()
        for _ in range(3):
            b.drop(0, 1)
            b.drop(1, 2)
        self.assertEqual(b.winner(), 0)
        b.drop(0, 1)
        self.assertEqual(b.winner(), 1)  # vertical four
        d = gl.Connect4()
        for col, rows in enumerate([1, 2, 3, 4]):
            for _ in range(rows - 1):
                d.drop(col, 2 if col < 3 else 1)
            d.drop(col, 1)
        self.assertEqual(d.winner(), 1)  # diagonal
        full = gl.Connect4()
        for _ in range(6):
            self.assertIsNotNone(full.drop(3, 1))
        self.assertIsNone(full.drop(3, 1))
        self.assertIsNone(full.drop(9, 1))
        self.assertIn("1️⃣", gl.Connect4().render())

    def test_minesweeper(self):
        grid = gl.minesweeper(8, 8, 10, random.Random(4))
        self.assertEqual(sum(v == -1 for row in grid for v in row), 10)
        for y, row in enumerate(grid):
            for x, v in enumerate(row):
                if v != -1:
                    near = sum(grid[yy][xx] == -1 for yy in range(max(0, y - 1), min(8, y + 2)) for xx in range(max(0, x - 1), min(8, x + 2)))
                    self.assertEqual(v, near)
        self.assertLess(len(gl.render_minesweeper(grid)), 2000)
        self.assertLess(len(gl.render_minesweeper(gl.minesweeper(10, 10, 15, random.Random(1)))), 2000)
        for bad in ((1, 5, 1), (5, 5, 0), (5, 5, 25), (11, 5, 3)):
            with self.assertRaises(ValueError):
                gl.minesweeper(*bad, random.Random(1))

    def test_rps_blackjack(self):
        self.assertEqual(gl.rps_result("rock", "scissors"), 1)
        self.assertEqual(gl.rps_result("rock", "paper"), -1)
        self.assertEqual(gl.rps_result("paper", "paper"), 0)
        deck = gl.new_deck(random.Random(1))
        self.assertEqual(len(deck), 52)
        self.assertEqual(len(set(deck)), 52)
        self.assertEqual(gl.hand_value([("A", "♠️"), ("K", "♠️")]), 21)
        self.assertEqual(gl.hand_value([("A", "♠️"), ("A", "♥️"), ("9", "♠️")]), 21)
        self.assertEqual(gl.hand_value([("K", "♠️"), ("Q", "♠️"), ("5", "♠️")]), 25)
        bj = [("A", "♠️"), ("K", "♠️")]
        self.assertTrue(gl.is_blackjack(bj))
        self.assertEqual(gl.blackjack_outcome(bj, [("10", "♠️"), ("9", "♠️")]), "blackjack")
        self.assertEqual(gl.blackjack_outcome(bj, [("A", "♥️"), ("Q", "♥️")]), "push")
        self.assertEqual(gl.blackjack_outcome([("10", "♠️"), ("9", "♠️")], [("10", "♥️"), ("K", "♥️"), ("5", "♥️")]), "win")
        self.assertEqual(gl.blackjack_outcome([("K", "♠️"), ("Q", "♠️"), ("5", "♠️")], [("2", "♥️")]), "lose")
        hand = gl.dealer_play(deck, [("2", "♠️"), ("3", "♠️")])
        self.assertGreaterEqual(gl.hand_value(hand), 17)

    def test_word_games(self):
        self.assertEqual(gl.hangman_mask("cat", {"c", "t"}), "c _ t")
        self.assertEqual(len(gl.HANGMAN_STAGES), 7)
        rng = random.Random(3)
        for w in fun_data.WORDS:
            s = gl.scramble_word(w, rng)
            self.assertEqual(sorted(s), sorted(w))
            self.assertNotEqual(s, w)
        for _ in range(100):
            q, a = gl.math_question(rng)
            self.assertIsInstance(a, int)
            self.assertGreaterEqual(a, 0)
        self.assertEqual(gl.seeded_percent(1, 2), gl.seeded_percent(1, 2))
        self.assertTrue(all(0 <= gl.seeded_percent(i, 9) <= 100 for i in range(50)))
        self.assertEqual(gl.ship_name("Alexander", "Beatrice"), "Alexrice")


class BirthdayTests(unittest.TestCase):
    def test_parse(self):
        for text, expected in (("25/12", (25, 12)), ("5-3", (5, 3)), ("25 Dec", (25, 12)), ("december 25", (25, 12)), ("Mar 5th", (5, 3)),
                               ("29/2", (29, 2)), ("1st january", (1, 1))):
            self.assertEqual(birthdays.parse_birthday(text), expected, text)
        for bad in ("31/4", "0/1", "32/1", "13/13", "hello", "", "30 feb", "5"):
            with self.assertRaises(birthdays.BirthdayError, msg=bad):
                birthdays.parse_birthday(bad)

    def test_dates(self):
        today = date(2025, 6, 15)
        self.assertEqual(birthdays.days_until(15, 6, today), 0)
        self.assertEqual(birthdays.days_until(16, 6, today), 1)
        self.assertEqual(birthdays.days_until(14, 6, today), 364)
        self.assertEqual(birthdays.next_occurrence(29, 2, today), date(2028, 2, 29))
        self.assertTrue(birthdays.is_birthday_today(15, 6, today))
        self.assertTrue(birthdays.is_birthday_today(29, 2, date(2025, 2, 28)))
        self.assertFalse(birthdays.is_birthday_today(29, 2, date(2024, 2, 28)))
        self.assertEqual(birthdays.format_birthday(5, 3), "5 March")


class ExtraCalcTests(unittest.TestCase):
    def test_quadratic(self):
        kind, roots = calcx.quadratic(1, -3, 2)
        self.assertEqual((kind, sorted(r.real for r in roots)), ("two real roots", [1.0, 2.0]))
        self.assertEqual(calcx.quadratic(1, 2, 1)[0], "one repeated real root")
        kind, roots = calcx.quadratic(1, 0, 1)
        self.assertEqual(kind, "two complex roots")
        self.assertEqual(calcx.fmt_root(roots[0]), "0 + 1i")
        with self.assertRaises(calcx.CalcError):
            calcx.quadratic(0, 1, 1)

    def test_geometry_and_conversion(self):
        r = calcx.heron(3, 4, 5)
        self.assertEqual((r["area"], r["perimeter"], r["type"]), (6.0, 12, "scalene (right-angled)"))
        self.assertEqual(calcx.heron(2, 2, 2)["type"], "equilateral")
        self.assertEqual(calcx.heron(2, 2, 3)["type"], "isosceles")
        for bad in ((1, 2, 3), (0, 1, 1), (-1, 2, 2)):
            with self.assertRaises(calcx.CalcError):
                calcx.heron(*bad)
        self.assertAlmostEqual(calcx.circle(1)["area"], 3.14159265, places=6)
        with self.assertRaises(calcx.CalcError):
            calcx.circle(0)
        self.assertEqual(calcx.simplify_ratio(24, 36), (2, 3))
        self.assertEqual(str(calcx.to_fraction("0.375")), "3/8")
        self.assertEqual(str(calcx.to_fraction("0.333333333")), "1/3")
        with self.assertRaises(calcx.CalcError):
            calcx.to_fraction("abc")
        self.assertEqual(calcx.sci_notation(12345.678), "1.234568e+04")

    def test_text_helpers(self):
        self.assertIn('"a": 1', calcx.pretty_json('{"a":1}'))
        with self.assertRaises(calcx.CalcError):
            calcx.pretty_json("{nope")
        self.assertEqual(calcx.word_frequency("the cat and the hat and the bat", 2), [("the", 3), ("and", 2)])
        self.assertAlmostEqual(calcx.reading_minutes("word " * 400), 2.0)


class CalendarTests(unittest.TestCase):
    def test_zodiac_boundaries(self):
        cases = {(19, 1): "Capricorn", (20, 1): "Aquarius", (18, 2): "Aquarius", (19, 2): "Pisces", (20, 3): "Pisces", (21, 3): "Aries",
                 (19, 4): "Aries", (20, 4): "Taurus", (20, 5): "Taurus", (21, 5): "Gemini", (20, 6): "Gemini", (21, 6): "Cancer",
                 (22, 7): "Cancer", (23, 7): "Leo", (22, 8): "Leo", (23, 8): "Virgo", (22, 9): "Virgo", (23, 9): "Libra",
                 (22, 10): "Libra", (23, 10): "Scorpio", (21, 11): "Scorpio", (22, 11): "Sagittarius", (21, 12): "Sagittarius", (22, 12): "Capricorn"}
        for (day, month), name in cases.items():
            self.assertTrue(datefx.zodiac_sign(day, month).startswith(name), (day, month))
        with self.assertRaises(datefx.DateError):
            datefx.zodiac_sign(31, 4)

    def test_chinese_zodiac_and_leap(self):
        self.assertEqual(datefx.chinese_zodiac(2024), "Dragon")
        self.assertEqual(datefx.chinese_zodiac(2000), "Dragon")
        self.assertEqual(datefx.chinese_zodiac(1996), "Rat")
        self.assertEqual(datefx.chinese_zodiac(2025), "Snake")
        self.assertTrue(datefx.is_leap(2024) and datefx.is_leap(2000) and not datefx.is_leap(1900) and not datefx.is_leap(2023))

    def test_moon_phase_matches_known_events(self):
        # 21 Jan 2000 (full moon / total lunar eclipse), 8 Apr 2024 (new moon / total solar eclipse), 2 Mar 2018 (full moon)
        self.assertTrue(datefx.moon_phase(date(2000, 1, 21))[0].startswith("Full Moon"))
        self.assertTrue(datefx.moon_phase(date(2024, 4, 8))[0].startswith("New Moon"))
        self.assertTrue(datefx.moon_phase(date(2018, 3, 2))[0].startswith("Full Moon"))
        name, illum, age = datefx.moon_phase(date(2025, 6, 15))
        self.assertTrue(0 <= illum <= 1 and 0 <= age < datefx.SYNODIC_MONTH)


class ColorTests(unittest.TestCase):
    def test_parse_and_convert(self):
        self.assertEqual(colorfx.parse_color("#FF8800"), (255, 136, 0))
        self.assertEqual(colorfx.parse_color("f80"), (255, 136, 0))
        self.assertEqual(colorfx.parse_color("255, 136, 0"), (255, 136, 0))
        self.assertEqual(colorfx.parse_color("Teal"), (0, 128, 128))
        for bad in ("", "#12", "300 0 0", "notacolor", "#gggggg"):
            with self.assertRaises(colorfx.ColorError, msg=bad):
                colorfx.parse_color(bad)
        self.assertEqual(colorfx.to_hex((255, 136, 0)), "#ff8800")
        self.assertEqual(colorfx.to_hsl((255, 0, 0)), (0, 100, 50))
        self.assertAlmostEqual(colorfx.contrast_ratio((0, 0, 0), (255, 255, 255)), 21.0, places=1)
        self.assertAlmostEqual(colorfx.contrast_ratio((10, 10, 10), (10, 10, 10)), 1.0)


class DateTests(unittest.TestCase):
    def test_age_snowflake_parse(self):
        a = datefx.age_on(date(2000, 2, 29), date(2025, 3, 1))
        self.assertEqual((a.years, a.months, a.days), (25, 0, 0))
        a = datefx.age_on(date(2001, 4, 23), date(2025, 4, 22))
        self.assertEqual((a.years, a.months), (23, 11))
        with self.assertRaises(datefx.DateError):
            datefx.age_on(date(2030, 1, 1), date(2025, 1, 1))
        self.assertEqual(datefx.snowflake_time(175928847299117063).year, 2016)
        with self.assertRaises(datefx.DateError):
            datefx.snowflake_time(0)
        self.assertEqual(datefx.parse_date("23/04/2001"), date(2001, 4, 23))
        self.assertEqual(datefx.parse_datetime("1700000000").year, 2023)
        for bad in ("yesterday", "2001-13-01", "31/02/2001"):
            with self.assertRaises(datefx.DateError):
                datefx.parse_date(bad)
        stamps = datefx.discord_stamps(datefx.parse_datetime("2025-12-31 18:30"))
        self.assertEqual(set(stamps), set(datefx.DISCORD_STYLES))


class FunDataTests(unittest.TestCase):
    def test_banks(self):
        banks = [fun_data.JOKES, fun_data.DAD_JOKES, fun_data.PUNS, fun_data.FACTS, fun_data.QUOTES, fun_data.ADVICE, fun_data.COMPLIMENTS,
                 fun_data.ROASTS, fun_data.FORTUNES, fun_data.WOULD_YOU_RATHER, fun_data.TRUTHS, fun_data.DARES, fun_data.TOPICS,
                 fun_data.SHOWER_THOUGHTS, fun_data.PICKUP_LINES, fun_data.NEVER_HAVE_I_EVER, fun_data.EIGHT_BALL]
        for bank in banks:
            self.assertGreaterEqual(len(bank), 8)
            self.assertEqual(len(bank), len(set(bank)))
            self.assertTrue(all(isinstance(x, str) and 10 < len(x) < 300 for x in bank))
        self.assertTrue(all(len(q) == 2 for q in fun_data.RIDDLES))
        for question, options, answer in fun_data.TRIVIA:
            self.assertEqual(len(options), 4)
            self.assertTrue(0 <= answer < 4)
            self.assertEqual(len(set(options)), 4)
            self.assertLess(len(question), 200)
        self.assertEqual(len({q[0] for q in fun_data.TRIVIA}), len(fun_data.TRIVIA))


if __name__ == "__main__":
    unittest.main()
