from src.dsa.bouquet import build_bouquet
from src.dsa.catalog import sample_catalog


# --- catalog ---------------------------------------------------------------

def test_find_exact_name():
    assert sample_catalog().find("girasol").id == 3


def test_find_by_prefix():
    assert sample_catalog().find("rosas").name == "rosas rojas"


def test_find_with_typo():
    assert sample_catalog().find("rosaz rojas").id == 1


def test_find_unknown_returns_none():
    assert sample_catalog().find("camion") is None


def test_reduce_stock():
    catalog = sample_catalog()
    assert catalog.reduce_stock(6, 5) is True
    assert catalog.get(6).stock == 10


def test_reduce_stock_more_than_available():
    catalog = sample_catalog()
    assert catalog.reduce_stock(6, 999) is False
    assert catalog.get(6).stock == 15


# --- bouquet ---------------------------------------------------------------

def test_bouquet_never_exceeds_budget():
    for budget in (100, 250, 500, 1000):
        bouquet = build_bouquet(sample_catalog(), budget, "rosas rojas")
        assert bouquet is not None
        assert bouquet.total <= budget


def test_bouquet_uses_requested_flower():
    bouquet = build_bouquet(sample_catalog(), 500, "rosas rojas")
    main, qty = bouquet.items[0]
    assert main.name == "rosas rojas"
    assert qty == 19  # (500 - 15 foliage) // 25


def test_bouquet_respects_stock():
    catalog = sample_catalog()
    catalog.get(1).stock = 5
    main, qty = build_bouquet(catalog, 500, "rosas rojas").items[0]
    assert qty == 5


def test_bouquet_budget_too_small():
    assert build_bouquet(sample_catalog(), 40, "rosas rojas") is None


def test_bouquet_unknown_flower():
    assert build_bouquet(sample_catalog(), 500, "camion") is None


def test_bouquet_without_preference_still_works():
    assert build_bouquet(sample_catalog(), 600) is not None
