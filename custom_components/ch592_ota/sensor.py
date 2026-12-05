"""Sensors exposing firmware version and OTA progress."""

from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import Ch592OtaCoordinator
from .entity import build_device_info


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: Ch592OtaCoordinator = entry.runtime_data
    async_add_entities(
        [
            Ch592TemperatureSensor(coordinator, entry),
            Ch592HumiditySensor(coordinator, entry),
            Ch592BatterySensor(coordinator, entry),
            Ch592FirmwareVersionSensor(coordinator, entry),
            Ch592OtaStatusSensor(coordinator, entry),
            Ch592OtaProgressSensor(coordinator, entry),
        ]
    )


class Ch592OtaEntity(SensorEntity):
    """Common base for entities backed by the coordinator."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(
        self, coordinator: Ch592OtaCoordinator, entry: ConfigEntry
    ) -> None:
        self.coordinator = coordinator
        self._entry = entry
        self._address = coordinator.address

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            self.coordinator.async_add_listener(self.async_write_ha_state)
        )

    @property
    def device_info(self):
        return build_device_info(self.coordinator)

    @property
    def available(self) -> bool:
        return True


class Ch592FirmwareVersionSensor(Ch592OtaEntity):
    """Firmware version reported in BTHome text object 0x53."""

    _attr_translation_key = "firmware_version"
    _attr_entity_registry_enabled_default = False
    _attr_icon = "mdi:chip"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{self._address}_firmware_version"

    @property
    def native_value(self) -> str | None:
        value = self.coordinator.data.get("firmware_version")
        return str(value) if value else None

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        last_seen = self.coordinator.last_seen
        return {
            "address": self._address,
            "ota_mode": self.coordinator.data.get("ota_mode"),
            "last_seen": last_seen.isoformat() if last_seen else None,
        }


class Ch592OtaStatusSensor(Ch592OtaEntity):
    """Current OTA state: idle, uploading, verifying, success, failed..."""

    _attr_translation_key = "ota_status"
    _attr_icon = "mdi:update"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{self._address}_ota_status"

    @property
    def native_value(self) -> str:
        return str(self.coordinator.data.get("status", "idle"))

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        return {
            "phase": self.coordinator.data.get("phase"),
            "error": self.coordinator.data.get("error"),
            "ota_mode": self.coordinator.data.get("ota_mode"),
            # Supply voltage measured by the device in OTA mode (firmware >= 1.3.0).
            "vdd_mv": self.coordinator.data.get("vdd"),
            # Lowest value seen during the upload (fresh coin cell sags under load).
            "vdd_min_mv": self.coordinator.data.get("vdd_min"),
            "device_protocol": self.coordinator.data.get("protocol"),
            "mtu": self.coordinator.data.get("mtu"),
            "chunk": self.coordinator.data.get("chunk"),
            "verify_chunk": self.coordinator.data.get("verify_chunk"),
            "duration_s": self.coordinator.data.get("duration_s"),
            "message": self.coordinator.data.get("auto_note"),
            "wake_attempts": self.coordinator.data.get("wake_attempts"),
            "wake_elapsed_s": self.coordinator.data.get("wake_elapsed_s"),
            "wake_last_error": self.coordinator.data.get("wake_last_error"),
            "gas_pending": self.coordinator.data.get("gas_pending"),
            "gas_result": self.coordinator.data.get("gas_result"),
            "device_threshold": self.coordinator.data.get("threshold"),
            "threshold_pending": self.coordinator.data.get("threshold_pending"),
            "threshold_result": self.coordinator.data.get("threshold_result"),
        }


class Ch592OtaProgressSensor(Ch592OtaEntity):
    """Upload progress in percent."""

    _attr_translation_key = "ota_progress"
    _attr_icon = "mdi:progress-upload"
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{self._address}_ota_progress"

    @property
    def native_value(self) -> int:
        return int(self.coordinator.data.get("progress", 0))

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        return {
            "uploaded": self.coordinator.data.get("uploaded"),
            "total": self.coordinator.data.get("total"),
        }


class Ch592TemperatureSensor(Ch592OtaEntity):
    """Temperature from BTHome object 0x02 (0.01 degC resolution)."""

    _attr_translation_key = "temperature"
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 2
    _attr_icon = "mdi:thermometer"

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{self._address}_temperature"

    @property
    def available(self) -> bool:
        return self.coordinator.data.get("temperature") is not None

    @property
    def native_value(self) -> float | None:
        value = self.coordinator.data.get("temperature")
        return float(value) if value is not None else None


class Ch592HumiditySensor(Ch592OtaEntity):
    """Humidity from BTHome object 0x03 (0.01 % resolution)."""

    _attr_translation_key = "humidity"
    _attr_device_class = SensorDeviceClass.HUMIDITY
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 2
    _attr_icon = "mdi:water-percent"

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{self._address}_humidity"

    @property
    def available(self) -> bool:
        return self.coordinator.data.get("humidity") is not None

    @property
    def native_value(self) -> float | None:
        value = self.coordinator.data.get("humidity")
        return float(value) if value is not None else None


class Ch592BatterySensor(Ch592OtaEntity):
    """Battery percentage from BTHome object 0x01."""

    _attr_translation_key = "battery"
    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0
    _attr_icon = "mdi:battery"

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{self._address}_battery"

    @property
    def available(self) -> bool:
        return self.coordinator.data.get("battery") is not None

    @property
    def native_value(self) -> int | None:
        value = self.coordinator.data.get("battery")
        return int(value) if value is not None else None
