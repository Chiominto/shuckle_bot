from datetime import datetime, timedelta

from constants.celestial_constants import CELESTIAL_ROLES, CELESTIAL_SERVER_ID

import discord

from utils.db.prisoner_db_func import remove_prisoner
from utils.logs.pretty_log import pretty_log
from utils.db.expiry_roles_db import upsert_expiry_role, remove_expiry_role

#
async def add_expiry_role(
    bot: discord.Client,
    member: discord.Member,
    role: discord.Role,
    expires_in: int,
    unit: str = "days",
):
    # 🟦────────────────────────────────────────────
    #       Preprocessing & Validation
    # 🟦────────────────────────────────────────────
    user_id = member.id
    role_id = role.id

    unit = unit.lower().strip()
    valid_units = {
        "s": "seconds",
        "sec": "seconds",
        "seconds": "seconds",
        "m": "minutes",
        "min": "minutes",
        "minutes": "minutes",
        "h": "hours",
        "hr": "hours",
        "hours": "hours",
        "d": "days",
        "day": "days",
        "days": "days",
    }

    if unit not in valid_units:
        raise ValueError(f"Invalid expiry role unit: {unit}")

    if expires_in <= 0:
        return

    now = datetime.now()
    delta_unit = valid_units[unit]  # ✅ normalize shorthand

    delta_kwargs = {delta_unit: expires_in}  # use normalized unit here
    expires_on_dt = now + timedelta(**delta_kwargs)
    assigned_at_unix = int(now.timestamp())
    expires_on_unix = int(expires_on_dt.timestamp())

    # 🟦────────────────────────────────────────────
    #       Add Expiry Role to DB & Member
    # 🟦────────────────────────────────────────────
    try:

        await upsert_expiry_role(
            bot=bot,
            user_id=user_id,
            user_name=member.name,
            role_id=role_id,
            role_name=role.name,
            assigned_at=assigned_at_unix,
            expires_on=expires_on_unix,
        )

        # 💖 Successfully assigned expiry role
        if role not in member.roles:
            await member.add_roles(role, reason="⏳ Assigned expiry role")
            message = (
                f"Assigned expiry {role.name} role to {member.display_name} "
                f"| Expires on {expires_on_dt.isoformat()}"
            )
            pretty_log(
                tag="expiry_role",
                message=message,
            )

    # 💥 Critical DB / role assignment errors
    except Exception as e:
        message = f"💥 Failed to add expiry role **{role.name}** to {member.display_name}: {e}"
        pretty_log(
            tag="error",
            message=message,
            label="⚠️ Expiry Role ERROR",
        )
        raise


async def remove_expired_roles(
    bot: discord.Client, user_id: int, role_id: int
):
    try:
        CELESTIAL_GUILD = bot.get_guild(CELESTIAL_SERVER_ID)
        if CELESTIAL_GUILD is None:
            pretty_log(
                tag="error",
                message=f"Failed to get guild with ID {CELESTIAL_SERVER_ID}",
                label="⚠️ Expiry Role ERROR",
            )
            return

        # Get role object
        role = CELESTIAL_GUILD.get_role(role_id)
        if role is None:
            pretty_log(
                tag="error",
                message=f"Failed to get role with ID {role_id}",
                label="⚠️ Expiry Role ERROR",
            )
            return
        # Get member object
        member = CELESTIAL_GUILD.get_member(user_id)
        if member is None:
            if role_id == CELESTIAL_ROLES.prisoner:
                await remove_prisoner(bot, user_id)
            await remove_expiry_role(
                bot=bot,
                user_id=user_id,
                role_id=role_id,
            )
            return

        # Remove role from member if they have it
        if role in member.roles:
            await member.remove_roles(role, reason="⏳ Expired role removed")
        if role_id == CELESTIAL_ROLES.prisoner:
            await remove_prisoner(bot, user_id)
        await remove_expiry_role(
            bot=bot,
            user_id=user_id,
            role_id=role_id,
        )

    except Exception as e:
        pretty_log(
            tag="error",
            message=f"Failed to remove expired role with ID {role_id} for user {user_id}: {e}",
            label="⚠️ Expiry Role ERROR",
        )