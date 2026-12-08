from __future__ import annotations

from homeassistant.components.update import UpdateEntity, UpdateEntityFeature
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    ATTR_AVAILABLE_SHA256,
    ATTR_CACHE_HINT,
    ATTR_DOWNLOAD_URL,
    ATTR_INSTALLED_SHA256,
    ATTR_LICENSE_CUSTOMER,
    ATTR_LICENSE_EXPIRES_AT,
    ATTR_LICENSE_STATUS,
    ATTR_RELEASED_AT,
    ATTR_RESOURCE_URL,
    CARD_PRODUCTS,
    DOMAIN,
    INTEGRATION_PRODUCTS,
)
from .coordinator import JustSmartUpdaterCoordinator


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: JustSmartUpdaterCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([JustSmartCardsUpdateEntity(coordinator, entry)])

    added: set[str] = set()

    @callback
    def _add_licensed_integrations() -> None:
        """Add an update entity for every licensed integration, also when it is licensed later."""
        new = [
            product
            for product in INTEGRATION_PRODUCTS
            if product not in added and coordinator.integration_manifest(product) is not None
        ]
        if not new:
            return
        added.update(new)
        async_add_entities(JustSmartIntegrationUpdateEntity(coordinator, entry, product) for product in new)

    _add_licensed_integrations()
    entry.async_on_unload(coordinator.async_add_listener(_add_licensed_integrations))

    added_cards: set[str] = set()

    @callback
    def _add_licensed_card_products() -> None:
        """Add an update entity for every licensed additional card bundle."""
        new = [
            product
            for product in CARD_PRODUCTS
            if product not in added_cards and coordinator.card_manifest(product) is not None
        ]
        if not new:
            return
        added_cards.update(new)
        async_add_entities(JustSmartCardProductUpdateEntity(coordinator, entry, product) for product in new)

    _add_licensed_card_products()
    entry.async_on_unload(coordinator.async_add_listener(_add_licensed_card_products))


class JustSmartCardsUpdateEntity(CoordinatorEntity[JustSmartUpdaterCoordinator], UpdateEntity):
    """Update entity for JustSmart Cards."""

    _attr_has_entity_name = True
    _attr_name = "Cards"
    _attr_supported_features = UpdateEntityFeature.INSTALL

    def __init__(self, coordinator: JustSmartUpdaterCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_justsmart_cards_update"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": "JustSmart Updater",
            "manufacturer": "JustSmart",
        }

    @property
    def available(self) -> bool:
        return self.coordinator.last_update_success and self.coordinator.data is not None

    @property
    def installed_version(self) -> str | None:
        return self.coordinator.installed_version or "not_installed"

    @property
    def latest_version(self) -> str | None:
        return self.coordinator.data.latest_version if self.coordinator.data else None

    @property
    def release_summary(self) -> str | None:
        if not self.coordinator.data or not self.coordinator.data.changelog:
            return None
        return "\n".join(f"- {item}" for item in self.coordinator.data.changelog)

    @property
    def release_notes(self) -> str | None:
        return self.release_summary

    @property
    def extra_state_attributes(self) -> dict[str, str | int | list[dict] | None]:
        manifest = self.coordinator.data
        attrs: dict[str, str | int | list[dict] | None] = {
            ATTR_INSTALLED_SHA256: self.coordinator.installed_sha256,
            "target_path": self.coordinator.target_path,
            "last_install_result": self.coordinator.last_install_result,
            ATTR_RESOURCE_URL: self.coordinator.resource_url,
            ATTR_CACHE_HINT: self.coordinator.cache_hint,
            "rollback_backups": self.coordinator.backups,
        }
        if manifest:
            attrs.update(
                {
                    ATTR_AVAILABLE_SHA256: manifest.sha256,
                    ATTR_DOWNLOAD_URL: manifest.download_url,
                    ATTR_LICENSE_CUSTOMER: manifest.license.customer,
                    ATTR_LICENSE_STATUS: manifest.license.status,
                    ATTR_LICENSE_EXPIRES_AT: manifest.license.expires_at,
                    ATTR_RELEASED_AT: manifest.released_at,
                    "file_name": manifest.file_name,
                    "size": manifest.size,
                    "channel": manifest.channel,
                    "changelog": "\n".join(manifest.changelog),
                }
            )
        return attrs

    async def async_update(self) -> None:
        await self.coordinator.async_request_refresh()

    async def async_install(self, version: str | None = None, backup: bool = False, **kwargs) -> None:
        await self.coordinator.async_install_update()


class JustSmartIntegrationUpdateEntity(CoordinatorEntity[JustSmartUpdaterCoordinator], UpdateEntity):
    """Licensed update entity for an integration (Building Manager, SKB-MAX, ...)."""

    _attr_has_entity_name = True
    _attr_supported_features = UpdateEntityFeature.INSTALL

    def __init__(self, coordinator: JustSmartUpdaterCoordinator, entry: ConfigEntry, product: str) -> None:
        super().__init__(coordinator)
        spec = INTEGRATION_PRODUCTS[product]
        self._product = product
        self._attr_name = spec.name
        self._attr_icon = spec.icon
        self._attr_unique_id = f"{entry.entry_id}_{spec.unique_suffix}"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": "JustSmart Updater",
            "manufacturer": "JustSmart",
        }

    @property
    def _manifest(self):
        return self.coordinator.integration_manifest(self._product)

    @property
    def available(self) -> bool:
        return self.coordinator.last_update_success and self._manifest is not None

    @property
    def installed_version(self) -> str:
        return self.coordinator.integration_installed_version(self._product) or "not_installed"

    @property
    def latest_version(self) -> str | None:
        manifest = self._manifest
        return manifest.latest_version if manifest else None

    @property
    def release_summary(self) -> str | None:
        manifest = self._manifest
        return "\n".join(f"- {item}" for item in manifest.changelog) if manifest else None

    @property
    def release_notes(self) -> str | None:
        return self.release_summary

    @property
    def extra_state_attributes(self) -> dict[str, str | int | None]:
        manifest = self._manifest
        return {
            ATTR_INSTALLED_SHA256: self.coordinator.integration_installed_sha256(self._product),
            "target_path": self.coordinator.integration_target_path(self._product),
            ATTR_AVAILABLE_SHA256: manifest.sha256 if manifest else None,
            ATTR_DOWNLOAD_URL: manifest.download_url if manifest else None,
            ATTR_RELEASED_AT: manifest.released_at if manifest else None,
            "file_name": manifest.file_name if manifest else None,
            "size": manifest.size if manifest else None,
            "restart_required_after_install": True,
        }

    async def async_install(self, version: str | None = None, backup: bool = False, **kwargs) -> None:
        await self.coordinator.async_install_integration(self._product)


class JustSmartCardProductUpdateEntity(CoordinatorEntity[JustSmartUpdaterCoordinator], UpdateEntity):
    """Licensed update entity for an additional card bundle (Innovolt Cards, ...)."""

    _attr_has_entity_name = True
    _attr_supported_features = UpdateEntityFeature.INSTALL

    def __init__(self, coordinator: JustSmartUpdaterCoordinator, entry: ConfigEntry, product: str) -> None:
        super().__init__(coordinator)
        spec = CARD_PRODUCTS[product]
        self._product = product
        self._attr_name = spec.name
        self._attr_icon = spec.icon
        self._attr_unique_id = f"{entry.entry_id}_{spec.unique_suffix}"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": "JustSmart Updater",
            "manufacturer": "JustSmart",
        }

    @property
    def _manifest(self):
        return self.coordinator.card_manifest(self._product)

    @property
    def available(self) -> bool:
        return self.coordinator.last_update_success and self._manifest is not None

    @property
    def installed_version(self) -> str:
        return self.coordinator.card_installed_version(self._product) or "not_installed"

    @property
    def latest_version(self) -> str | None:
        manifest = self._manifest
        return manifest.latest_version if manifest else None

    @property
    def release_summary(self) -> str | None:
        manifest = self._manifest
        return "\n".join(f"- {item}" for item in manifest.changelog) if manifest else None

    @property
    def release_notes(self) -> str | None:
        return self.release_summary

    @property
    def extra_state_attributes(self) -> dict[str, str | int | None]:
        manifest = self._manifest
        return {
            ATTR_INSTALLED_SHA256: self.coordinator.card_installed_sha256(self._product),
            "target_path": self.coordinator.card_target_path(self._product),
            ATTR_RESOURCE_URL: self.coordinator.card_resource_url(self._product),
            ATTR_AVAILABLE_SHA256: manifest.sha256 if manifest else None,
            ATTR_DOWNLOAD_URL: manifest.download_url if manifest else None,
            ATTR_RELEASED_AT: manifest.released_at if manifest else None,
            "file_name": manifest.file_name if manifest else None,
            "size": manifest.size if manifest else None,
        }

    async def async_install(self, version: str | None = None, backup: bool = False, **kwargs) -> None:
        await self.coordinator.async_install_card_product(self._product)


# Backwards compatible name
JustSmartBuildingManagerUpdateEntity = JustSmartIntegrationUpdateEntity
