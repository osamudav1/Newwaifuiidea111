"""Owner/sudo checks that follow config.SUDO_USERS as it changes at runtime."""

from pyrogram import filters

import config


def admin_ids() -> list[int]:
    return [i for i in dict.fromkeys([*config.SUDO_USERS, config.OWNER_ID]) if i]


def _is_admin(_, __, update) -> bool:
    return bool(update.from_user and update.from_user.id in admin_ids())


sudo_filter = filters.create(_is_admin, "SudoFilter")
