from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import psycopg2
from psycopg2.extras import RealDictCursor


@dataclass
class BotUser:
    vk_user_id: int
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    sex: Optional[int] = None
    bdate: Optional[str] = None
    age: Optional[int] = None
    city_id: Optional[int] = None
    city_title: Optional[str] = None
    target_sex: Optional[int] = None
    age_from: Optional[int] = None
    age_to: Optional[int] = None
    search_offset: int = 0
    current_candidate_vk_id: Optional[int] = None


@dataclass
class VkProfile:
    vk_user_id: int
    first_name: str
    last_name: str
    screen_name: Optional[str]
    profile_url: str
    is_closed: Optional[bool]


class Repository:
    def __init__(self, dsn: str) -> None:
        self.dsn = dsn

    def _connect(self):
        return psycopg2.connect(self.dsn)

    def ensure_bot_user(self, vk_user_id: int) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO bot_users (vk_user_id)
                    VALUES (%s)
                    ON CONFLICT (vk_user_id) DO NOTHING
                    """,
                    (vk_user_id,),
                )

    def get_bot_user(self, vk_user_id: int) -> Optional[BotUser]:
        with self._connect() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT
                        vk_user_id,
                        first_name,
                        last_name,
                        sex,
                        bdate,
                        age,
                        city_id,
                        city_title,
                        target_sex,
                        age_from,
                        age_to,
                        search_offset,
                        current_candidate_vk_id
                    FROM bot_users
                    WHERE vk_user_id = %s
                    """,
                    (vk_user_id,),
                )
                row = cur.fetchone()

        if not row:
            return None

        return BotUser(**row)

    def upsert_bot_user_profile(
            self,
            vk_user_id: int,
            first_name: Optional[str],
            last_name: Optional[str],
            sex: Optional[int],
            bdate: Optional[str],
            age: Optional[int],
            city_id: Optional[int],
            city_title: Optional[str],
            target_sex: Optional[int],
            age_from: Optional[int],
            age_to: Optional[int],
    ) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO bot_users (
                        vk_user_id,
                        first_name,
                        last_name,
                        sex,
                        bdate,
                        age,
                        city_id,
                        city_title,
                        target_sex,
                        age_from,
                        age_to
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (vk_user_id)
                    DO UPDATE SET
                        first_name = EXCLUDED.first_name,
                        last_name = EXCLUDED.last_name,
                        sex = COALESCE(EXCLUDED.sex, bot_users.sex),
                        bdate = COALESCE(EXCLUDED.bdate, bot_users.bdate),
                        age = COALESCE(EXCLUDED.age, bot_users.age),
                        city_id = COALESCE(EXCLUDED.city_id, bot_users.city_id),
                        city_title = COALESCE(EXCLUDED.city_title, bot_users.city_title),
                        target_sex = COALESCE(EXCLUDED.target_sex, bot_users.target_sex),
                        age_from = COALESCE(EXCLUDED.age_from, bot_users.age_from),
                        age_to = COALESCE(EXCLUDED.age_to, bot_users.age_to),
                        updated_at = NOW()
                    """,
                    (
                        vk_user_id,
                        first_name,
                        last_name,
                        sex,
                        bdate,
                        age,
                        city_id,
                        city_title,
                        target_sex,
                        age_from,
                        age_to,
                    ),
                )

    def set_age(self, vk_user_id: int, age: int) -> None:
        age_from = max(age - 2, 18)
        age_to = age + 2
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE bot_users
                    SET age = %s,
                        age_from = %s,
                        age_to = %s,
                        updated_at = NOW()
                    WHERE vk_user_id = %s
                    """,
                    (age, age_from, age_to, vk_user_id),
                )

    def set_city(self, vk_user_id: int, city_id: int, city_title: str) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE bot_users
                    SET city_id = %s,
                        city_title = %s,
                        updated_at = NOW()
                    WHERE vk_user_id = %s
                    """,
                    (city_id, city_title, vk_user_id),
                )

    def set_target_sex(self, vk_user_id: int, target_sex: int) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE bot_users
                    SET target_sex = %s,
                        updated_at = NOW()
                    WHERE vk_user_id = %s
                    """,
                    (target_sex, vk_user_id),
                )

    def set_age_range(self, vk_user_id: int, age_from: int, age_to: int) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE bot_users
                    SET age_from = %s,
                        age_to = %s,
                        updated_at = NOW()
                    WHERE vk_user_id = %s
                    """,
                    (age_from, age_to, vk_user_id),
                )

    def set_search_offset(self, vk_user_id: int, offset: int) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE bot_users
                    SET search_offset = %s,
                        updated_at = NOW()
                    WHERE vk_user_id = %s
                    """,
                    (offset, vk_user_id),
                )

    def set_current_candidate(self, vk_user_id: int, candidate_vk_id: Optional[int]) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE bot_users
                    SET current_candidate_vk_id = %s,
                        updated_at = NOW()
                    WHERE vk_user_id = %s
                    """,
                    (candidate_vk_id, vk_user_id),
                )

    def upsert_vk_profile(self, profile: VkProfile) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO vk_profiles (
                        vk_user_id,
                        first_name,
                        last_name,
                        screen_name,
                        profile_url,
                        is_closed
                    )
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (vk_user_id)
                    DO UPDATE SET
                        first_name = EXCLUDED.first_name,
                        last_name = EXCLUDED.last_name,
                        screen_name = EXCLUDED.screen_name,
                        profile_url = EXCLUDED.profile_url,
                        is_closed = EXCLUDED.is_closed,
                        synced_at = NOW()
                    """,
                    (
                        profile.vk_user_id,
                        profile.first_name,
                        profile.last_name,
                        profile.screen_name,
                        profile.profile_url,
                        profile.is_closed,
                    ),
                )

    def is_candidate_seen(self, bot_user_id: int, candidate_id: int) -> bool:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT 1
                    FROM bot_user_candidates
                    WHERE bot_user_id = %s
                      AND candidate_id = %s
                    LIMIT 1
                    """,
                    (bot_user_id, candidate_id),
                )
                return cur.fetchone() is not None

    def mark_candidate(self, bot_user_id: int, candidate_id: int, status: str) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO bot_user_candidates (bot_user_id, candidate_id, status)
                    VALUES (%s, %s, %s::candidate_status)
                    ON CONFLICT (bot_user_id, candidate_id)
                    DO UPDATE SET
                        status = EXCLUDED.status,
                        updated_at = NOW()
                    """,
                    (bot_user_id, candidate_id, status),
                )

    def get_favorites(self, bot_user_id: int) -> list[VkProfile]:
        with self._connect() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT
                        p.vk_user_id,
                        p.first_name,
                        p.last_name,
                        p.screen_name,
                        p.profile_url,
                        p.is_closed
                    FROM bot_user_candidates c
                    JOIN vk_profiles p ON p.vk_user_id = c.candidate_id
                    WHERE c.bot_user_id = %s
                      AND c.status = 'favorite'
                    ORDER BY c.updated_at DESC
                    """,
                    (bot_user_id,),
                )
                rows = cur.fetchall()

        return [VkProfile(**row) for row in rows]