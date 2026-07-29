from __future__ import annotations

import asyncio
import hashlib
import io
import json
import sys
import types
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def _install_homeassistant_stubs() -> None:
    modules = {
        "aiohttp": types.ModuleType("aiohttp"),
        "homeassistant": types.ModuleType("homeassistant"),
        "homeassistant.components": types.ModuleType("homeassistant.components"),
        "homeassistant.components.persistent_notification": types.ModuleType(
            "homeassistant.components.persistent_notification"
        ),
        "homeassistant.config_entries": types.ModuleType("homeassistant.config_entries"),
        "homeassistant.core": types.ModuleType("homeassistant.core"),
        "homeassistant.helpers": types.ModuleType("homeassistant.helpers"),
        "homeassistant.helpers.aiohttp_client": types.ModuleType("homeassistant.helpers.aiohttp_client"),
        "homeassistant.helpers.storage": types.ModuleType("homeassistant.helpers.storage"),
        "homeassistant.helpers.update_coordinator": types.ModuleType(
            "homeassistant.helpers.update_coordinator"
        ),
    }
    for name, module in modules.items():
        sys.modules.setdefault(name, module)

    setattr(sys.modules["aiohttp"], "ClientError", Exception)
    setattr(sys.modules["aiohttp"], "ClientResponseError", Exception)
    setattr(sys.modules["aiohttp"], "ClientSession", object)
    setattr(
        sys.modules["homeassistant.components"],
        "persistent_notification",
        sys.modules["homeassistant.components.persistent_notification"],
    )
    setattr(sys.modules["homeassistant.components.persistent_notification"], "async_create", lambda *a, **k: None)
    setattr(sys.modules["homeassistant.config_entries"], "ConfigEntry", object)
    setattr(sys.modules["homeassistant.core"], "HomeAssistant", object)
    setattr(sys.modules["homeassistant.helpers.aiohttp_client"], "async_get_clientsession", lambda hass: None)

    class Store:  # minimal constructor only; tests bypass real storage
        def __init__(self, *args, **kwargs):
            pass

    class DataUpdateCoordinator:
        def __init__(self, *args, **kwargs):
            pass

        def __class_getitem__(cls, item):
            return cls

    class UpdateFailed(Exception):
        pass

    setattr(sys.modules["homeassistant.helpers.storage"], "Store", Store)
    uc = sys.modules["homeassistant.helpers.update_coordinator"]
    setattr(uc, "DataUpdateCoordinator", DataUpdateCoordinator)
    setattr(uc, "UpdateFailed", UpdateFailed)


_install_homeassistant_stubs()

from custom_components.justsmart_updater.coordinator import JustSmartUpdaterCoordinator  # noqa: E402
from custom_components.justsmart_updater.api import (  # noqa: E402
    JustSmartLicenseInfo,
    JustSmartManifest,
    JustSmartUpdateClient,
    JustSmartUpdaterError,
)


class FakeResourceCollection:
    def __init__(self, items):
        self.items = list(items)
        self.updated = []
        self.created = []
        self.deleted = []

    async def async_get_info(self):
        return {"resources": len(self.items)}

    def async_items(self):
        return self.items

    async def async_update_item(self, item_id, payload):
        if "res_type" not in payload:
            raise ValueError("Home Assistant websocket schema requires res_type")
        self.updated.append((item_id, payload))
        for item in self.items:
            if item.get("id") == item_id:
                item.update({"url": payload["url"], "type": payload["res_type"]})
                return item
        raise KeyError(item_id)

    async def async_create_item(self, payload):
        if "res_type" not in payload:
            raise ValueError("Home Assistant websocket schema requires res_type")
        item = {"id": "new", "url": payload["url"], "type": payload["res_type"]}
        self.created.append(payload)
        self.items.append(item)
        return item

    async def async_delete_item(self, item_id):
        self.deleted.append(item_id)
        self.items = [item for item in self.items if item.get("id") != item_id]


def _coordinator_with_collection(collection):
    coord = JustSmartUpdaterCoordinator.__new__(JustSmartUpdaterCoordinator)
    coord.hass = types.SimpleNamespace(data={"lovelace": types.SimpleNamespace(resources=collection)})
    return coord


def test_finds_modern_lovelace_dataclass_resource_collection():
    collection = FakeResourceCollection([])
    coord = _coordinator_with_collection(collection)

    assert coord._find_lovelace_resource_collection() is collection


def test_updates_live_collection_items_not_resource_count_only():
    collection = FakeResourceCollection(
        [
            {"id": "justsmart-old", "url": "/local/justsmart/justsmart-cards.js?v=1.0.1", "type": "module"},
            {"id": "duplicate", "url": "https://cdn.example/justsmart-cards.js", "type": "module"},
            {"id": "other", "url": "/local/other-card.js", "type": "module"},
        ]
    )
    coord = _coordinator_with_collection(collection)

    ok = asyncio.run(coord._async_update_lovelace_resource_collection("/local/justsmart/justsmart-cards.js?v=1.0.25"))

    assert ok is True
    assert collection.updated == [("justsmart-old", {"url": "/local/justsmart/justsmart-cards.js?v=1.0.25", "res_type": "module"})]
    assert collection.deleted == ["duplicate"]
    assert [item["id"] for item in collection.items] == ["justsmart-old", "other"]
    assert collection.items[0]["url"] == "/local/justsmart/justsmart-cards.js?v=1.0.25"


def test_creates_resource_when_no_justsmart_entry_exists():
    collection = FakeResourceCollection([{"id": "other", "url": "/local/other-card.js", "type": "module"}])
    coord = _coordinator_with_collection(collection)

    ok = asyncio.run(coord._async_update_lovelace_resource_collection("/local/justsmart/justsmart-cards.js?v=1.0.25"))

    assert ok is True
    assert collection.created == [{"url": "/local/justsmart/justsmart-cards.js?v=1.0.25", "res_type": "module"}]


def _building_manager_zip(version="0.2.0", extra=None):
    payload = {
        "manifest.json": json.dumps({"domain": "justsmart_building_manager", "version": version}),
        "__init__.py": "",
        "config_flow.py": "",
        "coordinator.py": "",
        "demand.py": "",
    }
    payload.update(extra or {})
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        for name, content in payload.items():
            archive.writestr(name, content)
    return output.getvalue()


def _building_manager_manifest(content):
    return JustSmartManifest(
        product="justsmart-building-manager",
        channel="stable",
        latest_version="0.2.0",
        file_name="justsmart-building-manager-v0.2.0.zip",
        download_url="https://updates.example/download.zip",
        sha256=hashlib.sha256(content).hexdigest(),
        size=len(content),
        released_at=None,
        min_ha_version=None,
        changelog=[],
        license=JustSmartLicenseInfo(None, "active", None, None, {}),
        raw={},
    )


def test_extracts_valid_building_manager_package(tmp_path):
    coord = JustSmartUpdaterCoordinator.__new__(JustSmartUpdaterCoordinator)
    content = _building_manager_zip(extra={"translations/de.json": "{}"})
    destination = tmp_path / "staging"
    destination.mkdir()

    coord._extract_building_manager_zip(content, destination, "0.2.0")

    assert (destination / "manifest.json").is_file()
    assert (destination / "translations/de.json").is_file()


def test_rejects_path_traversal_in_building_manager_package(tmp_path):
    coord = JustSmartUpdaterCoordinator.__new__(JustSmartUpdaterCoordinator)
    content = _building_manager_zip(extra={"../outside.py": "unsafe"})
    destination = tmp_path / "staging"
    destination.mkdir()

    try:
        coord._extract_building_manager_zip(content, destination, "0.2.0")
    except JustSmartUpdaterError as err:
        assert "Unsicherer Dateipfad" in str(err)
    else:
        raise AssertionError("path traversal package accepted")
    assert not (tmp_path / "outside.py").exists()


def test_installs_building_manager_atomically_and_keeps_backup(tmp_path):
    coord = JustSmartUpdaterCoordinator.__new__(JustSmartUpdaterCoordinator)
    config = types.SimpleNamespace(path=lambda *parts: str(tmp_path.joinpath(*parts)))
    coord.hass = types.SimpleNamespace(config=config)
    coord.storage = {"building_manager_installed_version": "0.1.0"}
    target = tmp_path / "custom_components/justsmart_building_manager"
    target.mkdir(parents=True)
    (target / "old.py").write_text("old")
    content = _building_manager_zip()
    manifest = _building_manager_manifest(content)

    backup = coord._write_building_manager_release(content, manifest, manifest.sha256)

    assert (target / "manifest.json").is_file()
    assert not (target / "old.py").exists()
    assert backup is not None and (backup / "old.py").read_text() == "old"


def test_detects_manually_installed_building_manager_version(tmp_path):
    coord = JustSmartUpdaterCoordinator.__new__(JustSmartUpdaterCoordinator)
    config = types.SimpleNamespace(path=lambda *parts: str(tmp_path.joinpath(*parts)))
    coord.hass = types.SimpleNamespace(config=config)
    target = tmp_path / "custom_components/justsmart_building_manager"
    target.mkdir(parents=True)
    (target / "manifest.json").write_text(
        json.dumps({"domain": "justsmart_building_manager", "version": "0.2.0"})
    )

    assert coord._read_building_manager_version() == "0.2.0"


def test_rejects_invalid_python_in_building_manager_package(tmp_path):
    coord = JustSmartUpdaterCoordinator.__new__(JustSmartUpdaterCoordinator)
    content = _building_manager_zip(extra={"broken.py": "def broken("})
    destination = tmp_path / "staging"
    destination.mkdir()

    try:
        coord._extract_building_manager_zip(content, destination, "0.2.0")
    except JustSmartUpdaterError as err:
        assert "Python-Datei" in str(err)
    else:
        raise AssertionError("invalid Python package accepted")


def test_rejects_cross_origin_download_url():
    client = JustSmartUpdateClient(
        None,
        {"license_key": "test", "update_url": "https://updates.justsmart.at"},
    )

    try:
        client._validate_download_url("https://evil.example/package.zip")
    except JustSmartUpdaterError as err:
        assert "konfigurierten Update-Server" in str(err)
    else:
        raise AssertionError("cross-origin download accepted")


def test_rejects_insecure_non_loopback_update_server():
    try:
        JustSmartUpdateClient(
            None,
            {"license_key": "test", "update_url": "http://updates.example"},
        )
    except JustSmartUpdaterError as err:
        assert "HTTPS" in str(err)
    else:
        raise AssertionError("insecure update server accepted")
