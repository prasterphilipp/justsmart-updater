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


def _skb_zip(version="1.1.0", extra=None, drop=()):
    payload = {
        "manifest.json": json.dumps({"domain": "skb_max", "version": version}),
        "__init__.py": "",
        "config_flow.py": "",
        "coordinator.py": "",
        "hub.py": "",
        "registers.py": "",
        "translations/de.json": "{}",
    }
    payload.update(extra or {})
    for name in drop:
        payload.pop(name)
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        for name, content in payload.items():
            archive.writestr(name, content)
    return output.getvalue()


def _skb_manifest(content, version="1.1.0"):
    return JustSmartManifest(
        product="skb-max",
        channel="stable",
        latest_version=version,
        file_name=f"skb-max-v{version}.zip",
        download_url="https://updates.example/api/download/skb-max/skb-max.zip",
        sha256=hashlib.sha256(content).hexdigest(),
        size=len(content),
        released_at=None,
        min_ha_version=None,
        changelog=[],
        license=JustSmartLicenseInfo(None, "active", None, None, {}),
        raw={},
    )


def _coord_with_config(tmp_path, storage=None):
    coord = JustSmartUpdaterCoordinator.__new__(JustSmartUpdaterCoordinator)
    config = types.SimpleNamespace(path=lambda *parts: str(tmp_path.joinpath(*parts)))
    coord.hass = types.SimpleNamespace(config=config)
    coord.storage = storage if storage is not None else {}
    coord.integration_manifests = {}
    return coord


def test_installs_skb_max_into_its_own_directory(tmp_path):
    coord = _coord_with_config(tmp_path, {"building_manager_installed_version": "0.5.1"})
    content = _skb_zip()
    manifest = _skb_manifest(content)

    backup = coord._write_integration_release("skb-max", content, manifest, manifest.sha256)

    target = tmp_path / "custom_components/skb_max"
    assert backup is None
    assert json.loads((target / "manifest.json").read_text())["domain"] == "skb_max"
    assert (target / "translations/de.json").is_file()
    assert not (tmp_path / "custom_components/justsmart_building_manager").exists()
    assert coord.integration_target_path("skb-max") == str(target)
    assert coord._read_integration_version("skb-max") == "1.1.0"
    # the Building Manager keys are untouched
    assert coord.building_manager_installed_version == "0.5.1"
    assert coord.integration_installed_version("skb-max") is None


def test_skb_max_update_keeps_backup(tmp_path):
    coord = _coord_with_config(tmp_path, {"skb_max_installed_version": "1.0.0"})
    target = tmp_path / "custom_components/skb_max"
    target.mkdir(parents=True)
    (target / "old.py").write_text("old")
    content = _skb_zip()
    manifest = _skb_manifest(content)

    backup = coord._write_integration_release("skb-max", content, manifest, manifest.sha256)

    assert backup is not None and backup.parent == tmp_path / "justsmart/backups/skb_max"
    assert backup.name.startswith("skb-max-1.0.0-")
    assert (backup / "old.py").read_text() == "old" and not (target / "old.py").exists()


def test_rejects_wrong_domain_and_incomplete_skb_package(tmp_path):
    coord = _coord_with_config(tmp_path)
    cases = (
        (_skb_zip(extra={"manifest.json": json.dumps({"domain": "justsmart_building_manager", "version": "1.1.0"})}), "passt nicht"),
        (_skb_zip(drop=("hub.py",)), "unvollständig: hub.py"),
        (_building_manager_zip(version="1.1.0"), "passt nicht"),
    )
    for index, (content, message) in enumerate(cases):
        destination = tmp_path / f"staging{index}"
        destination.mkdir()
        try:
            coord._extract_integration_zip("skb-max", content, destination, "1.1.0")
        except JustSmartUpdaterError as err:
            assert message in str(err), err
        else:
            raise AssertionError(f"case {index} accepted")


def test_building_manager_compat_properties_use_generic_storage(tmp_path):
    coord = _coord_with_config(tmp_path, {"building_manager_installed_version": "0.5.1", "building_manager_installed_sha256": "abc"})
    coord.building_manager_manifest = "manifest"
    assert coord.integration_manifest("justsmart-building-manager") == "manifest"
    assert coord.building_manager_installed_sha256 == "abc"
    assert coord.building_manager_target_path.endswith("custom_components/justsmart_building_manager")


def test_innovolt_resource_matcher_never_touches_justsmart_resource():
    from custom_components.justsmart_updater.const import CARD_PRODUCTS

    collection = FakeResourceCollection(
        [
            {"id": "js", "url": "/local/justsmart/justsmart-cards.js?v=3.0.9", "type": "module"},
            {"id": "iv-old", "url": "/local/innovolt/innovolt-cards.js?v=0.9.0", "type": "module"},
            {"id": "iv-dup", "url": "/local/innovolt/innovolt-cards.js?v=0.8.0", "type": "module"},
        ]
    )
    coord = _coordinator_with_collection(collection)
    matcher = coord._card_product_matcher(CARD_PRODUCTS["innovolt-cards"])
    url = coord._product_resource_url("/local/innovolt/innovolt-cards.js", "1.0.0")

    ok = asyncio.run(coord._async_update_lovelace_resource_collection(url, matcher))

    assert ok is True and url == "/local/innovolt/innovolt-cards.js?v=1.0.0"
    assert collection.updated == [("iv-old", {"url": url, "res_type": "module"})]
    assert collection.deleted == ["iv-dup"]
    assert collection.items[0]["url"] == "/local/justsmart/justsmart-cards.js?v=3.0.9"
    # and the JustSmart matcher must not claim Innovolt resources
    assert not coord._is_justsmart_lovelace_resource({"id": "x", "url": url})


def test_innovolt_resource_created_when_missing():
    from custom_components.justsmart_updater.const import CARD_PRODUCTS

    collection = FakeResourceCollection([{"id": "js", "url": "/local/justsmart/justsmart-cards.js?v=3.0.9", "type": "module"}])
    coord = _coordinator_with_collection(collection)
    matcher = coord._card_product_matcher(CARD_PRODUCTS["innovolt-cards"])

    assert asyncio.run(coord._async_update_lovelace_resource_collection("/local/innovolt/innovolt-cards.js?v=1.0.0", matcher))
    assert collection.created == [{"url": "/local/innovolt/innovolt-cards.js?v=1.0.0", "res_type": "module"}]
    assert collection.updated == [] and collection.deleted == []


def test_innovolt_bundle_written_atomically_with_rotating_backups(tmp_path):
    coord = _coord_with_config(tmp_path, {"innovolt_cards_installed_version": "1.0.0"})
    target = tmp_path / "www/innovolt/innovolt-cards.js"
    target.parent.mkdir(parents=True)
    target.write_text("old")
    content = b"console.log('innovolt');"
    digest = hashlib.sha256(content).hexdigest()

    backup = coord._write_card_product_release("innovolt-cards", content, digest)

    assert target.read_bytes() == content
    assert backup is not None and backup.parent == tmp_path / "www/innovolt/backups"
    assert backup.name.startswith("innovolt-cards-1.0.0-") and backup.read_text() == "old"
    try:
        coord._write_card_product_release("innovolt-cards", content, "0" * 64)
    except JustSmartUpdaterError:
        pass
    else:
        raise AssertionError("wrong digest accepted")
    assert target.read_bytes() == content and not target.with_suffix(".js.tmp").exists()
