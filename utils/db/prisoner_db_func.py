# utils/database/prisoners_db.py
import discord

from utils.logs.pretty_log import pretty_log

# ─────────────────────────────
#     🐾 Prisoners DB Functions
# ─────────────────────────────


async def add_prisoner(bot, user: discord.Member, reason: str, bailable: bool = True):
    """Add a user to the prisoners table (or update if already exists)."""
    user_name = user.display_name
    user_id = user.id
    async with bot.pg_pool.acquire() as conn:
        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS prisoners (
                user_id BIGINT PRIMARY KEY,
                user_name TEXT NOT NULL,
                reason TEXT NOT NULL,
                bailable BOOLEAN NOT NULL DEFAULT TRUE,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
            """
        )
        query = """
        INSERT INTO prisoners (user_id, user_name, reason, bailable)
        VALUES ($1, $2, $3, $4)
        ON CONFLICT (user_id) DO UPDATE
        SET user_name = EXCLUDED.user_name,
            reason = EXCLUDED.reason,
            bailable = EXCLUDED.bailable,
            created_at = NOW();
        """
        await conn.execute(query, user_id, user_name, reason, bailable)
        pretty_log(
            tag="success",
            message=f"Prisoner added/updated: {user_name} ({user_id})",
            label="🪓 Prisoner DB",
        )


# 🐾─────────────────────────────────────────────
#        Check if Prisoner is Bailable
# 🐾─────────────────────────────────────────────


async def check_if_bailable(bot, user_id: int) -> bool | None:
    """Check if a prisoner is bailable. Returns True/False, or None if not a prisoner."""
    async with bot.pg_pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT bailable FROM prisoners WHERE user_id = $1", user_id
        )
        if row is None:
            pretty_log(
                tag="info",
                message=f"No prisoner found for {user_id} when checking bailable status.",
                label="🪓 Prisoner DB",
            )
            return None

        is_bailable = row["bailable"]
        pretty_log(
            tag="info",
            message=f"Prisoner {user_id} bailable status: {is_bailable}",
            label="🪓 Prisoner DB",
        )
        return is_bailable


async def remove_prisoner(bot, user_id: int) -> bool:
    """Remove a user from the prisoners table. Returns True if removed."""
    async with bot.pg_pool.acquire() as conn:
        result = await conn.execute("DELETE FROM prisoners WHERE user_id = $1", user_id)
        removed = result.endswith("1")
        pretty_log(
            tag="success" if removed else "info",
            message=(
                f"Prisoner removed: {user_id}"
                if removed
                else f"No prisoner found for {user_id}"
            ),
            label="🪓 Prisoner DB",
        )
        return removed


async def is_prisoner(bot, user_id: int) -> dict | None:
    """Check if a user is in the prisoners table."""
    async with bot.pg_pool.acquire() as conn:
        row = await conn.fetchrow("SELECT * FROM prisoners WHERE user_id = $1", user_id)
        return dict(row) if row else None
