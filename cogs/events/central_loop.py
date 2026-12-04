import asyncio

from discord.ext import commands

# 🧹 Import your scheduled tasks
from utils.background_tasks.central_loop_tasks.expiry_roles_chacker import check_and_remove_expired_roles
from utils.background_tasks.central_loop_tasks.shiny_bonus_checker import check_and_handle_expired_shiny_bonus
from utils.background_tasks.central_loop_tasks.spooky_hour_checker import check_and_handle_spooky_hour_expiry
from utils.logs.pretty_log import pretty_log


# 🍰──────────────────────────────
#   🎀 Cog: CentralLoop
#   Handles background tasks every 60 seconds
# 🍰──────────────────────────────
class CentralLoop(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.loop_task = None

    def cog_unload(self):
        if self.loop_task and not self.loop_task.done():
            self.loop_task.cancel()
            pretty_log(
                "warn",
                "Loop task cancelled on cog unload.",
                label="CENTRAL LOOP",
                bot=self.bot,
            )

    async def central_loop(self):
        """Background loop that ticks every 60 seconds"""
        await self.bot.wait_until_ready()

        pretty_log(
            "",
            "✅ Central loop started!",
            label="🧭 CENTRAL LOOP",
            bot=self.bot,
        )
        while not self.bot.is_closed():
            try:
                """pretty_log(
                    "",
                    "🔂 Running background checks...",
                    label="🧭 CENTRAL LOOP",
                    bot=self.bot,
                )"""

                # 💎 Check if shiny bonus has expired
                await check_and_handle_expired_shiny_bonus(bot=self.bot)

                # 🕒 Check if Spooky Hour has expired
                await check_and_handle_spooky_hour_expiry(bot=self.bot)

                # ⛓️ Remove expired jail roles
                await check_and_remove_expired_roles(bot=self.bot)

            except Exception as e:
                pretty_log(
                    "error",
                    f"{e}",
                    label="CENTRAL LOOP ERROR",
                    bot=self.bot,
                )
            await asyncio.sleep(60)  # ⏱ tick interval

    @commands.Cog.listener()
    async def on_ready(self):
        """Start the loop automatically once the bot is ready"""
        if not self.loop_task:
            self.loop_task = asyncio.create_task(self.central_loop())


# ====================
# 🔹 Setup
# ====================
async def setup(bot: commands.Bot):
    cog = CentralLoop(bot)
    await bot.add_cog(cog)

    print("\n[📋 CENTRAL LOOP CHECKLIST] Scheduled tasks loaded:")
    print("  ─────────────────────────────────────────────")
    print("  ✅ 💎  shiny_bonus_checker")
    print("  ✅ 🕒  spooky_hour_checker")
    print("  ✅ ⛓️  expiry_roles_checker")
    print("  🧭 CentralLoop ticking every 60 seconds!")
    print("  ─────────────────────────────────────────────\n")
