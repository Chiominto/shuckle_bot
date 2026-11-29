import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from utils.cache.cache_list import AFK_CACHE
from utils.cache import afk_user_cache
from utils.db import afk_db


def bot_with_connection(conn):
    acquire = MagicMock()
    acquire.__aenter__ = AsyncMock(return_value=conn)
    acquire.__aexit__ = AsyncMock(return_value=False)
    return SimpleNamespace(pg_pool=SimpleNamespace(acquire=lambda: acquire))


class AFKDatabaseFailureTests(unittest.IsolatedAsyncioTestCase):
    async def test_upsert_propagates_database_failure(self):
        conn = SimpleNamespace(execute=AsyncMock(side_effect=RuntimeError("db unavailable")))
        bot = bot_with_connection(conn)

        with patch.object(afk_db, "pretty_log"):
            with self.assertRaisesRegex(RuntimeError, "db unavailable"):
                await afk_db.upsert_afk(bot, 123, "user", "reason", 456)

    async def test_reason_update_propagates_database_failure(self):
        conn = SimpleNamespace(execute=AsyncMock(side_effect=RuntimeError("db unavailable")))
        bot = bot_with_connection(conn)

        with patch.object(afk_db, "pretty_log"):
            with self.assertRaisesRegex(RuntimeError, "db unavailable"):
                await afk_db.update_afk_reason(bot, 123, "user", "reason")

    async def test_clear_propagates_database_failure(self):
        conn = SimpleNamespace(execute=AsyncMock(side_effect=RuntimeError("db unavailable")))
        bot = bot_with_connection(conn)

        with patch.object(afk_db, "pretty_log"):
            with self.assertRaisesRegex(RuntimeError, "db unavailable"):
                await afk_db.clear_afk(bot, 123, "user")

    async def test_failed_cache_reload_preserves_existing_entries(self):
        existing_row = {
            "user_id": 123,
            "user_name": "user",
            "reason": "still AFK",
            "started_at": 456,
        }

        with (
            patch.dict(AFK_CACHE, {123: existing_row}, clear=True),
            patch.object(
                afk_db,
                "fetch_all_afk",
                new=AsyncMock(side_effect=RuntimeError("db unavailable")),
            ),
            patch.object(afk_user_cache, "pretty_log"),
        ):
            with self.assertRaisesRegex(RuntimeError, "db unavailable"):
                await afk_user_cache.load_afk_cache(SimpleNamespace())

            self.assertEqual(AFK_CACHE, {123: existing_row})

    async def test_fetch_all_propagates_database_failure(self):
        conn = SimpleNamespace(fetch=AsyncMock(side_effect=RuntimeError("db unavailable")))
        bot = bot_with_connection(conn)

        with patch.object(afk_db, "pretty_log"):
            with self.assertRaisesRegex(RuntimeError, "db unavailable"):
                await afk_db.fetch_all_afk(bot)
