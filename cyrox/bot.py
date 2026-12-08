from __future__ import annotations

import asyncio
import logging
from typing import Dict

import discord
from discord.ext import commands

from . import config
from .config import Settings
from . import embeds, emoji
from .db import Database

log = logging.getLogger("cyrox")

EXTENSIONS = (
    "cyrox.cogs.errors",
    "cyrox.cogs.help",
    "cyrox.cogs.utility",
    "cyrox.cogs.moderation",
    "cyrox.cogs.logs",
    "cyrox.cogs.security",
    "cyrox.cogs.automod",
    "cyrox.cogs.greet",
    "cyrox.cogs.leveling",
    "cyrox.cogs.giveaways",
    "cyrox.cogs.tickets",
    "cyrox.cogs.voicemaster",
    "cyrox.cogs.selfrole",
    "cyrox.cogs.community",
    "cyrox.cogs.automation",
    "cyrox.cogs.misc",
    "cyrox.cogs.staff",
    "cyrox.cogs.autopost",
    "cyrox.cogs.tracking",
    "cyrox.cogs.liveboard",
    "cyrox.cogs.roleplay",
    "cyrox.cogs.imagetools",
    "cyrox.cogs.lastfm",
    "cyrox.cogs.music",
    "cyrox.cogs.fun",
    "cyrox.cogs.games",
    "cyrox.cogs.economy",
    "cyrox.cogs.info",
    "cyrox.cogs.tools",
    "cyrox.cogs.productivity",
    "cyrox.cogs.moderation_plus",
    "cyrox.cogs.management",
    "cyrox.cogs.community_plus",
    "cyrox.cogs.emojis",
    "cyrox.cogs.noprefix",
)

INVITE_PERMISSIONS = discord.Permissions(
    view_channel=True, send_messages=True, embed_links=True, read_message_history=True,
    add_reactions=True, use_external_emojis=True, manage_messages=True, manage_channels=True,
    manage_roles=True, manage_nicknames=True, kick_members=True, ban_members=True,
    moderate_members=True, view_audit_log=True, connect=True, move_members=True,
)


def _btn_emoji(key: str):
    text = emoji.e(key)
    return discord.PartialEmoji.from_str(text) if text else None


class Cyrox(commands.Bot):
    def __init__(self, settings: Settings) -> None:
        intents = discord.Intents.default()
        intents.members = True          # privileged: enable in the Developer Portal
        intents.message_content = True  # privileged: enable in the Developer Portal
        kwargs = {}
        if settings.owner_ids:
            kwargs["owner_ids"] = set(settings.owner_ids)
        super().__init__(
            command_prefix=self._get_prefix,
            intents=intents,
            help_command=None,
            case_insensitive=True,
            strip_after_prefix=True,
            allowed_mentions=discord.AllowedMentions(everyone=False, roles=False, users=True, replied_user=False),
            **kwargs,
        )
        self.settings = settings
        self.db = Database(settings.db_path)
        self.prefix_cache: Dict[int, str] = {}
        self.start_time = discord.utils.utcnow()
        self._emoji_task = None
        self.np_users: set = set()  # users who may run commands without a prefix (owners always can)

    @property
    def invite_url(self) -> str:
        return discord.utils.oauth_url(
            self.user.id, permissions=INVITE_PERMISSIONS, scopes=("bot", "applications.commands")
        )

    async def _get_prefix(self, bot, message: discord.Message):
        prefix = self.settings.default_prefix
        if message.guild is not None:
            cached = self.prefix_cache.get(message.guild.id)
            if cached is None:
                cached = await self.db.get_json(message.guild.id, "prefix", prefix)
                self.prefix_cache[message.guild.id] = cached
            prefix = cached
        return commands.when_mentioned_or(prefix)(bot, message)

    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot:
            return
        if self.user is not None and message.content.strip() in (f"<@{self.user.id}>", f"<@!{self.user.id}>"):
            await self._send_mention_panel(message)
            return
        await self._apply_noprefix(message)
        await self.process_commands(message)

    async def has_noprefix(self, user: discord.abc.User) -> bool:
        return user.id in self.np_users or await self.is_owner(user)

    async def _apply_noprefix(self, message: discord.Message) -> None:
        """For no-prefix users: if the message starts with a command name, treat it as if the prefix was typed."""
        if not message.content or not await self.has_noprefix(message.author):
            return
        prefixes = await self.get_prefix(message)
        prefixes = [prefixes] if isinstance(prefixes, str) else list(prefixes)
        if any(message.content.startswith(p) for p in prefixes):
            return
        first = message.content.split(None, 1)[0]
        if self.get_command(first) is not None:
            message.content = prefixes[-1] + message.content

    async def _send_mention_panel(self, message: discord.Message) -> None:
        """Reply with the intro card when someone tags the bot on its own."""
        prefix = self.settings.default_prefix
        if message.guild is not None:
            prefix = self.prefix_cache.get(message.guild.id) or await self.db.get_json(message.guild.id, "prefix", prefix)
            self.prefix_cache[message.guild.id] = prefix
        ping = round(self.latency * 1000) if self.latency == self.latency else 0  # latency is NaN before connect
        description = (
            f"{emoji.e('star_bounce')} Hey {message.author.mention}! Fast Anti-Nuke & Server Security.\n"
            f"{emoji.e('online')} **Prefix:** `{prefix}` • **Ping:** `{ping}ms` • **Help:** `{prefix}help`"
        )
        embed = embeds.make(
            f"{emoji.e('security')} {config.BOT_NAME}", description,
            thumbnail=self.user.display_avatar.url, page=config.BOT_NAME,
        )
        view = discord.ui.View(timeout=None)
        view.add_item(discord.ui.Button(label="Invite Me", url=self.invite_url, emoji=_btn_emoji("link")))
        if self.settings.support_url:
            view.add_item(discord.ui.Button(label="Support", url=self.settings.support_url, emoji=_btn_emoji("community")))
        try:
            await message.reply(embed=embed, view=view, mention_author=False)
        except discord.HTTPException:
            log.warning("Could not send the mention panel in channel %s", message.channel.id, exc_info=True)

    async def setup_hook(self) -> None:
        emoji.install_ui_hooks()
        await self.db.init()
        self.np_users = {r["user_id"] for r in await self.db.fetchall("SELECT user_id FROM np_users")}
        for ext in EXTENSIONS:
            await self.load_extension(ext)
            log.info("Loaded %s", ext)

    async def on_ready(self) -> None:
        log.info("Logged in as %s (%s) in %d guilds", self.user, self.user.id, len(self.guilds))
        if self._emoji_task is None:  # upload / load the emoji pack in the background, once
            self._emoji_task = asyncio.create_task(emoji.sync(self))
        await self.change_presence(
            activity=discord.Activity(type=discord.ActivityType.listening, name=f"{self.settings.default_prefix}help")
        )

    async def close(self) -> None:
        if self._emoji_task is not None:
            self._emoji_task.cancel()
        await super().close()
        await self.db.close()
