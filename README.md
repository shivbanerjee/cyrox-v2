# Cyrox v2

Multipurpose Discord bot (discord.py 2.x). Credit on every embed: **Made By Shiv**.

## Run it

1. Python 3.11 or newer.
2. `pip install -r requirements.txt`
3. Discord Developer Portal → your application → **Bot**:
   - copy the token,
   - turn on **Server Members Intent** and **Message Content Intent** (both are required).
4. `cp .env.example .env` and put the token in `DISCORD_TOKEN`.
5. `python main.py`
6. Open the invite link printed by the `invite` command (or build one with the `bot` + `applications.commands` scopes).
7. Put Cyrox v2's role **above** the roles it must manage (anti-nuke strip, autorole, level rewards, selfroles).

Default prefix is `!` (change per server with `!prefix <new>`, or set `DEFAULT_PREFIX`). `!help` opens the help panel.

## What is built: 30 categories, 609 commands

`python -m unittest tests.test_commands` counts the commands straight from the source (aliases are not counted)
and fails if two commands share a name or alias, which discord.py would refuse to load.

| Area | Categories |
|---|---|
| Protection | Security (anti-nuke), Moderation (+cases, temp bans, voice moderation, purge variants, warn actions), Logging, Automod |
| Community | Greet & Farewell (+autorole), Leveling, Giveaways, Voicemaster, Suggestions, Feedback, Staff applications, Tickets, Selfrole, Tracking, LiveLeaderboard, Community (starboard, counting, birthdays, sticky messages, auto-reactions, reaction roles) |
| Fun | Fun (50 text effects, jokes, facts, meters), Games (tic-tac-toe, Connect Four, hangman, trivia, minesweeper...), Economy (jobs, shop, fishing, slots, blackjack, roulette), Roleplay (49 anime GIF actions), Music (queue, filters, playlists), LastFm |
| Utility | Utility, Tools (calculator, unit converters, dates, moon phase, colours, encoders, generators), Productivity (reminders, AFK, to-dos, private notes, tags), Info (server and member lists, snipe), Management (roles, channels, emoji, per-server command and module switches), Image & Meme Tools (33 effects, memes, palettes), Automation, Autopost, Misc |

`!help` opens the panel (a Components V2 panel: a main category dropdown plus an "Extra Categories" dropdown, since Discord allows 25 options per dropdown), `!help <command>` shows one
command, `!search <word>` finds commands by name or description. The panel is generated from the cogs that are
actually loaded, so it never lists a command that does not exist (LastFm only appears when `LASTFM_API_KEY` is set).

No-prefix: owners (`OWNER_IDS`) can already run every command without the prefix, and can grant the same to anyone with `noprefix give @user` (also `remove` and `list`). Stored in the database, so it survives restarts.

Setup commands to know: `logs setup`, `antinuke enable`, `automod enable antilink`, `welcome channel #c`,
`ticket setup #channel @support-role`, `vc setup`, `selfrole add @role` then `selfrole panel`,
`suggestions channel #c`, `feedbackchannel #c`, `levels enable`, `staff channel #review` then `staff panel`,
`autopost create #channel 1h` then `autopost add <id> <https image link>`, `liveboard create xp`,
`starboard channel #stars`, `counting channel #counting`, `birthday channel #birthdays`,
`warnaction set 3 timeout 1h`, `module disable economy`, `botchannel disable #general`.

Privacy notes: `snipe`/`editsnipe` need Manage Messages and keep messages in memory for 10 minutes only;
private notes and generated passwords are only ever sent by DM; the economy is separate per server.

### Extra requirements for some modules

- **Music**: `ffmpeg` must be installed on the host and on PATH. Voice needs `discord.py[voice]` 2.7.1 or newer
  (Discord has required its DAVE voice encryption since March 2026; discord.py raises an error when the `davey`
  package is missing, and the `[voice]` extra installs it). Track lookup uses `yt-dlp`, which breaks regularly when
  sites change: run `pip install -U yt-dlp` first when `play` stops finding songs. Check the terms of the sites you
  stream from before running a public music bot.
- **LastFm**: create an API key at last.fm/api/account/create and put it in `LASTFM_API_KEY`.
- **Roleplay**: GIFs come from the public nekos.best API (no key). If it is down the commands say so.
- **Tools**: time zone commands need the `tzdata` package on Windows (it is in `requirements.txt`).
- **Tracking**: invite tracking needs the Manage Server permission to read invites; it only knows joins that
  happened while Cyrox v2 was in the server. Voice time counts finished sessions.
- **Image & Meme Tools**: uses Pillow. For classic meme lettering install the Impact font on the host; otherwise
  it falls back to another bold font or Pillow's built-in one.

## Emoji pack

Cyrox v2 ships with your black & grey glossy emoji pack: **97 emojis** (71 from your pack plus 26 drawn in the same style
for the categories, music controls and tools your pack didn't cover; 25 of the 97 are animated). Files live in
`cyrox/assets/emojis/png` and `.../gif`; the file name is the emoji name.

- **Automatic:** on the first start the bot uploads the pack as its own *application emoji* (names `cx_<name>`).
  They work in every server and use no server emoji slots. It takes about a minute, in the background; until then, and if
  the upload is ever impossible, the bot uses standard emoji, so nothing breaks.
- **Where they appear:** category icons in the help dropdown (animated on the category page), success/error/warning
  replies, music, moderation and settings replies, buttons (Prev/Next, giveaway, tickets...), status dots and more.
  `!botemojis` shows all of them; the owner can run `!syncemojis` (or `!syncemojis true` to replace them all).
- **Change an icon:** edit the file, then `!syncemojis true`. To regenerate the 26 added icons: `python tools/make_emojis.py`.
- Emoji text in embeds is swapped automatically by `cyrox/emoji.py`; Connect Four pieces and other game symbols are never touched.

## The credit rule

`cyrox/embeds.py` is the only file allowed to create `discord.Embed`. Every helper there sets the footer
from `config.BRAND`. `tests/test_static.py` fails if any other file builds an embed or sets a footer.
Plain-text bot messages (giveaway winner announcements, autoresponder replies) are not embeds and carry no footer.

## Add a module

1. Create `cyrox/cogs/yourmodule.py` with a `Cog` that has `category = "<key from catalog.py>"` and an `async def setup(bot)`.
2. Add `"cyrox.cogs.yourmodule"` to `EXTENSIONS` in `cyrox/bot.py`.
3. Use `embeds.make/success/error/warning` for every message. Give every command a docstring (help shows its first line).
4. Run the tests.

## Tests

`python -m unittest discover -s tests -v` (no Discord connection or discord.py needed): duration/template/XP math,
SQLite layer, music queue, image effects, Last.fm parsing, leaderboards, branding rule, catalog and extension consistency, undefined-name check.

## Layout

```
main.py                 entry point
cyrox/config.py         env settings, BOT_NAME, BRAND, colors
cyrox/embeds.py         branded embed helpers
cyrox/db.py             sqlite schema + async wrapper + JSON settings
cyrox/catalog.py        help categories
cyrox/checks.py         hierarchy / role safety checks
cyrox/bot.py            bot class, extension list, invite permissions
cyrox/cogs/*.py         one file per module
```

Data lives in `data/cyrox.db` (SQLite). Back it up before upgrading.

## Known limits

- Ticket close deletes the channel; there is no transcript yet.
- Autoresponders match the whole message exactly (case-insensitive).
- Leveling gives XP for every message after a 60 s per-user cooldown, including commands.
- Staff applications hold at most 5 questions (Discord modal limit).
- Music: anyone in the voice channel can control playback; live streams and tracks over 3 hours are refused.
- Autopost only posts links you add yourself (https only), in order, at least 5 minutes apart.
- Anti-nuke needs the audit log intent/permission and a role high enough to punish; it cannot act on the server owner.
