"""Tests unitaires — qwen38_installer.registry.loader (ÉTAPE 5.2 §16-18, §25)."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import BaseModel
from qwen38_installer.core.errors import RegistryError
from qwen38_installer.registry.loader import (
    load_and_validate_entry,
    load_registry_directory,
    load_yaml_file,
)


class _Widget(BaseModel):
    """Modèle Pydantic minimal, uniquement pour les tests du loader générique."""

    widget_id: str
    count: int


# --- load_yaml_file --------------------------------------------------------


def test_load_yaml_file_valid(tmp_path: Path) -> None:
    p = tmp_path / "ok.yaml"
    p.write_text("widget_id: w1\ncount: 3\n", encoding="utf-8")
    assert load_yaml_file(p) == {"widget_id": "w1", "count": 3}


def test_load_yaml_file_missing_raises_registry_error(tmp_path: Path) -> None:
    with pytest.raises(RegistryError) as exc_info:
        load_yaml_file(tmp_path / "absent.yaml")
    assert exc_info.value.code == "REGISTRY_NOT_FOUND"


def test_load_yaml_file_malformed_yaml_raises_registry_error(tmp_path: Path) -> None:
    p = tmp_path / "bad.yaml"
    p.write_text("widget_id: [unclosed\n", encoding="utf-8")
    with pytest.raises(RegistryError) as exc_info:
        load_yaml_file(p)
    assert exc_info.value.code == "REGISTRY_INVALID"
    assert exc_info.value.cause is not None


def test_load_yaml_file_non_mapping_root_raises_registry_error(tmp_path: Path) -> None:
    p = tmp_path / "list.yaml"
    p.write_text("- 1\n- 2\n", encoding="utf-8")
    with pytest.raises(RegistryError) as exc_info:
        load_yaml_file(p)
    assert exc_info.value.code == "REGISTRY_INVALID"


# --- load_and_validate_entry ------------------------------------------------


def test_load_and_validate_entry_valid(tmp_path: Path) -> None:
    p = tmp_path / "ok.yaml"
    p.write_text("widget_id: w1\ncount: 3\n", encoding="utf-8")
    widget = load_and_validate_entry(p, _Widget)
    assert widget == _Widget(widget_id="w1", count=3)


def test_load_and_validate_entry_missing_required_field(tmp_path: Path) -> None:
    p = tmp_path / "missing.yaml"
    p.write_text("widget_id: w1\n", encoding="utf-8")
    with pytest.raises(RegistryError) as exc_info:
        load_and_validate_entry(p, _Widget)
    assert exc_info.value.code == "REGISTRY_SCHEMA_ERROR"
    assert exc_info.value.cause is not None


def test_load_and_validate_entry_wrong_type(tmp_path: Path) -> None:
    p = tmp_path / "wrong_type.yaml"
    p.write_text("widget_id: w1\ncount: not-an-int\n", encoding="utf-8")
    with pytest.raises(RegistryError) as exc_info:
        load_and_validate_entry(p, _Widget)
    assert exc_info.value.code == "REGISTRY_SCHEMA_ERROR"


# --- load_registry_directory -------------------------------------------------


def test_load_registry_directory_valid_entries(tmp_path: Path) -> None:
    (tmp_path / "a.yaml").write_text("widget_id: a\ncount: 1\n", encoding="utf-8")
    (tmp_path / "b.yaml").write_text("widget_id: b\ncount: 2\n", encoding="utf-8")
    entries = load_registry_directory(tmp_path, _Widget, id_field="widget_id")
    assert set(entries) == {"a", "b"}
    assert entries["a"].count == 1


def test_load_registry_directory_empty_directory_is_not_an_error(tmp_path: Path) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    entries = load_registry_directory(empty, _Widget, id_field="widget_id")
    assert entries == {}


def test_load_registry_directory_nonexistent_directory_raises_registry_error(
    tmp_path: Path,
) -> None:
    with pytest.raises(RegistryError) as exc_info:
        load_registry_directory(tmp_path / "does-not-exist", _Widget, id_field="widget_id")
    assert exc_info.value.code == "REGISTRY_SOURCE_INVALID"


def test_load_registry_directory_duplicate_id_raises_registry_error(tmp_path: Path) -> None:
    (tmp_path / "a.yaml").write_text("widget_id: dup\ncount: 1\n", encoding="utf-8")
    (tmp_path / "b.yaml").write_text("widget_id: dup\ncount: 2\n", encoding="utf-8")
    with pytest.raises(RegistryError) as exc_info:
        load_registry_directory(tmp_path, _Widget, id_field="widget_id")
    assert exc_info.value.code == "REGISTRY_DUPLICATE_ID"
    assert exc_info.value.context["id"] == "dup"


def test_load_registry_directory_never_lets_last_one_win(tmp_path: Path) -> None:
    """La règle « le dernier gagne » est explicitement interdite (ÉTAPE 5.2 §18) :
    un doublon doit toujours lever, jamais silencieusement écraser la première
    entrée."""
    (tmp_path / "a.yaml").write_text("widget_id: dup\ncount: 111\n", encoding="utf-8")
    (tmp_path / "b.yaml").write_text("widget_id: dup\ncount: 222\n", encoding="utf-8")
    with pytest.raises(RegistryError):
        load_registry_directory(tmp_path, _Widget, id_field="widget_id")


def test_load_registry_directory_deterministic_ordering(tmp_path: Path) -> None:
    """Le parcours des fichiers est trié : deux exécutions successives
    produisent le même résultat, indépendamment de l'ordre du système de
    fichiers (ÉTAPE 5.2 §17 : lookup déterministe)."""
    for name, wid in [("z.yaml", "z"), ("a.yaml", "a"), ("m.yaml", "m")]:
        (tmp_path / name).write_text(f"widget_id: {wid}\ncount: 1\n", encoding="utf-8")
    first = load_registry_directory(tmp_path, _Widget, id_field="widget_id")
    second = load_registry_directory(tmp_path, _Widget, id_field="widget_id")
    assert list(first) == list(second) == ["a", "m", "z"]
