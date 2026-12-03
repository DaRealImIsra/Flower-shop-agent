import pytest

from src.agent import loop


@pytest.fixture(autouse=True)
def no_real_gemini(monkeypatch):
    monkeypatch.setattr(loop, "_ask_gemini", lambda user_id, text: None)  # keyword mode only


def test_parse_flowers_keeps_only_catalog_flowers():
    text = '```json\n{"flowers": ["Rosas rojas", "orquidea", "girasoles"]}\n```'
    assert loop._parse_flowers(text) == ["rosas rojas", "girasol"]


def test_parse_flowers_ignores_garbage():
    assert loop._parse_flowers("no soy json") == []
    assert loop._parse_flowers('{"flowers": "rosas"}') == []


def test_parse_flowers_never_returns_foliage():
    assert loop._parse_flowers('{"flowers": ["eucalipto"]}') == []


def test_photo_without_vision_asks_for_a_description(monkeypatch):
    monkeypatch.setattr(loop, "_describe_photo", lambda image, mime: None)
    assert "presupuesto" in loop.handle_photo("p1", b"x")


def test_photo_then_budget_builds_that_flower(monkeypatch):
    monkeypatch.setattr(loop, "_describe_photo", lambda image, mime: ["girasol"])
    first = loop.handle_photo("p2", b"x")
    assert "girasol" in first and "presupuesto" in first
    second = loop.handle_message("p2", "300 pesos para mañana")
    assert "girasol" in second and "¿Confirmo" in second


def test_photo_caption_with_budget_goes_straight_to_a_quote(monkeypatch):
    monkeypatch.setattr(loop, "_describe_photo", lambda image, mime: ["rosas rojas"])
    reply = loop.handle_photo("p3", b"x", caption="algo así, de 500 para mañana en la tarde")
    assert "rosas rojas" in reply and "¿Confirmo" in reply
