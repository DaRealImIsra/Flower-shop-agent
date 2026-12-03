"""Trie for product lookup: exact search, autocomplete and typo-tolerant search."""

import unicodedata


def normalize(text: str) -> str:
    """Lowercase, trim and strip accents: '  Girasól ' -> 'girasol'."""
    text = unicodedata.normalize("NFD", text.strip().lower())
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


class TrieNode:
    __slots__ = ("children", "value")

    def __init__(self):
        self.children = {}   # char -> TrieNode
        self.value = None    # e.g. product id, set only where a word ends


class Trie:
    def __init__(self):
        self.root = TrieNode()

    def insert(self, word: str, value) -> None:
        """Store a word (e.g. 'rosas rojas') with a value (e.g. its product id)."""
        node = self.root
        for ch in normalize(word):
            node = node.children.setdefault(ch, TrieNode())
        node.value = value

    def search(self, word: str):
        """Exact lookup. Returns the stored value, or None if the word isn't stored."""
        node = self._find(normalize(word))
        return node.value if node else None

    def autocomplete(self, prefix: str, limit: int = 5) -> list:
        """Up to `limit` (word, value) pairs that start with `prefix`, alphabetical."""
        prefix = normalize(prefix)
        node = self._find(prefix)
        results = []
        if node:
            self._collect(node, prefix, results, limit)
        return results

    def fuzzy_search(self, word: str, max_dist: int = 1) -> list:
        """Stored words within `max_dist` edits (Levenshtein) of `word`.

        Returns (word, value, distance) tuples, closest first. Walks the trie
        once, carrying one row of the edit-distance table, and prunes branches
        that can no longer match, so it's much cheaper than comparing against
        every stored word.
        """
        word = normalize(word)
        first_row = list(range(len(word) + 1))
        results = []
        for ch, child in self.root.children.items():
            self._fuzzy(child, ch, ch, word, first_row, max_dist, results)
        return sorted(results, key=lambda r: r[2])

    # --- helpers -----------------------------------------------------------

    def _find(self, text: str):
        node = self.root
        for ch in text:
            node = node.children.get(ch)
            if node is None:
                return None
        return node

    def _collect(self, node, prefix, results, limit) -> None:
        if len(results) >= limit:
            return
        if node.value is not None:
            results.append((prefix, node.value))
        for ch, child in sorted(node.children.items()):
            self._collect(child, prefix + ch, results, limit)

    def _fuzzy(self, node, ch, prefix, word, prev_row, max_dist, results) -> None:
        row = [prev_row[0] + 1]
        for i in range(1, len(word) + 1):
            cost = 0 if word[i - 1] == ch else 1
            row.append(min(row[i - 1] + 1, prev_row[i] + 1, prev_row[i - 1] + cost))

        if node.value is not None and row[-1] <= max_dist:
            results.append((prefix, node.value, row[-1]))

        if min(row) <= max_dist:  # otherwise no word below here can match
            for next_ch, child in node.children.items():
                self._fuzzy(child, next_ch, prefix + next_ch, word, row, max_dist, results)
