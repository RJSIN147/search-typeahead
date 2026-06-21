"""Consistent hash ring for mapping cache keys to Redis nodes."""

import bisect
import hashlib


class ConsistentHashRing:
    """A sorted ring of virtual node hashes that routes keys to physical nodes."""

    def __init__(self, nodes: list[str], vnodes_per_node: int = 150) -> None:
        if not nodes:
            raise ValueError("At least one node is required")

        entries: list[tuple[int, str]] = []
        for node in nodes:
            for vnode in range(vnodes_per_node):
                entries.append((self._digest(f"{node}:{vnode}"), node))

        entries.sort(key=lambda item: item[0])
        self._entries = entries
        self._hashes = [entry[0] for entry in entries]

    @staticmethod
    def _digest(key: str) -> int:
        return int(hashlib.md5(key.encode()).hexdigest(), 16)

    def get_node(self, key: str) -> str:
        """Return the physical node responsible for the given key."""
        key_hash = self._digest(key)
        index = bisect.bisect_left(self._hashes, key_hash)
        if index == len(self._entries):
            index = 0
        return self._entries[index][1]
