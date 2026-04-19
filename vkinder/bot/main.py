from __future__ import annotations

import logging

from vk_api.bot_longpoll import VkBotEventType, VkBotLongPoll
from vk_api.exceptions import ApiError
from vk_api.utils import get_random_id

from vkinder.bot.handlers import handle_message
from vkinder.config import load_config
from vkinder.db.repository import Repository
from vkinder.vk.client import VkApiClient
from vkinder.vk.service import VkService


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)


def main() -> None:
    config = load_config()

    repo = Repository(config.db_dsn)

    bot_client = VkApiClient(
        token=config.vk_group_token,
        api_version=config.vk_api_version,
    )

    user_client = VkApiClient(
        token=config.vk_user_token,
        api_version=config.vk_api_version,
    )

    vk_service = VkService(
        bot_client=bot_client,
        user_client=user_client,
    )

    longpoll = VkBotLongPoll(bot_client.session, config.vk_group_id)
    api = bot_client.session.get_api()

    logging.info("VKinder bot started")

    for event in longpoll.listen():
        if event.type != VkBotEventType.MESSAGE_NEW:
            continue

        message_data = event.object["message"]
        from_id = message_data["from_id"]
        text = message_data.get("text", "")

        logging.info("Message from %s: %s", from_id, text)

        try:
            response = handle_message(
                from_id=from_id,
                text=text,
                repo=repo,
                vk_service=vk_service,
            )

            api.messages.send(
                peer_id=from_id,
                random_id=get_random_id(),
                message=response.message,
                attachment=response.attachment,
                keyboard=response.keyboard_json,
            )

        except ApiError as exc:
            logging.exception("VK API error: %s", exc)
            api.messages.send(
                peer_id=from_id,
                random_id=get_random_id(),
                message=(
                    "Произошла ошибка VK API. "
                    "Проверь токены, права доступа и настройки Long Poll."
                ),
            )

        except Exception as exc:  # noqa: BLE001
            logging.exception("Unhandled error: %s", exc)
            api.messages.send(
                peer_id=from_id,
                random_id=get_random_id(),
                message="Произошла внутренняя ошибка. Посмотри консоль приложения.",
            )


if __name__ == "__main__":
    main()