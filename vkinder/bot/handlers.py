from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

from vkinder.bot.keyboards import main_keyboard
from vkinder.db.repository import BotUser, Repository, VkProfile
from vkinder.vk.service import Candidate, VkService


@dataclass
class BotResponse:
    message: str
    attachment: str = ""
    keyboard_json: Optional[str] = None


def _candidate_to_profile(candidate: Candidate) -> VkProfile:
    return VkProfile(
        vk_user_id=candidate.vk_user_id,
        first_name=candidate.first_name,
        last_name=candidate.last_name,
        screen_name=candidate.screen_name,
        profile_url=candidate.profile_url,
        is_closed=candidate.is_closed,
    )


def _sync_user_profile(repo: Repository, vk_service: VkService, vk_user_id: int) -> None:
    profile = vk_service.get_user_profile(vk_user_id)
    age = vk_service.calculate_age(profile.get("bdate"))
    sex = profile.get("sex")
    city = profile.get("city") or {}
    city_id = city.get("id")
    city_title = city.get("title")
    target_sex = vk_service.default_target_sex(sex)

    age_from = max(age - 2, 18) if age else None
    age_to = age + 2 if age else None

    repo.upsert_bot_user_profile(
        vk_user_id=vk_user_id,
        first_name=profile.get("first_name"),
        last_name=profile.get("last_name"),
        sex=sex,
        bdate=profile.get("bdate"),
        age=age,
        city_id=city_id,
        city_title=city_title,
        target_sex=target_sex,
        age_from=age_from,
        age_to=age_to,
    )


def _build_settings_message(user: BotUser) -> str:
    target_sex = "не задан"
    if user.target_sex == 1:
        target_sex = "женщины"
    elif user.target_sex == 2:
        target_sex = "мужчины"

    return (
        "Текущие настройки:\n"
        f"- возраст пользователя: {user.age if user.age else 'не указан'}\n"
        f"- город: {user.city_title if user.city_title else 'не указан'}\n"
        f"- ищем: {target_sex}\n"
        f"- диапазон возраста: "
        f"{user.age_from if user.age_from else 'не задан'} - "
        f"{user.age_to if user.age_to else 'не задан'}\n\n"
        "Можно написать:\n"
        "- возраст 25\n"
        "- город Москва\n"
        "- ищу м\n"
        "- ищу ж\n"
        "- диапазон 20 30"
    )


def _ensure_search_ready(user: BotUser) -> Optional[str]:
    missing = []
    if not user.city_id:
        missing.append("город")
    if not user.age_from or not user.age_to:
        missing.append("возраст")
    if not user.target_sex:
        missing.append("пол поиска")

    if missing:
        parts = ", ".join(missing)
        return (
            f"Не хватает данных для поиска: {parts}.\n\n"
            "Напиши, например:\n"
            "- возраст 25\n"
            "- город Москва\n"
            "- ищу м\n"
            "- ищу ж\n"
            "- диапазон 20 30"
        )
    return None


def _show_next_candidate(
    repo: Repository,
    vk_service: VkService,
    user: BotUser,
) -> BotResponse:
    ready_error = _ensure_search_ready(user)
    if ready_error:
        return BotResponse(ready_error, keyboard_json=main_keyboard())

    batch = vk_service.search_candidates(
        city_id=user.city_id,
        target_sex=user.target_sex,
        age_from=user.age_from,
        age_to=user.age_to,
        offset=user.search_offset,
        count=50,
    )

    if not batch:
        return BotResponse(
            "Кандидаты не найдены. Попробуй изменить настройки поиска.",
            keyboard_json=main_keyboard(),
        )

    new_offset = user.search_offset

    for candidate in batch:
        new_offset += 1

        if candidate.vk_user_id == user.vk_user_id:
            continue

        if candidate.is_closed:
            continue

        if repo.is_candidate_seen(user.vk_user_id, candidate.vk_user_id):
            continue

        profile = _candidate_to_profile(candidate)
        repo.upsert_vk_profile(profile)
        repo.mark_candidate(user.vk_user_id, candidate.vk_user_id, "shown")
        repo.set_current_candidate(user.vk_user_id, candidate.vk_user_id)
        repo.set_search_offset(user.vk_user_id, new_offset)

        photos = vk_service.get_top_photos(candidate.vk_user_id)
        attachments = ",".join(photo.attachment for photo in photos)

        message = (
            f"{candidate.first_name} {candidate.last_name}\n"
            f"{candidate.profile_url}"
        )
        return BotResponse(
            message=message,
            attachment=attachments,
            keyboard_json=main_keyboard(),
        )

    repo.set_search_offset(user.vk_user_id, new_offset)
    return BotResponse(
        "Подходящие кандидаты в этой пачке закончились. Нажми «Дальше» ещё раз.",
        keyboard_json=main_keyboard(),
    )


def _handle_age_command(repo: Repository, vk_user_id: int, text: str) -> Optional[BotResponse]:
    match = re.fullmatch(r"возраст\s+(\d{1,2})", text)
    if not match:
        return None

    age = int(match.group(1))
    if age < 18 or age > 99:
        return BotResponse("Возраст должен быть в диапазоне от 18 до 99.", keyboard_json=main_keyboard())

    repo.set_age(vk_user_id, age)
    return BotResponse(
        f"Возраст сохранён: {age}. Диапазон поиска обновлён автоматически.",
        keyboard_json=main_keyboard(),
    )


def _handle_range_command(repo: Repository, vk_user_id: int, text: str) -> Optional[BotResponse]:
    match = re.fullmatch(r"диапазон\s+(\d{1,2})\s+(\d{1,2})", text)
    if not match:
        return None

    age_from = int(match.group(1))
    age_to = int(match.group(2))

    if age_from < 18 or age_to > 99 or age_from > age_to:
        return BotResponse(
            "Некорректный диапазон. Пример: диапазон 20 30",
            keyboard_json=main_keyboard(),
        )

    repo.set_age_range(vk_user_id, age_from, age_to)
    return BotResponse(
        f"Диапазон поиска сохранён: {age_from}-{age_to}.",
        keyboard_json=main_keyboard(),
    )


def _handle_target_sex_command(repo: Repository, vk_user_id: int, text: str) -> Optional[BotResponse]:
    if text == "ищу м":
        repo.set_target_sex(vk_user_id, 2)
        return BotResponse("Настройка сохранена: ищем мужчин.", keyboard_json=main_keyboard())

    if text == "ищу ж":
        repo.set_target_sex(vk_user_id, 1)
        return BotResponse("Настройка сохранена: ищем женщин.", keyboard_json=main_keyboard())

    return None


def _handle_city_command(
    repo: Repository,
    vk_service: VkService,
    vk_user_id: int,
    text: str,
) -> Optional[BotResponse]:
    match = re.fullmatch(r"город\s+(.+)", text)
    if not match:
        return None

    city_name = match.group(1).strip()
    city_id, city_title = vk_service.find_city_by_name(city_name)
    if not city_id or not city_title:
        return BotResponse(
            "Не удалось найти такой город в VK. Попробуй написать точнее.",
            keyboard_json=main_keyboard(),
        )

    repo.set_city(vk_user_id, city_id, city_title)
    return BotResponse(
        f"Город сохранён: {city_title}.",
        keyboard_json=main_keyboard(),
    )


def handle_message(
    from_id: int,
    text: str,
    repo: Repository,
    vk_service: VkService,
) -> BotResponse:
    normalized = text.strip().lower()
    repo.ensure_bot_user(from_id)

    if normalized in {"start", "начать"}:
        _sync_user_profile(repo, vk_service, from_id)
        user = repo.get_bot_user(from_id)
        return BotResponse(
            "Привет! Я VKinder.\n\n"
            "Я могу искать людей по возрасту, полу и городу, "
            "показывать 3 популярные фотографии и сохранять кандидатов в избранное.\n\n"
            + _build_settings_message(user),
            keyboard_json=main_keyboard(),
        )

    age_response = _handle_age_command(repo, from_id, normalized)
    if age_response:
        return age_response

    range_response = _handle_range_command(repo, from_id, normalized)
    if range_response:
        return range_response

    sex_response = _handle_target_sex_command(repo, from_id, normalized)
    if sex_response:
        return sex_response

    city_response = _handle_city_command(repo, vk_service, from_id, normalized)
    if city_response:
        return city_response

    user = repo.get_bot_user(from_id)
    if not user:
        return BotResponse(
            "Сначала напиши «Начать».",
            keyboard_json=main_keyboard(),
        )

    if normalized == "настройки":
        return BotResponse(_build_settings_message(user), keyboard_json=main_keyboard())

    if normalized in {"поиск", "дальше"}:
        return _show_next_candidate(repo, vk_service, user)

    if normalized == "в избранное":
        if not user.current_candidate_vk_id:
            return BotResponse(
                "Сначала покажи кандидата командой «Поиск».",
                keyboard_json=main_keyboard(),
            )
        repo.mark_candidate(from_id, user.current_candidate_vk_id, "favorite")
        return BotResponse(
            "Кандидат добавлен в избранное.",
            keyboard_json=main_keyboard(),
        )

    if normalized == "в черный список":
        if not user.current_candidate_vk_id:
            return BotResponse(
                "Сначала покажи кандидата командой «Поиск».",
                keyboard_json=main_keyboard(),
            )
        repo.mark_candidate(from_id, user.current_candidate_vk_id, "blacklisted")
        return BotResponse(
            "Кандидат добавлен в чёрный список.",
            keyboard_json=main_keyboard(),
        )

    if normalized == "избранное":
        favorites = repo.get_favorites(from_id)
        if not favorites:
            return BotResponse(
                "Список избранных пока пуст.",
                keyboard_json=main_keyboard(),
            )

        lines = ["Избранные кандидаты:"]
        for index, item in enumerate(favorites, start=1):
            lines.append(f"{index}. {item.first_name} {item.last_name} — {item.profile_url}")

        return BotResponse("\n".join(lines), keyboard_json=main_keyboard())

    return BotResponse(
        "Не понял команду. Нажми кнопку или напиши: поиск, дальше, в избранное, избранное, настройки.",
        keyboard_json=main_keyboard(),
    )
