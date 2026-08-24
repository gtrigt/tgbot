"""Subscription check for MAX channel."""

from __future__ import annotations

import logging

from maxapi import Bot

logger = logging.getLogger(__name__)


async def is_user_subscribed(bot: Bot, channel_id: int, user_id: int) -> tuple[bool, str | None]:
    """Return (is_subscribed, error_message)."""
    try:
        members_page = await bot.get_chat_members(channel_id, user_ids=[user_id])
        members = members_page.members if members_page.members else []
        return len(members) > 0, None
    except Exception as exc:
        logger.error("Subscription check failed for channel %s: %s", channel_id, exc, exc_info=True)
        return False, (
            "❌ Не удалось проверить подписку.\n\n"
            "Убедитесь, что бот добавлен администратором в канал USCHOOL."
        )
