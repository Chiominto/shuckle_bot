import discord


from utils.db.expiry_roles_db import fetch_due_expiry_roles
from utils.functions.expiry_roles import remove_expired_roles


async def check_and_remove_expired_roles(bot: discord.Client):
    due_roles = await fetch_due_expiry_roles(bot)
    if not due_roles:
        return

    for role_entry in due_roles:
        user_id = role_entry["user_id"]
        role_id = role_entry["role_id"]
        await remove_expired_roles(bot, user_id, role_id)
