from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    vk_group_token: str
    vk_user_token: str
    vk_group_id: int
    vk_api_version: str
    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: str

    @property
    def db_dsn(self) -> str:
        return (
            f"host={self.db_host} "
            f"port={self.db_port} "
            f"dbname={self.db_name} "
            f"user={self.db_user} "
            f"password={self.db_password}"
        )


def _get_required(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise ValueError(
            f"Не задана переменная окружения {name}. "
            f"Заполни файл .env по образцу из .env.example."
        )
    return value


def load_config() -> Config:
    load_dotenv()

    return Config(
        vk_group_token=_get_required("VK_GROUP_TOKEN"),
        vk_user_token=_get_required("VK_USER_TOKEN"),
        vk_group_id=int(_get_required("VK_GROUP_ID")),
        vk_api_version=os.getenv("VK_API_VERSION", "5.199"),
        db_host=os.getenv("DB_HOST", "localhost"),
        db_port=int(os.getenv("DB_PORT", "5432")),
        db_name=os.getenv("DB_NAME", "vkinder"),
        db_user=os.getenv("DB_USER", "postgres"),
        db_password=_get_required("DB_PASSWORD"),
    )