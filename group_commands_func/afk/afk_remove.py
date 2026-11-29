import discord
from discord.ext import commands

from utils.cache.cache_list import AFK_CACHE
from utils.db.afk_db import *
from utils.functions.pretty_defer import pretty_defer


# 🤍────────────────────────────────────────────
#   AFK Remove Function (Slash Command Helper)
# 🤍────────────────────────────────────────────
async def afk_remove_func(bot: commands.Bot, interaction: discord.Interaction):
    user = interaction.user

    handler = await pretty_defer(
        interaction=interaction,
        content="Removing your AFK Status...",
        ephemeral=False,
    )
    try:
        # 📌 Check if user already has AFK row

        afk_row = AFK_CACHE.get(user.id)
        if not afk_row:
            await handler.error(
                content="❌ You’re not marked as AFK yet. Use `/afk-set` first!"
            )
            return

        # 📌 Clear row in DB
        await clear_afk(bot=bot, user_id=user.id, user_name=user.name)

        # 📝 Remove [AFK] from nickname if present
        try:
            if isinstance(user, discord.Member):
                current_nick = user.nick or user.name
                if current_nick.startswith("[AFK] "):
                    new_nick = current_nick[len("[AFK] ") :]
                    await user.edit(nick=new_nick, reason="AFK status removed")
        except discord.Forbidden:
            pretty_log(
                tag="warn",
                message=f"[AFK] Could not remove nickname prefix for {user} (missing perms).",
            )
        except Exception as e:
            pretty_log(
                tag="error",
                message=f"[AFK] Failed to update nickname for {user}: {e}",
            )

        # ✨ Send Success message
        await handler.success(content="Successfully removed your AFK status")
        pretty_log(
            tag="afk",
            message=f"[💙 AFK] {user.display_name} removed their AFK Status",
        )

    except Exception as e:
        # ❌ On error, log + inform user
        pretty_log(
            tag="error",
            message=f"[💜 AFK] Failed to remove AFK for {user.display_name}: {e}",
        )
        await handler.error(
            content="Sorry, something went wrong while removing your AFK."
        )
