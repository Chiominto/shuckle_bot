import unittest
from unittest.mock import AsyncMock, patch

from utils.background_tasks.central_loop_tasks import expiry_roles_chacker


class ExpiryRoleCheckerTests(unittest.IsolatedAsyncioTestCase):
    async def test_removes_role_for_each_due_expiry(self):
        bot = object()
        due_roles = [{"user_id": 123, "role_id": 456}]

        with (
            patch.object(
                expiry_roles_chacker,
                "fetch_due_expiry_roles",
                new=AsyncMock(return_value=due_roles),
            ),
            patch.object(
                expiry_roles_chacker,
                "remove_expired_roles",
                new=AsyncMock(),
            ) as remove_expired_roles,
        ):
            await expiry_roles_chacker.check_and_remove_expired_roles(bot)

        remove_expired_roles.assert_awaited_once_with(bot, 123, 456)


if __name__ == "__main__":
    unittest.main()
