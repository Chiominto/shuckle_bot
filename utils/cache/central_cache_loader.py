import discord

from utils.logs.pretty_log import pretty_log

from .pokemon_cache import load_pokemon_cache
from .celestial_members_cache import load_celestial_members_cache

from .ping_message_id_cache import load_ping_message_id_cache
from .webhook_url_cache import load_webhook_url_cache
from .active_wb_cache import load_active_wb_cache
from .afk_user_cache import load_afk_cache

async def load_all_cache(bot: discord.Client):
    """
    Loads all caches used by the bot.
    """
    try:

        # Load Celestial Members Cache
        await load_celestial_members_cache(bot)

        # Load Ping Message ID Cache
        await load_ping_message_id_cache(bot)

        # Load Pokemon Cache
        await load_pokemon_cache(bot)

        # Load Webhook URL Cache
        await load_webhook_url_cache(bot)

        # Load Active WB Cache
        await load_active_wb_cache(bot)

        # Load AFK User Cache
        await load_afk_cache(bot)

    except Exception as e:
        pretty_log(
            message=f"❌ Error loading caches: {e}",
            tag="cache",
        )
        return
    pretty_log(
        message="✅ All caches loaded successfully.",
        tag="cache",
    )
