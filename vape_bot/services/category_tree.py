"""Дерево категорій з відповіді Poster menu.getCategories."""

import logging

logger = logging.getLogger(__name__)

# parent_category кореневих категорій у Poster
ROOT_ID = 0


class CategoryTree:
    """Категорії Poster. Порядок дітей = порядок у відповіді API.

    Категорії без шляху до кореня (батька нема у відповіді) відкидаються.
    """

    def __init__(self, raw: list[dict]):
        names: dict[int, str] = {}
        parents: dict[int, int] = {}
        children: dict[int, list[int]] = {}
        for item in raw:
            category_id = int(item["category_id"])
            parent_id = int(item["parent_category"])
            names[category_id] = item["category_name"]
            parents[category_id] = parent_id
            children.setdefault(parent_id, []).append(category_id)

        reachable: set[int] = set()
        queue = [ROOT_ID]
        while queue:
            found = children.get(queue.pop(), [])
            reachable.update(found)
            queue.extend(found)

        self._names = {i: names[i] for i in reachable}
        self._parents = {i: parents[i] for i in reachable}
        self._children = {
            parent_id: ids for parent_id, ids in children.items()
            if parent_id == ROOT_ID or parent_id in reachable
        }

        skipped = sorted(set(names) - reachable)
        if skipped:
            logger.warning("Categories without a path to root, skipped: %s", skipped)

    def exists(self, category_id: int) -> bool:
        return category_id in self._names

    def name(self, category_id: int) -> str:
        return self._names[category_id]

    def parent(self, category_id: int) -> int:
        return self._parents[category_id]

    def children(self, category_id: int) -> list[int]:
        return self._children.get(category_id, [])

    def path(self, category_id: int) -> list[str]:
        """Назви від кореня до категорії. Порожній список, якщо її нема."""
        names = []
        while category_id in self._names:
            names.append(self._names[category_id])
            category_id = self._parents[category_id]
        return names[::-1]
