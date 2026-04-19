from __future__ import annotations

from vk_api.keyboard import VkKeyboard, VkKeyboardColor


def main_keyboard() -> str:
    keyboard = VkKeyboard(one_time=False)
    keyboard.add_button("Поиск", color=VkKeyboardColor.PRIMARY)
    keyboard.add_button("Дальше", color=VkKeyboardColor.SECONDARY)
    keyboard.add_line()
    keyboard.add_button("В избранное", color=VkKeyboardColor.POSITIVE)
    keyboard.add_button("Избранное", color=VkKeyboardColor.SECONDARY)
    keyboard.add_line()
    keyboard.add_button("В черный список", color=VkKeyboardColor.NEGATIVE)
    keyboard.add_button("Настройки", color=VkKeyboardColor.SECONDARY)
    return keyboard.get_keyboard()
