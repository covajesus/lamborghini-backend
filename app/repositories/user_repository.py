from copy import deepcopy

from app.domain.entities import AdminUser
from app.repositories.memory_repository import _next_int_id


class InMemoryUserRepository:
    def __init__(self, seed: list[AdminUser] | None = None) -> None:
        self._items: dict[int, AdminUser] = {}
        for user in seed or []:
            user_id = user.id
            if user_id is None or int(user_id) == 0:
                user_id = _next_int_id(self._items)
                user = AdminUser(
                    id=user_id,
                    email=user.email,
                    full_name=user.full_name,
                    hashed_password=user.hashed_password,
                    role=user.role,
                )
            self._items[int(user_id)] = deepcopy(user)

    def get_by_email(self, email: str) -> AdminUser | None:
        needle = email.lower()
        for user in self._items.values():
            if user.email.lower() == needle:
                return deepcopy(user)
        return None

    def get_by_id(self, user_id: int) -> AdminUser | None:
        user = self._items.get(int(user_id))
        return deepcopy(user) if user else None
