from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Optional

from vkinder.vk.client import VkApiClient


@dataclass
class Candidate:
    vk_user_id: int
    first_name: str
    last_name: str
    screen_name: Optional[str]
    is_closed: Optional[bool]

    @property
    def profile_url(self) -> str:
        if self.screen_name:
            return f"https://vk.com/{self.screen_name}"
        return f"https://vk.com/id{self.vk_user_id}"


@dataclass
class PhotoAttachment:
    owner_id: int
    photo_id: int
    likes: int

    @property
    def attachment(self) -> str:
        return f"photo{self.owner_id}_{self.photo_id}"


class VkService:
    def __init__(self, bot_client: VkApiClient, user_client: VkApiClient) -> None:
        self.bot_client = bot_client
        self.user_client = user_client

    def get_user_profile(self, vk_user_id: int) -> dict:
        response = self.user_client.method(
            "users.get",
            {
                "user_ids": str(vk_user_id),
                "fields": "sex,bdate,city,screen_name,is_closed,can_access_closed",
            },
        )
        return response[0] if response else {}

    def find_city_by_name(self, city_name: str) -> tuple[Optional[int], Optional[str]]:
        response = self.user_client.method(
            "database.getCities",
            {
                "q": city_name,
                "country_id": 1,
                "count": 10,
            },
        )
        items = response.get("items", []) if isinstance(response, dict) else []
        if not items:
            return None, None

        city = items[0]
        return int(city["id"]), str(city["title"])

    def search_candidates(
            self,
            city_id: int,
            target_sex: int,
            age_from: int,
            age_to: int,
            offset: int,
            count: int = 50,
    ) -> list[Candidate]:
        response = self.user_client.method(
            "users.search",
            {
                "city": city_id,
                "sex": target_sex,
                "age_from": age_from,
                "age_to": age_to,
                "has_photo": 1,
                "offset": offset,
                "count": count,
                "fields": "screen_name,is_closed,can_access_closed",
            },
        )
        items = response.get("items", []) if isinstance(response, dict) else []
        result: list[Candidate] = []

        for item in items:
            candidate = Candidate(
                vk_user_id=int(item["id"]),
                first_name=str(item.get("first_name", "")),
                last_name=str(item.get("last_name", "")),
                screen_name=item.get("screen_name") or item.get("domain"),
                is_closed=item.get("is_closed"),
            )
            result.append(candidate)

        return result

    def get_top_photos(self, owner_id: int, top_n: int = 3) -> list[PhotoAttachment]:
        albums = ["profile", "wall"]
        all_photos: list[PhotoAttachment] = []

        for album_name in albums:
            response = self.user_client.method(
                "photos.get",
                {
                    "owner_id": owner_id,
                    "album_id": album_name,
                    "extended": 1,
                    "count": 100,
                },
            )
            items = response.get("items", []) if isinstance(response, dict) else []

            for item in items:
                likes = 0
                likes_data = item.get("likes")
                if isinstance(likes_data, dict):
                    likes = int(likes_data.get("count", 0))

                all_photos.append(
                    PhotoAttachment(
                        owner_id=int(item["owner_id"]),
                        photo_id=int(item["id"]),
                        likes=likes,
                    )
                )

        unique: dict[tuple[int, int], PhotoAttachment] = {}
        for photo in all_photos:
            unique[(photo.owner_id, photo.photo_id)] = photo

        top = sorted(unique.values(), key=lambda x: x.likes, reverse=True)
        return top[:top_n]

    @staticmethod
    def calculate_age(bdate: Optional[str]) -> Optional[int]:
        if not bdate:
            return None

        parts = bdate.split(".")
        if len(parts) != 3:
            return None

        day, month, year = map(int, parts)
        today = date.today()
        age = today.year - year

        if (today.month, today.day) < (month, day):
            age -= 1

        return age

    @staticmethod
    def default_target_sex(user_sex: Optional[int]) -> Optional[int]:
        if user_sex == 1:
            return 2
        if user_sex == 2:
            return 1
        return None