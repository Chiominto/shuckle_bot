from datetime import datetime

import discord
from discord.ext import commands

from constants.celestial_constants import CELESTIAL_ROLES, CELESTIAL_TEXT_CHANNELS
from utils.db.celestial_members_db import (
    fetch_celestial_member,
    remove_celestial_member,
)
from utils.db.temp_roles_db import delete_temp_role
from utils.db.prisoner_db_func import remove_prisoner
from utils.functions.server_booster_handler import handle_server_booster_role_remove
from utils.functions.webhook_func import send_server_log, send_webhook
from utils.logs.pretty_log import pretty_log
from utils.db.expiry_roles_db import remove_expiry_role

TEMP_ROLE_IDS = [
    CELESTIAL_ROLES.coin_saver,
    CELESTIAL_ROLES.tip_jar_titan,
    CELESTIAL_ROLES.top_catcher,
    CELESTIAL_ROLES.golden_fry_disciple,
    CELESTIAL_ROLES.supernova,
    CELESTIAL_ROLES.nebula,
    CELESTIAL_ROLES.comet,
]


# 🍭──────────────────────────────
#   🎀 Event: On Role Remove
# 🍭──────────────────────────────
async def handle_role_remove(
    bot: discord.Client,
    member: discord.Member,
    role: discord.Role,
):
    """Handle role removal events."""
    role_id = role.id

    # ————————————————————————————————
    # 🩵 Temp Role Removed
    # ————————————————————————————————
    if role_id in TEMP_ROLE_IDS:
        user_id = member.id
        user_name = member.name
        role_name = role.name
        await delete_temp_role(bot, user_id, role_id)
        pretty_log(
            "info", f"Deleted temp role {role_name} for user {user_name} ({user_id})"
        )
    # ————————————————————————————————
    # 🩵 Server Booster Role Remove
    # ————————————————————————————————
    if role_id == CELESTIAL_ROLES.server_booster:
        await handle_server_booster_role_remove(bot, member)

    # ————————————————————————————————
    # 🩵 Celestial Member Role Remove
    # ————————————————————————————————
    if role_id == CELESTIAL_ROLES.celestialnova_:
        # Check if the member is in the database
        celestial_member = await fetch_celestial_member(bot, member.id)
        if celestial_member:
            error = await remove_celestial_member(bot, member.id)
            if error:
                pretty_log(
                    "error",
                    f"Failed to remove celestial member {member.name} ({member.id}) from database: {error}",
                )
            else:
                pretty_log(
                    "info",
                    f"Removed Celestial nova role from {member.name} ({member.id}) and deleted from database.",
                )
    # ————————————————————————————————
    # 🩵 Prisoner Role Remove
    # ————————————————————————————————
    if role_id == CELESTIAL_ROLES.prisoner:
        await remove_expiry_role(
            bot=bot,
            user_id=member.id,
            role_id=role_id,
        )
        await remove_prisoner(bot, member.id)

    # ————————————————————————————————
    # 🩵 Role Removal Logging
    # ————————————————————————————————
    embed = discord.Embed(
        title="🗑️ Role Removed",
        description=f"**Member:** {member.mention}\n**Role:** {role.mention} ({role.name})",
        color=discord.Color.red(),
        timestamp=datetime.now(),
    )
    embed.set_thumbnail(url=role.icon.url if role.icon else member.display_avatar.url)
    embed.set_author(name=member.display_name, icon_url=member.display_avatar.url)
    embed.set_footer(
        text=f"User ID: {member.id} | Role ID: {role.id}",
        icon_url=member.guild.icon.url if member.guild.icon else None,
    )
    role_log_channel = member.guild.get_channel(CELESTIAL_TEXT_CHANNELS.role_logs)
    await send_webhook(
        bot=bot,
        channel=role_log_channel,
        embed=embed,
    )
