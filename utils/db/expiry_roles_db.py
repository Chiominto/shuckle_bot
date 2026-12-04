import discord

from utils.logs.pretty_log import pretty_log

async def upsert_expiry_role(
    bot: discord.Client,
    user_id: int,
    user_name: str,
    role_id: int,
    role_name: str,
    assigned_at: int,
    expires_on: int,
):
    try:
        async with bot.pg_pool.acquire() as conn:
            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS expiry_roles (
                    user_id BIGINT NOT NULL,
                    user_name TEXT,
                    role_id BIGINT NOT NULL,
                    role_name TEXT,
                    assigned_at BIGINT,
                    expires_on BIGINT,
                    PRIMARY KEY (user_id, role_id)
                )
                """
            )
            await conn.execute(
                """
                INSERT INTO expiry_roles (user_id, user_name, role_id, role_name, assigned_at, expires_on)
                VALUES ($1, $2, $3, $4, $5, $6)
                ON CONFLICT (user_id, role_id)
                DO UPDATE SET user_name = EXCLUDED.user_name, role_name = EXCLUDED.role_name, assigned_at = EXCLUDED.assigned_at, expires_on = EXCLUDED.expires_on
                """,
                user_id,
                user_name,
                role_id,
                role_name,
                assigned_at,
                expires_on,
            )
    except Exception as e:
        pretty_log(
            "error",
            f"Failed to upsert expiry role for user {user_id} and role {role_id}: {e}",
            label="⚠️ Expiry Role DB ERROR",
        )
        raise


async def remove_expiry_role(
    bot: discord.Client,
    user_id: int,
    role_id: int,
):
    try:
        async with bot.pg_pool.acquire() as conn:
            await conn.execute(
                "DELETE FROM expiry_roles WHERE user_id = $1 AND role_id = $2",
                user_id,
                role_id,
            )
    except Exception as e:
        pretty_log(
            "error",
            f"Failed to remove expiry role for user {user_id} and role {role_id}: {e}",
            label="⚠️ Expiry Role DB ERROR",
        )


# Fetch all due expiry roles
async def fetch_due_expiry_roles(
    bot: discord.Client,
):
    try:
        async with bot.pg_pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT user_id, user_name, role_id, role_name, assigned_at, expires_on FROM expiry_roles WHERE expires_on <= EXTRACT(EPOCH FROM NOW())"
            )
            return rows
    except Exception as e:
        pretty_log(
            "error",
            f"Failed to fetch due expiry roles: {e}",
            label="⚠️ Expiry Role DB ERROR",
        )
        return []
