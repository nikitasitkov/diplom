from __future__ import annotations

from typing import Any

import vk_api


class VkApiClient:
    def __init__(self, token: str, api_version: str) -> None:
        self.session = vk_api.VkApi(token=token, api_version=api_version)
        self.api = self.session.get_api()

    def method(self, name: str, params: dict[str, Any]) -> Any:
        return self.session.method(name, params)
