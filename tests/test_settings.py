import tomllib
from datetime import datetime
from pathlib import Path

import pytest

from src.config.env import Config
from src.config.keys import is_known, read_hashes
from src.languages import LANGUAGES, closest
from src.services.spike import Spike
from src.services.writer import about_spikes
from tests.conftest import hashed


def test_the_version_is_the_same_in_both_places():
    project = tomllib.loads(Path("pyproject.toml").read_text())["project"]
    assert project["version"] == Config.VERSION


def test_a_key_in_the_place_of_its_hash_isnt_shown(monkeypatch):
    monkeypatch.setenv("SIGNUP_KEYS_SHA256", "the-real-key")
    with pytest.raises(ValueError, match="SIGNUP_KEYS_SHA256") as error:
        read_hashes("SIGNUP_KEYS_SHA256")
    assert "the-real-key" not in str(error.value)


def test_two_keys_work_while_one_is_being_changed(monkeypatch):
    monkeypatch.setenv("SIGNUP_KEYS_SHA256", f"{hashed('old')}, {hashed('new')}")
    hashes = read_hashes("SIGNUP_KEYS_SHA256")
    assert [is_known(hashes, key) for key in ("old", "new", "")] == [True, True, False]


def paths(words, before=()):
    for key, value in words.items():
        if isinstance(value, dict):
            yield from paths(value, (*before, key))
        else:
            assert value.strip()
            yield (*before, key)


def test_the_languages_have_the_same_texts():
    assert set(LANGUAGES) == {"en", "pt-BR", "es"}
    for words in LANGUAGES.values():
        assert set(paths(words)) == set(paths(LANGUAGES["en"]))


@pytest.mark.parametrize("language", ["en", "pt-BR", "es"])
def test_every_language_can_write(monkeypatch, language):
    monkeypatch.setattr(Config, "LANGUAGE", language)
    found = [
        Spike("traffic", "api", 900, 0, 100.0),
        Spike("errors", "web", 100, 30, None, (("/x (500)", 30),)),
    ]
    report = about_spikes(found, datetime(2026, 12, 25, 10))
    assert closest(language) == report.language
    # At 7 in the morning in Bahia
    assert "07:00" in report.text
    texts = [report.subject, report.title, report.text, *map(str, report.parts)]
    assert not any("{projects}" in text or "{time}" in text for text in texts)
