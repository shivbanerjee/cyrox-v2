from __future__ import annotations

import time

import discord
from discord.ext import commands

from .. import embeds
from ..emoji import e


class NoPrefix(commands.Cog):
    """No-prefix access: owners hand it out; those users can run any command without typing the prefix."""
    category = "utility"

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.group(name="noprefix", aliases=["nop"], hidden=True, invoke_without_command=True)
    @commands.is_owner()
    async def np(self, ctx: commands.Context) -> None:
        """Owner only: manage no-prefix access (give, remove, list)."""
        await ctx.send(embed=embeds.info(
            f"`{ctx.clean_prefix}noprefix give @user` • `{ctx.clean_prefix}noprefix remove @user` • `{ctx.clean_prefix}noprefix list`",
            title="No-prefix"))

    @np.command(name="give", aliases=["add"])
    @commands.is_owner()
    async def np_give(self, ctx: commands.Context, user: discord.User) -> None:
        """Owner only: let someone use every command without the prefix."""
        if user.bot:
            return await ctx.send(embed=embeds.error("Bots can't get no-prefix."))
        if user.id in self.bot.np_users:
            return await ctx.send(embed=embeds.warning(f"{user.mention} already has no-prefix."))
        await self.bot.db.execute(
            "INSERT OR REPLACE INTO np_users (user_id, added_by, added_at) VALUES (?, ?, ?)",
            (user.id, ctx.author.id, time.time()))
        self.bot.np_users.add(user.id)
        await ctx.send(embed=embeds.success(f"{user.mention} can now use commands without a prefix."))

    @np.command(name="remove", aliases=["take", "revoke"])
    @commands.is_owner()
    async def np_remove(self, ctx: commands.Context, user: discord.User) -> None:
        """Owner only: take no-prefix access away."""
        if user.id not in self.bot.np_users:
            return await ctx.send(embed=embeds.warning(f"{user.mention} doesn't have no-prefix."))
        await self.bot.db.execute("DELETE FROM np_users WHERE user_id = ?", (user.id,))
        self.bot.np_users.discard(user.id)
        await ctx.send(embed=embeds.success(f"Removed no-prefix from {user.mention}."))

    @np.command(name="list", aliases=["all"])
    @commands.is_owner()
    async def np_list(self, ctx: commands.Context) -> None:
        """Owner only: show everyone who has no-prefix."""
        if not self.bot.np_users:
            return await ctx.send(embed=embeds.info("Nobody has been given no-prefix yet.", title="No-prefix"))
        lines = [f"{e('user')} <@{uid}> (`{uid}`)" for uid in sorted(self.bot.np_users)]
        await ctx.send(embed=embeds.make("No-prefix users", "\n".join(lines)[:4000]))


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(NoPrefix(bot))
