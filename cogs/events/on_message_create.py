import re

import asyncpg
import discord
from discord.ext import commands

from constants.celestial_constants import (
    CC_BUMP_CHANNEL_ID,
    CC_SERVER_ID,
    CC_SPOOKY_HOUR_CHANNEL_ID,
    CC_WB_SPAWN_CHANNEL_ID,
    CELESTIAL_SERVER_ID,
    CELESTIAL_TEXT_CHANNELS,
    HANA_USER_ID,
    KHY_USER_ID,
    POKEMEOW_APPLICATION_ID,
)
from utils.listener_func.afk import afk_reply_on_mention
from utils.listener_func.auto_wb_spawn import (
    check_cc_bump_reminder,
    check_cc_other_wb_reminder,
    check_ee_near_spawn_alert,
    extract_boss_from_wb_command_embed,
    extract_boss_from_wb_spawn_command,
)
from utils.listener_func.battle_frontier_ach import handle_battle_frontier_achievement
from utils.listener_func.calculations import computation_listener
from utils.listener_func.cc_spooky_hour_listener import handle_cc_spooky_hour_message
from utils.listener_func.channel_boost import (
    boost_channel_listener,
    remove_boosted_channel_listener,
)
from utils.listener_func.channel_myboost_listener import my_boosted_channel_listener
from utils.listener_func.clan_invite_listener import clan_invite_listener
from utils.listener_func.code_use_listener import send_code_claim_to_rs
from utils.listener_func.donation_listener import (
    clan_donate_listener,
    give_command_listener,
)
from utils.listener_func.golden_stone_listener import golden_stone_listener
from utils.listener_func.icon_unlock_listener import icon_unlock_listener
from utils.listener_func.incense_listener import (
    incense_command_handler,
    incense_depleted_handler,
    incense_use_handler,
    server_has_incense_handler,
)
from utils.listener_func.market_snipe_filter import should_delete_market_message
from utils.listener_func.message_listener_debug import handle_test_message
from utils.listener_func.missing_numbers_rs import send_missing_number_claim_to_rs
from utils.listener_func.ms_reports import relay_meowsummit_reports
from utils.listener_func.promo_claim_listener import promo_claim_listener
from utils.listener_func.res_egg_listener import handle_res_egg_hatch
from utils.listener_func.shiny_bonus_listener import (
    handle_pokemeow_global_bonus,
    read_shiny_bonus_timestamp_from_cc_channel,
)
from utils.listener_func.spooky_hour_listener import handle_spooky_hour_hw_embed
from utils.listener_func.unown_unlocks import process_unown_unlock
from utils.listener_func.username_change import handle_username_change
from utils.listener_func.wb_rs import handle_wb_rewards
from utils.logs.pretty_log import pretty_log
from utils.functions.member_leave_cleanup import (
    MANUAL_CLEANUP_USER_IDS,
    create_member_cleanup_preview,
)
from utils.quick_codes.sync_donation_roles import sync_donation_roles
from utils.quick_codes.sync_play_category_perms import sync_play_category_perms

CC_MH_REPORT_CHANNEL_ID = 1502156762466357338
DEBUG_CHANNEL_ID = 1528225942604878125
triggers = {
    "res_egg": "Research Lab Hatch",
    "channel_boost": "<:checkedbox:752302633141665812> successfully applied a +5% channel boost to",
    "remove_channel_boost": "<:checkedbox:752302633141665812> successfully removed the channel boost from channel",
    "channel_my_boost": "<:channel_boost:1334580555374919680> your channel boosts (across all servers)",
    "icon_unlock": "as your icon with `/battle set-icon",
    "global_bonus": "Global bonuses",
    "wb_spawn": "spawned a world boss using 1x <:boss_coin:1249165805095092356>",
    "wb_command": "a world boss has spawned! register now!",
    "ee_vote_checker": "there is no active world boss",
    "code_use": "<:checkedbox:752302633141665812> you used a code to claim a 🎁",
    "golden_stone": "to claim your <:golden_",
    "battle_frontier_ach": "🎖️ you may continue your",
    "incense_command": "Incense charges are shared & used by every player in this server",
    "has_incense": "<:incense:1202436296874922065> An `;incense` is currently active in this server!",
    "incense_depleted": "your server's incense has run out!",
    "incense_use": "Incense. Your server has received the following benefits",
    "hw_embed": "happy halloween pokemeow! participate in activities for rewards!",
}
CC_SHINY_BONUS_CHANNEL_ID = 1457171231445876746
CODE_USE_PATTERN = re.compile(r"\byou used a code to claim\b", re.IGNORECASE)
VALID_MATH_OPERANDS = ["+", "-", "*", "/", "(", ")", " ", "**", "%"]


# 🟣────────────────────────────────────────────
#         🐢 Message Create Listener Cog
# 🟣────────────────────────────────────────────
class MessageCreateListener(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.command(name="db_cleanup")
    async def db_cleanup(self, ctx: commands.Context):
        if (
            ctx.guild is None
            or ctx.guild.id != CELESTIAL_SERVER_ID
            or ctx.author.bot
            or ctx.message.webhook_id
            or ctx.author.id not in MANUAL_CLEANUP_USER_IDS
        ):
            await ctx.reply("You are not authorized to start a cleanup preview.")
            return
        try:
            await create_member_cleanup_preview(self.bot)
            await ctx.reply("Cleanup preview sent to the commands channel.")
        except (asyncpg.PostgresError, discord.HTTPException, RuntimeError, ValueError) as e:
            pretty_log("error", f"Failed to create cleanup preview: {e}", include_trace=True)
            await ctx.reply("Cleanup preview failed; check the bot logs.")

    def debug_log_channel_message(self, message: discord.Message):
        """Temporary: log what the bot receives in DEBUG_CHANNEL_ID."""
        embed = message.embeds[0] if message.embeds else None
        author = embed.author.name if embed and embed.author else None
        pretty_log(
            "debug",
            f"[DEBUG CHANNEL] id={message.id} author={message.author} "
            f"(id={message.author.id}, bot={message.author.bot}, webhook={message.webhook_id}) "
            f"content={message.content!r} embeds={len(message.embeds)} "
            f"embed_author={author!r} "
            f"embed_desc={(embed.description[:200] if embed and embed.description else None)!r}",
        )

    # 🟣────────────────────────────────────────────
    #         🐢 Message Listener Event
    # 🟣────────────────────────────────────────────
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.channel.id == DEBUG_CHANNEL_ID:
            self.debug_log_channel_message(message)

        # ————————————————————————————————
        # 🏰 Guild Check — Route by server
        # ————————————————————————————————
        guild = message.guild
        if not guild:
            return  # Skip

        # ————————————————————————————————
        # 🐢 AFK Reply on Mention
        # ————————————————————————————————
        try:
            await afk_reply_on_mention(message)
        except Exception as afk_e:
            pretty_log(
                "error",
                f"AFK reply failed for message {message.id}: {afk_e}",
                label="⚠️ AFK ERROR",
            )
        # ————————————————————————————————
        # 🐢 Market Snipe Filter
        # ————————————————————————————————
        if (
            message.channel.id == CELESTIAL_TEXT_CHANNELS.market_snipe
            and not message.author.bot
            and not message.webhook_id
        ):
            await should_delete_market_message(message)

        # ————————————————————————————————
        # 🐢 Computations
        # ————————————————————————————————
        if (
            message.content
            and not message.author.bot
            and message.content.lower().startswith("cal ")
        ):
            await computation_listener(message)

        # ————————————————————————————————
        # 🐢 Khy Quick Codes
        # ————————————————————————————————
        if message.author.id == KHY_USER_ID and message.content.startswith(
            "!sync_donation_roles"
        ):
            pretty_log(
                "info",
                f"Detected sync donation roles command from {message.author.display_name}.",
                label="Sync Donation Roles Command",
            )
            await sync_donation_roles(bot=self.bot, message=message)
        if (
            message.content
            and message.content.lower().startswith("stest")
            and message.author.id == HANA_USER_ID
        ):
            pretty_log(
                "debug",
                f"Received test command from {message.author}, invoking test handler",
            )
            await handle_test_message(self.bot, message)
        if message.author.id == KHY_USER_ID and message.content.startswith(
            "!sync_play_category_perms"
        ):
            pretty_log(
                "info",
                f"Detected sync play category perms command from {message.author.display_name}.",
                label="Sync Play Category Perms Command",
            )
            await sync_play_category_perms(bot=self.bot, message=message)
        # ————————————————————————————————
        # 🐢 CC Bump Reminder Listener
        # ————————————————————————————————
        if guild.id == CC_SERVER_ID:
            if message.channel.id == CC_BUMP_CHANNEL_ID:
                pretty_log(
                    "info",
                    f"Detected message in CC bump channel: Message ID {message.id}",
                    label="CC Bump Reminder Listener",
                )
                await check_cc_bump_reminder(self.bot, message)
            if message.channel.id == CC_SHINY_BONUS_CHANNEL_ID:
                pretty_log(
                    "info",
                    f"Detected message in CC shiny bonus channel: Message ID {message.id}",
                    label="CC Shiny Bonus Listener",
                )
                await read_shiny_bonus_timestamp_from_cc_channel(
                    bot=self.bot, message=message
                )
            if message.channel.id == CC_MH_REPORT_CHANNEL_ID:
                pretty_log(
                    "info",
                    f"Detected message in MeowSummit reports channel: Message ID {message.id}",
                    label="MeowSummit Report Relay",
                )
                await relay_meowsummit_reports(bot=self.bot, message=message)
            if message.channel.id == CC_SPOOKY_HOUR_CHANNEL_ID:
                pretty_log(
                    "info",
                    f"Detected message in CC spooky hour channel: Message ID {message.id}",
                    label="CC Spooky Hour Listener",
                )
                await handle_cc_spooky_hour_message(bot=self.bot, message=message)
            if message.channel.id == CC_WB_SPAWN_CHANNEL_ID:
                pretty_log(
                    "info",
                    f"Detected message in CC WB spawn channel: Message ID {message.id}",
                    label="CC WB Spawn Listener",
                )
                await check_cc_other_wb_reminder(bot=self.bot, message=message)

        # ————————————————————————————————
        # 🐢 Message Variables
        # ————————————————————————————————
        content = message.content
        lowered_content = content.lower() if content else ""
        first_embed = message.embeds[0] if message.embeds else None
        first_embed_author = (
            first_embed.author.name if first_embed and first_embed.author else ""
        )
        first_embed_description = (
            first_embed.description if first_embed and first_embed.description else ""
        )
        first_embed_footer = (
            first_embed.footer.text if first_embed and first_embed.footer else ""
        )
        first_embed_title = (
            first_embed.title if first_embed and first_embed.title else ""
        )

        # ————————————————————————————————
        # 🏰 Ignore non-PokéMeow bot messages
        # ————————————————————————————————
        # 🚫 Ignore all bots except PokéMeow to prevent loops
        if (
            message.author.bot
            and message.author.id != POKEMEOW_APPLICATION_ID
            and not message.webhook_id
        ):
            return
        # 🌊────────────────────────────────────────────
        #          Spooky Hour HW Embed Handler
        # 🌊────────────────────────────────────────────
        if triggers["hw_embed"].lower() in first_embed_author.lower():
            try:
                await handle_spooky_hour_hw_embed(bot=self.bot, message=message)
                pretty_log(
                    "ready",
                    f"Processed Spooky Hour HW embed from message ID {message.id}",
                    label="Spooky Hour HW",
                )
            except Exception as e:
                pretty_log(
                    "❌ ERROR",
                    f"Failed processing Spooky Hour HW embed from message ID {message.id}: {e}",
                    label="Spooky Hour HW",
                )
        # ————————————————————————————————
        # 🐢 Icon Unlock Handler
        # ————————————————————————————————
        if triggers["icon_unlock"].lower() in first_embed_description.lower():
            pretty_log(
                tag="info",
                message=f"Detected icon unlock message in {message.channel.name}",
            )
            await icon_unlock_listener(self.bot, message)
        # ————————————————————————————————
        # 🐢 World Boss Rewards Handler
        # ————————————————————————————————
        if first_embed:
            if (
                "Here are your rewards" in first_embed_title
                and "Boss id:" in first_embed_title
            ):
                pretty_log(
                    tag="info",
                    message=f"Detected world boss rewards message in {message.channel.name}",
                )
                await handle_wb_rewards(self.bot, message)
        # ————————————————————————————————
        # 🐢 Shiny Bonus Lisetner
        # ————————————————————————————————
        if first_embed:
            if triggers["global_bonus"] in first_embed_title:
                pretty_log(
                    "info",
                    f"Detected global bonus embed from PokéMeow bot: Message ID {message.id}",
                    label="Shiny Bonus Listener",
                )
                await handle_pokemeow_global_bonus(bot=self.bot, message=message)

        # ————————————————————————————————
        # 🐢 EE Near Spawn Alert Checker
        # ————————————————————————————————
        if message.embeds:
            embed_title = message.embeds[0].title if message.embeds[0].title else ""
            if triggers["ee_vote_checker"] in embed_title.lower():
                pretty_log(
                    "info",
                    f"Detected EE vote checker embed from PokéMeow bot: Message ID {message.id}",
                    label="EE Near Spawn Alert Checker",
                )
                await check_ee_near_spawn_alert(bot=self.bot, message=message)

        # ————————————————————————————————
        # 🐢 World Boss Command Embed Listener
        # ————————————————————————————————
        if message.embeds:
            embed_title = message.embeds[0].title if message.embeds[0].title else ""
            if triggers["wb_command"] in embed_title.lower():
                pretty_log(
                    "info",
                    f"Detected world boss command embed from PokéMeow bot: Message ID {message.id}",
                    label="World Boss Command Embed Listener",
                )
                await extract_boss_from_wb_command_embed(bot=self.bot, message=message)
        # ————————————————————————————————
        # 🐢 World Boss Spawn Listener
        # ————————————————————————————————
        if message.content:
            if triggers["wb_spawn"] in message.content.lower():
                pretty_log(
                    "info",
                    f"Detected world boss spawn message from PokéMeow bot: Message ID {message.id}",
                    label="World Boss Spawn Listener",
                )
                await extract_boss_from_wb_spawn_command(bot=self.bot, message=message)

        # ————————————————————————————————
        # 🐢 Code Claim Listener
        # ————————————————————————————————
        if content and CODE_USE_PATTERN.search(content):
            try:
                await send_code_claim_to_rs(bot=self.bot, message=message)
                pretty_log(
                    "ready",
                    f"Successfully processed code claim from message ID {getattr(message, 'id', 'unknown')}",
                )
            except Exception as e:
                pretty_log(
                    "critical",
                    f"Failed processing code claim from message ID {getattr(message, 'id', 'unknown')}: {e}",
                )

        # ————————————————————————————————
        # 🐢 Clan Donations
        # ————————————————————————————————
        if content and "You donated" in content and "Celestial" in content:
            pretty_log(
                "info",
                f"Detected clan donation message: {content}",
                label="DONATION_LISTENER",
            )
            await clan_donate_listener(self.bot, message)
        if message.channel.id == CELESTIAL_TEXT_CHANNELS.donations:
            # Clan Bank Donation
            if content and "gave" in content.lower() and "pokecoins" in content.lower():
                pretty_log(
                    "info",
                    f"Detected clan bank donation message: {content}",
                    label="DONATION_LISTENER",
                )
                await give_command_listener(self.bot, message)
        # ————————————————————————————————
        # 🐢 Golden Stone Listener
        # ————————————————————————————————
        if content and triggers["golden_stone"] in content.lower():
            try:
                await golden_stone_listener(bot=self.bot, message=message)
                pretty_log(
                    "ready",
                    f"Successfully processed golden stone claim from message ID {getattr(message, 'id', 'unknown')}",
                )
            except Exception as e:
                pretty_log(
                    "critical",
                    f"Failed processing golden stone claim from message ID {getattr(message, 'id', 'unknown')}: {e}",
                )
        # ————————————————————————————————
        # 🐢 Battle Frontier Listener
        # ————————————————————————————————
        if content and triggers["battle_frontier_ach"] in content.lower():
            try:
                pretty_log(
                    "info",
                    f"Detected Battle Frontier achievement in message ID {getattr(message, 'id', 'unknown')}",
                )
                await handle_battle_frontier_achievement(bot=self.bot, message=message)
                pretty_log(
                    "ready",
                    f"Successfully processed Battle Frontier achievement from message ID {getattr(message, 'id', 'unknown')}",
                )
            except Exception as e:
                pretty_log(
                    "critical",
                    f"Failed processing Battle Frontier achievement from message ID {getattr(message, 'id', 'unknown')}: {e}",
                )
        # ————————————————————————————————
        # 🩵 Incense Listeners
        # ————————————————————————————————
        if first_embed:
            # Incense Command Handler
            if triggers["incense_command"] in first_embed_footer:
                pretty_log(
                    "info",
                    f"Detected incense command embed from PokéMeow bot: Message ID {message.id}",
                    label="Incense Command Handler",
                )
                await incense_command_handler(bot=self.bot, message=message)
        if message.content and triggers["incense_use"] in message.content:
            pretty_log(
                "info",
                f"Detected incense use message from PokéMeow bot: Message ID {message.id}",
                label="Incense Use Handler",
            )
            await incense_use_handler(bot=self.bot, message=message)

        if message.content and triggers["has_incense"] in message.content:
            await server_has_incense_handler(bot=self.bot, message=message)

        if message.content and triggers["incense_depleted"] in message.content:
            pretty_log(
                "info",
                f"Detected incense depleted message from PokéMeow bot: Message ID {message.id}",
                label="Incense Depleted Handler",
            )
            await incense_depleted_handler(bot=self.bot, message=message)
        # 🎉────────────────────────────────────────────
        #   🍀 Channel Boost Listener
        # 🎉────────────────────────────────────────────
        if triggers["channel_boost"].lower() in content.lower():
            try:
                await boost_channel_listener(bot=self.bot, message=message)
                pretty_log(
                    "ready",
                    f"Successfully processed channel boost from message ID {getattr(message, 'id', 'unknown')}",
                )
            except Exception as e:
                pretty_log(
                    "critical",
                    f"Failed processing channel boost from message ID {getattr(message, 'id', 'unknown')}: {e}",
                )
        # 🎉────────────────────────────────────────────
        #   😢 Remove Boost Listener
        # 🎉────────────────────────────────────────────
        if triggers["remove_channel_boost"].lower() in content.lower():
            try:
                await remove_boosted_channel_listener(bot=self.bot, message=message)
                pretty_log(
                    "ready",
                    f"Successfully processed remove channel boost from message ID {getattr(message, 'id', 'unknown')}",
                )
            except Exception as e:
                pretty_log(
                    "critical",
                    f"Failed processing remove channel boost from message ID {getattr(message, 'id', 'unknown')}: {e}",
                )

        # 🌟────────────────────────────────────────────
        #   💠 My Boosted Channel Listener
        # 🌟────────────────────────────────────────────
        if (
            first_embed_title
            and triggers["channel_my_boost"].lower() in first_embed_title.lower()
        ):

            try:
                await my_boosted_channel_listener(bot=self.bot, message=message)
                pretty_log(
                    "ready",
                    f"Successfully processed my boosted channels from message ID {getattr(message, 'id', 'unknown')}",
                )
            except Exception as e:
                pretty_log(
                    "critical",
                    f"Failed processing my boosted channels from message ID {getattr(message, 'id', 'unknown')}: {e}",
                )
        # 🌟────────────────────────────────────────────
        #   💠 Unown Unlock Handler
        # 🌟────────────────────────────────────────────
        if (
            content
            and "unown ruins reward:" in lowered_content
            and ("<:superrare:" in lowered_content or "<:shiny:" in lowered_content)
        ):
            try:
                await process_unown_unlock(bot=self.bot, message=message)
                pretty_log(
                    "ready",
                    f"Successfully processed Unown unlock from message ID {getattr(message, 'id', 'unknown')}",
                )
            except Exception as e:
                pretty_log(
                    "critical",
                    f"Failed processing Unown unlock from message ID {getattr(message, 'id', 'unknown')}: {e}",
                )
        # ————————————————————————————————
        # 🐢 Missing Number Claim Handler
        # ————————————————————————————————
        if first_embed and first_embed_title:
            if "the missing numbers completed" in first_embed_title.lower():
                try:
                    await send_missing_number_claim_to_rs(bot=self.bot, message=message)
                    pretty_log(
                        "ready",
                        f"Successfully processed missing number claim from message ID {getattr(message, 'id', 'unknown')}",
                    )
                except Exception as e:
                    pretty_log(
                        "critical",
                        f"Failed processing missing number claim from message ID {getattr(message, 'id', 'unknown')}: {e}",
                    )

        # 💙───────────────────────────────────────────────💙
        # 🫧 Promo Claim Processing
        # 💙───────────────────────────────────────────────💙
        if first_embed and first_embed_author and first_embed_description:
            if (
                "spent" in first_embed_description.lower()
                and "claimed a" in first_embed_description.lower()
                and "PokeMeow Special Golden Promotionals" in first_embed_author
            ):
                try:
                    pretty_log(
                        "ready",
                        f"Processing promo claim from message ID {getattr(message, 'id', 'unknown')}",
                    )
                    await promo_claim_listener(bot=self.bot, message=message)
                    pretty_log(
                        "ready",
                        f"Successfully processed promo claim from message ID {getattr(message, 'id', 'unknown')}",
                    )
                except Exception as e:
                    pretty_log(
                        "❌ ERROR",
                        f"Failed processing promo claim from message ID {getattr(message, 'id', 'unknown')}: {e}",
                    )
        # 💙───────────────────────────────────────────────💙
        # 🫧 Research Lab Egg Hatch Processing
        # 💙───────────────────────────────────────────────💙
        if first_embed and "research lab hatch" in first_embed_author.lower():
            try:
                pretty_log(
                    "ready",
                    f"Processing Research Lab egg hatch from message ID {getattr(message, 'id', 'unknown')}",
                )
                await handle_res_egg_hatch(bot=self.bot, message=message)
                pretty_log(
                    "ready",
                    f"Successfully processed Research Lab egg hatch from message ID {getattr(message, 'id', 'unknown')}",
                )
            except Exception as e:
                pretty_log(
                    "critical",
                    f"Failed processing Research Lab egg hatch from message ID {getattr(message, 'id', 'unknown')}: {e}",
                )
        # ————————————————————————————————
        # 🩵 Username Change Handler
        # ————————————————————————————————
        if (
            content
            and message.author.id == POKEMEOW_APPLICATION_ID
            and "You spent <:PokeCoin:666879070650236928> **100,000** "
            "to change your username to" in content
        ):
            updated = await handle_username_change(bot=self.bot, message=message)
            pretty_log(
                "info" if updated else "warning",
                (
                    f"Updated username for message ID {message.id}"
                    if updated
                    else f"No database update occurred for username change message ID {message.id}"
                ),
                label="Username Change Handler",
            )


# 🟣────────────────────────────────────────────
#         🐢 Setup Function
# 🟣────────────────────────────────────────────
async def setup(bot: commands.Bot):
    await bot.add_cog(MessageCreateListener(bot))
