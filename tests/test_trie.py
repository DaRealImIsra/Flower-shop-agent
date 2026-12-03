from src.dsa.trie import Trie, normalize


def make_trie():
    trie = Trie()
    names = ["rosas rojas", "rosas rosas", "girasol", "tulipan", "gerbera"]
    for product_id, name in enumerate(names):
        trie.insert(name, product_id)
    return trie


def test_normalize_strips_accents_case_and_spaces():
    assert normalize("  Girasól ") == "girasol"


def test_search_exact_ignores_case():
    assert make_trie().search("Rosas Rojas") == 0


def test_search_missing_word():
    assert make_trie().search("orquidea") is None


def test_prefix_alone_is_not_a_word():
    assert make_trie().search("rosas") is None


def test_search_ignores_accents():
    assert make_trie().search("Tulipán") == 3


def test_autocomplete_returns_matches_in_order():
    words = [w for w, _ in make_trie().autocomplete("rosas")]
    assert words == ["rosas rojas", "rosas rosas"]


def test_autocomplete_respects_limit():
    assert len(make_trie().autocomplete("", limit=3)) == 3


def test_autocomplete_no_matches():
    assert make_trie().autocomplete("xyz") == []


def test_fuzzy_finds_typo():
    results = make_trie().fuzzy_search("rosaz rojas")
    assert results[0][0] == "rosas rojas"
    assert results[0][2] == 1


def test_fuzzy_exact_match_has_distance_zero():
    assert make_trie().fuzzy_search("girasol")[0][2] == 0


def test_fuzzy_rejects_words_too_far_away():
    assert make_trie().fuzzy_search("camion") == []
