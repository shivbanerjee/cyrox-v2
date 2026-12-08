from __future__ import annotations

from typing import Dict, List, Optional

import discord
from discord.ext import commands

from .. import config, embeds
from ..catalog import CATEGORIES, CATEGORY_BY_KEY
from ..emoji import category_icon, e, partial, sub
from ..utils import truncate


def _leaf_commands(cmds) -> List[commands.Command]:
    out: List[commands.Command] = []
    for cmd in cmds:
        if cmd.hidden or not cmd.enabled:
            continue
        if isinstance(cmd, commands.Group) and cmd.commands:
            out.extend(_leaf_commands(cmd.commands))
        else:
            out.append(cmd)
    return out


def category_commands(bot: commands.Bot) -> Dict[str, List[commands.Command]]:
    """Commands per category, built from the cogs that are actually loaded."""
    found: Dict[str, List[commands.Command]] = {}
    for cog in bot.cogs.values():
        key = getattr(cog, "category", None)
        if not key:
            continue
        cmds = _leaf_commands(cog.get_commands())
        if cmds:
            found.setdefault(key, []).extend(cmds)
    for lst in found.values():
        lst.sort(key=lambda c: c.qualified_name)
    return found


def _category_partial(key: str) -> discord.PartialEmoji:
    return discord.PartialEmoji.from_str(category_icon(key))


# Discord allows at most 25 options per dropdown. Up to MAIN_SIZE categories go in the first dropdown; when there are
# more, the rest get their own "Extra categories" dropdown right below it (both are always visible, no paging).
SELECT_MAX = 25
MAIN_SIZE = 15

HELP_HINT = 'Use "help (command)" for details about a specific command.'
TEXT_BUDGET = 3000  # Components V2 allows 4000 characters of text per message; the rest is header, hint and credit


def _split_keys(keys: List[str]) -> List[List[str]]:
    """Split category keys into the main dropdown and (when it would look long) one extra dropdown."""
    if len(keys) <= MAIN_SIZE + 2:
        return [keys[:SELECT_MAX]]
    return [keys[:MAIN_SIZE], keys[MAIN_SIZE:MAIN_SIZE + SELECT_MAX]]


def _btn_emoji(key: str) -> discord.PartialEmoji:
    return discord.PartialEmoji.from_str(e(key))


class CategorySelect(discord.ui.Select):
    def __init__(self, help_view: "HelpView", keys: List[str], placeholder: str) -> None:
        options = [
            discord.SelectOption(
                label=CATEGORY_BY_KEY[k].label, value=k,
                description=truncate(CATEGORY_BY_KEY[k].description, 100), emoji=_category_partial(k),
                default=(k == help_view.current),
            )
            for k in keys
        ]
        super().__init__(placeholder=placeholder, options=options, min_values=1, max_values=1)
        self.help_view = help_view

    async def callback(self, interaction: discord.Interaction) -> None:
        await self.help_view.open_category(interaction, self.values[0])


class HomeButton(discord.ui.Button):
    def __init__(self, help_view: "HelpView") -> None:
        super().__init__(label="Home", style=discord.ButtonStyle.secondary, emoji=_btn_emoji("arrow_left"))
        self.help_view = help_view

    async def callback(self, interaction: discord.Interaction) -> None:
        await self.help_view.open_category(interaction, None)


class HelpView(discord.ui.LayoutView):
    def __init__(self, bot: commands.Bot, author_id: int, prefix: str, *,
                 current: Optional[str] = None, public: bool = True) -> None:
        super().__init__(timeout=900 if public else 180)
        self.public = public
        self.interaction: Optional[discord.Interaction] = None  # set on private views, used to disable them on timeout
        self.bot = bot
        self.author_id = author_id
        self.prefix = prefix
        self.data = category_commands(bot)
        self.keys = [c.key for c in CATEGORIES if c.key in self.data]
        self.groups = _split_keys(self.keys)
        self.current: Optional[str] = current if current in self.data else None
        self.message: Optional[discord.Message] = None
        self.build()

    async def open_category(self, interaction: discord.Interaction, key: Optional[str]) -> None:
        if self.public:
            # The public panel is shared, so it is never edited: each pick opens a private, independent copy that only
            # this member can see (interaction.response must be answered once, within 3 seconds).
            private = HelpView(self.bot, interaction.user.id, self.prefix, current=key, public=False)
            private.interaction = interaction
            await interaction.response.send_message(view=private, ephemeral=True)
        else:
            # Already inside this member's own ephemeral message, so editing it in place stays private.
            self.current = key
            self.build()
            await interaction.response.edit_message(view=self)

    # ---- text
    def _command_text(self, key: str, budget: int) -> str:
        """Every command of a category, in the richest format that still fits the message's text limit."""
        cmds = self.data[key]
        dot = e("arrow_right")
        formats = (
            lambda c: f"{dot} `{(self.prefix + c.qualified_name + ' ' + c.signature).strip()}`\n-# {c.short_doc or 'No description.'}",
            lambda c: f"{dot} `{self.prefix}{c.qualified_name}` {c.short_doc or ''}".strip(),
            lambda c: f"`{c.qualified_name}`",
        )
        joiners = ("\n", "\n", " ")
        for fmt, joiner in zip(formats, joiners):
            text = joiner.join(fmt(c) for c in cmds)
            if len(sub(text) or text) <= budget:
                return text
        names = [f"`{c.qualified_name}`" for c in cmds]
        shown: List[str] = []
        used = 0
        for n in names:
            if used + len(n) + 1 > budget - 80:
                break
            shown.append(n)
            used += len(n) + 1
        return " ".join(shown) + f"\n…and {len(names) - len(shown)} more. Use `{self.prefix}search (word)` to find them."

    def _overview(self) -> str:
        """Home page: every category with its icon and command count, split into main and extra like the dropdowns."""
        def line(k: str) -> str:
            return f"{category_icon(k)} **{CATEGORY_BY_KEY[k].label}** `{len(self.data[k])}`"
        text = f"### {e('star_bounce')} Main categories\n" + "\n".join(line(k) for k in self.groups[0])
        if len(self.groups) > 1:
            text += f"\n\n### {e('community_bounce')} Extra categories\n" + "\n".join(line(k) for k in self.groups[1])
        return text

    def build(self) -> None:
        """(Re)build the panel: header with avatar, text, category dropdown(s), buttons, then the credit."""
        self.clear_items()
        items: List[discord.ui.Item] = []
        sep = lambda: discord.ui.Separator(spacing=discord.SeparatorSpacing.small)  # noqa: E731
        total = sum(len(v) for v in self.data.values())
        avatar = self.bot.user.display_avatar.url if self.bot.user else None
        if self.current is None:
            head = (
                f"## {e('security')} {config.BOT_NAME} Help Panel\n"
                f"{e('star_bounce')} Fast, powerful and easy to use.\n"
                f"-# {e('gear')} **{total}** commands • {e('community')} **{len(self.keys)}** categories • {e('arrow_right')} Prefix `{self.prefix}`"
            )
            if avatar:
                items.append(discord.ui.Section(sub(head), accessory=discord.ui.Thumbnail(avatar)))
            else:
                items.append(discord.ui.TextDisplay(sub(head)))
            items.append(sep())
            items.append(discord.ui.TextDisplay(sub(self._overview())))
            items.append(discord.ui.TextDisplay(f"-# {e('arrow_right')} Select a category from the dropdown below to explore my commands."))
        else:
            cat = CATEGORY_BY_KEY[self.current]
            head = f"## {category_icon(self.current, animated=True)} {cat.label}\n-# {cat.description} • {e('gear')} {len(self.data[self.current])} commands"
            if avatar:
                items.append(discord.ui.Section(sub(head), accessory=discord.ui.Thumbnail(avatar)))
            else:
                items.append(discord.ui.TextDisplay(sub(head)))
            items.append(sep())
            items.append(discord.ui.TextDisplay(sub(self._command_text(self.current, TEXT_BUDGET))))
        items.append(sep())
        items.append(discord.ui.ActionRow(CategorySelect(self, self.groups[0], "Select a Category")))
        if len(self.groups) > 1:
            items.append(discord.ui.ActionRow(CategorySelect(self, self.groups[1], "Extra Categories")))
        buttons = []
        if self.current is not None:
            buttons.append(HomeButton(self))
        buttons.append(discord.ui.Button(label="Invite", style=discord.ButtonStyle.link, url=self.bot.invite_url, emoji=_btn_emoji("link")))
        support = self.bot.settings.support_url
        if support:
            buttons.append(discord.ui.Button(label="Support", style=discord.ButtonStyle.link, url=support, emoji=_btn_emoji("community")))
        items.append(discord.ui.ActionRow(*buttons))
        items.append(discord.ui.TextDisplay(sub(f"-# {e('heart')} {HELP_HINT}\n-# {config.BRAND}")))
        self.add_item(discord.ui.Container(*items, accent_colour=config.COLOR_MAIN))

    async def on_timeout(self) -> None:
        for item in self.walk_children():
            if hasattr(item, "disabled") and not (isinstance(item, discord.ui.Button) and item.url):
                item.disabled = True  # type: ignore[attr-defined]
        try:
            if self.message is not None:
                await self.message.edit(view=self)
            elif self.interaction is not None:
                await self.interaction.edit_original_response(view=self)  # ephemeral messages are edited via their interaction
        except discord.HTTPException:
            pass


class HelpCog(commands.Cog):
    category = "utility"

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.command(name="help", aliases=["h", "commands"])
    async def help_cmd(self, ctx: commands.Context, *, command: Optional[str] = None) -> None:
        """Open the help panel, or show details for one command."""
        if command:
            cmd = self.bot.get_command(command.strip().lower())
            if cmd is None or cmd.hidden:
                await ctx.send(embed=embeds.error(f"No command named `{command[:50]}`."))
                return
            usage = f"{ctx.clean_prefix}{cmd.qualified_name} {cmd.signature}".strip()
            fields = [("Usage", f"`{usage}`", False)]
            if cmd.aliases:
                fields.append(("Aliases", ", ".join(f"`{a}`" for a in cmd.aliases), False))
            if isinstance(cmd, commands.Group) and cmd.commands:
                subs = ", ".join(f"`{c.name}`" for c in sorted(cmd.commands, key=lambda c: c.name) if not c.hidden)
                fields.append(("Subcommands", subs or "None", False))
            await ctx.send(embed=embeds.make(cmd.qualified_name, cmd.help or "No description.", fields=fields))
            return
        view = HelpView(self.bot, ctx.author.id, ctx.clean_prefix)
        view.message = await ctx.send(view=view)


    @commands.command(name="search", aliases=["findcommand"])
    async def search_cmd(self, ctx: commands.Context, *, word: str) -> None:
        """Search every command by name or description."""
        word = word.strip().lower()
        if len(word) < 2:
            await ctx.send(embed=embeds.error("Type at least two characters to search for."))
            return
        found = []
        for key, cmds in category_commands(self.bot).items():
            for cmd in cmds:
                if word in cmd.qualified_name.lower() or word in (cmd.short_doc or "").lower() or any(word in a for a in cmd.aliases):
                    found.append(f"{category_icon(key)} `{ctx.clean_prefix}{cmd.qualified_name}` ({CATEGORY_BY_KEY[key].label}): {cmd.short_doc or ''}")
        if not found:
            await ctx.send(embed=embeds.make("No matches", f"Nothing matched `{word[:40]}`. Try a shorter word."))
            return
        shown = found[:15]
        more = f"\n…and {len(found) - 15} more. Be more specific to narrow it down." if len(found) > 15 else ""
        await ctx.send(embed=embeds.make(f"{e('search')} Search: {word[:40]}", "\n".join(shown) + more))


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(HelpCog(bot))
