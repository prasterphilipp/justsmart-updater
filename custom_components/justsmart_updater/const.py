from __future__ import annotations

from dataclasses import dataclass

DOMAIN = "justsmart_updater"

CONF_LICENSE_KEY = "license_key"
CONF_UPDATE_URL = "update_url"
CONF_CHANNEL = "channel"

DEFAULT_UPDATE_URL = "https://updates.justsmart.at"
DEFAULT_CHANNEL = "stable"

PRODUCT_CARDS = "justsmart-cards"
PRODUCT_BUILDING_MANAGER = "justsmart-building-manager"
PRODUCT_SKB_MAX = "skb-max"
PRODUCT_INNOVOLT_CARDS = "innovolt-cards"

PLATFORMS = ["update", "button", "sensor", "select"]

STORAGE_VERSION = 1
STORAGE_KEY = "justsmart_updater_data"
LOVELACE_RESOURCES_STORAGE_KEY = "lovelace_resources"

# Home Assistant exposes /config/www as /www in the File Editor/Samba UI and
# as /local in Lovelace. Internally integrations must write relative to
# hass.config.path(), otherwise an absolute /www directory is created inside
# the HA container and the file is not served by Home Assistant.
TARGET_DIR = "www/justsmart"
TARGET_FILE = "justsmart-cards.js"
BACKUP_DIR = "www/justsmart/backups"
BUILDING_MANAGER_DOMAIN = "justsmart_building_manager"
BUILDING_MANAGER_TARGET_DIR = "custom_components/justsmart_building_manager"
BUILDING_MANAGER_BACKUP_DIR = "justsmart/backups/building_manager"
LOVELACE_RESOURCE_BASE_URL = "/local/justsmart/justsmart-cards.js"
LOVELACE_RESOURCE_TYPE = "module"
LOVELACE_RESOURCE_ID = "justsmart_cards_updater"

ATTR_INSTALLED_SHA256 = "installed_sha256"
ATTR_AVAILABLE_SHA256 = "available_sha256"
ATTR_DOWNLOAD_URL = "download_url"
ATTR_LICENSE_CUSTOMER = "license_customer"
ATTR_LICENSE_STATUS = "license_status"
ATTR_LICENSE_EXPIRES_AT = "license_expires_at"
ATTR_RELEASED_AT = "released_at"
ATTR_RESOURCE_URL = "lovelace_resource_url"
ATTR_CACHE_HINT = "browser_cache_hint"


@dataclass(frozen=True, slots=True)
class IntegrationProduct:
    """A licensed custom integration the updater installs into custom_components/<domain>."""

    product: str  # product id on the update server
    domain: str  # integration domain = target directory name
    name: str  # entity name / notification text
    storage_prefix: str  # prefix of the keys in the updater storage
    unique_suffix: str  # unique_id suffix of the update entity
    icon: str
    required_files: tuple[str, ...]

    @property
    def target_dir(self) -> str:
        return f"custom_components/{self.domain}"

    @property
    def backup_dir(self) -> str:
        return f"justsmart/backups/{self.storage_prefix}"


@dataclass(frozen=True, slots=True)
class CardProduct:
    """A licensed Lovelace card bundle installed into www/<dir> with its own resource."""

    product: str  # product id on the update server
    name: str  # entity name / notification text
    storage_prefix: str  # prefix of the keys in the updater storage
    unique_suffix: str  # unique_id suffix of the update entity
    icon: str
    target_dir: str  # relative to the HA config dir, e.g. www/innovolt
    target_file: str
    resource_base_url: str  # /local/... URL without cache buster
    resource_id: str  # stable Lovelace resource id
    url_marker: str  # substring identifying this product's resource URLs

    @property
    def backup_dir(self) -> str:
        return f"{self.target_dir}/backups"


CARD_PRODUCTS: dict[str, CardProduct] = {
    PRODUCT_INNOVOLT_CARDS: CardProduct(
        product=PRODUCT_INNOVOLT_CARDS,
        name="Innovolt Cards",
        storage_prefix="innovolt_cards",
        unique_suffix="innovolt_cards_update",
        icon="mdi:palette-swatch-variant",
        target_dir="www/innovolt",
        target_file="innovolt-cards.js",
        resource_base_url="/local/innovolt/innovolt-cards.js",
        resource_id="innovolt_cards_updater",
        url_marker="/innovolt/innovolt-cards",
    ),
}

CARD_BACKUPS_TO_KEEP = 5


INTEGRATION_PRODUCTS: dict[str, IntegrationProduct] = {
    PRODUCT_BUILDING_MANAGER: IntegrationProduct(
        product=PRODUCT_BUILDING_MANAGER,
        domain=BUILDING_MANAGER_DOMAIN,
        name="Building Manager",
        storage_prefix="building_manager",
        unique_suffix="justsmart_building_manager_update",
        icon="mdi:office-building-cog",
        required_files=("__init__.py", "config_flow.py", "coordinator.py", "demand.py"),
    ),
    PRODUCT_SKB_MAX: IntegrationProduct(
        product=PRODUCT_SKB_MAX,
        domain="skb_max",
        name="SKB-MAX",
        storage_prefix="skb_max",
        unique_suffix="skb_max_update",
        icon="mdi:home-battery",
        required_files=("__init__.py", "config_flow.py", "coordinator.py", "hub.py", "registers.py"),
    ),
}
