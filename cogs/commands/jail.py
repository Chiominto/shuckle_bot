# 🍃─────────────────────────────────────────
#                 Jail Command
# 🍃─────────────────────────────────────────

import random

import discord
from discord import app_commands
from discord.ext import commands

from constants.celestial_constants import (
    CELESTIAL_ROLES,
    CELESTIAL_TEXT_CHANNELS,
)
from utils.db.prisoner_db_func import add_prisoner
from utils.functions.design_embed import design_embed
from utils.functions.expiry_roles import add_expiry_role
from utils.functions.parse_duration import parse_duration
from utils.functions.role_checks import staff_and_celestial_enforcer_only
from utils.functions.webhook_func import send_webhook
from utils.logs.pretty_log import pretty_log

# ──────────────────────────────
# Constants
# ──────────────────────────────
JAIL_ROLE_ID = CELESTIAL_ROLES.prisoner
MOD_LOG_CHANNEL_ID = CELESTIAL_TEXT_CHANNELS.server_logs
PUBLIC_ANNOUNCE_CHANNEL_ID = CELESTIAL_TEXT_CHANNELS.off_topic
JAIL_CHANNEL_ID = CELESTIAL_TEXT_CHANNELS.jail


# ──────────────────────────────
# Jail Management Cog
# ──────────────────────────────
class JailCommands(commands.Cog):
    """🔒 Jail Management Cog"""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # ──────────────────────────────
    # /jail Command
    # ──────────────────────────────
    @app_commands.command(
        name="jail",
        description="Jail a member with a timed role and reason.",
    )
    @staff_and_celestial_enforcer_only()
    @app_commands.describe(
        member="The user to jail.",
        duration="How long they should be jailed for. (e.g. 1m, 2h)",
        reason="Reason for jailing the member.",
    )
    async def jail(
        self,
        interaction: discord.Interaction,
        member: discord.Member,
        duration: str,
        reason: str,
    ):
        # 💙 Defer interaction to prevent timeout
        await interaction.response.defer(ephemeral=True)

        pretty_log(
            "cmd",
            f"{interaction.user} initiated jail for {member} ({duration})",
            label="🔒 JAIL_CMD",
            bot=self.bot,
        )

        # ⏳ Validate input
        if not duration:
            await interaction.followup.send(
                "⏳ Duration must be provided!", ephemeral=True
            )
            return
        try:
            normalized, duration_secs = parse_duration(duration)
        except ValueError as e:
            return await interaction.followup.send(f"❌ {e}", ephemeral=True)
        duration = normalized

        if not reason or len(reason) > 300:
            await interaction.followup.send(
                "❌ Reason must be provided and less than 300 characters.",
                ephemeral=True,
            )
            return

        # 🌟 Fetch jail role
        role = interaction.guild.get_role(JAIL_ROLE_ID)
        if not role:
            await interaction.followup.send(
                "⚠️ Jail role not found on this server.", ephemeral=True
            )
            pretty_log(
                "warn",
                f"Jail role missing in guild {interaction.guild.id}",
                label="🔒 JAIL_CMD",
                bot=self.bot,
            )
            return

        try:
            is_bailable = False

            # 🔹 Apply timed jail role
            await add_expiry_role(
                bot=self.bot,
                member=member,
                role=role,
                expires_in=duration_secs,
                unit="seconds",
            )

            # 🪓 Add prisoner to database
            await add_prisoner(
                bot=self.bot, user=member, reason=reason, bailable=is_bailable
            )
            pretty_log(
                "info",
                f"{member} was jailed for {duration}",
                label="🔒 JAIL_CMD",
                bot=self.bot,
            )

            # 📜 Log to staff
            log_embed = discord.Embed(
                title="🔒 Jail Action Logged",
                description=(
                    f"**Staff:** {interaction.user.mention}\n"
                    f"**User:** {member.mention}\n"
                    f"**Duration:** {duration}\n"
                    f"**Reason:** {reason}"
                ),
                color=discord.Color.orange(),
            )
            log_channel = interaction.guild.get_channel(MOD_LOG_CHANNEL_ID)
            if log_channel:
                await send_webhook(
                    bot=self.bot,
                    channel=log_channel,
                    embed=log_embed,
                )
                pretty_log(
                    "info",
                    f"Staff log sent for {member}",
                    label="🔒 JAIL_CMD",
                    bot=self.bot,
                )

            # 🌐 Public notice
            public_embed = discord.Embed(
                title="⛓️ Someone's been jailed...",
                description=(
                    f"{member.mention} has been placed in <#{JAIL_CHANNEL_ID}> for **{duration}**.\n"
                    f"Let this be a reminder to follow the rules. 😌\n"
                    f"**Reason:** {reason}"
                ),
                color=discord.Color.blurple(),
            )
            footer_options = [
                "📝 This message was brought to you by the Department of Consequences",
                "🎪 Ladies and gentlemen, we have a new circus act!"
                "🎭 And the award for Best Supporting Role in Drama goes to...",
                "📋 Crime doesn't pay... but it does get you a free room! 🏠",
                "🔒 Congratulations! You've unlocked the VIP timeout experience! ⭐",
                "⏰ Time to sit in the corner and think about what you've done",
                "🎪 Welcome to the penalty box • Enjoy your temporary vacation!",
                "📚 Free lesson included: How to follow rules 101",
                "🎮 Achievement unlocked: Rule Breaker (0 points earned)",
                "🏆 You've been promoted to Professional Time-Out Specialist!",
                "🎯 Bullseye! You hit the jail target perfectly",
                "🍿 Intermission time • Reflect on your choices during the break",
                "🎨 Time to practice the art of patience and good behavior",
            ]
            footer_text = random.choice(footer_options)
            public_embed = design_embed(
                embed=public_embed, user=member, footer_text=footer_text
            )
            public_channel = interaction.guild.get_channel(PUBLIC_ANNOUNCE_CHANNEL_ID)
            if public_channel:
                await public_channel.send(embed=public_embed)
                pretty_log(
                    "info",
                    f"Public notice sent for {member}",
                    label="🔒 JAIL_CMD",
                    bot=self.bot,
                )

            # ✅ Confirm to command issuer
            await interaction.followup.send(
                f"✅ {member.mention} has been jailed for {duration}.",
                ephemeral=True,
            )

        except Exception as e:
            pretty_log(
                "error",
                f"Failed to jail {member}: {e}",
                label="🔒 JAIL_CMD",
                bot=self.bot,
            )
            await interaction.followup.send(
                f"❌ Failed to jail member: {e}", ephemeral=True
            )


async def setup(bot: commands.Bot):
    await bot.add_cog(JailCommands(bot))
