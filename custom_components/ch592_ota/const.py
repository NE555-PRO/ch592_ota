"""Constants for the CH592 OTA integration."""

from __future__ import annotations

DOMAIN = "ch592_ota"

CONF_FIRMWARE = "firmware"
CONF_VERSION = "version"
CONF_CHUNK = "chunk"
CONF_MANIFEST = "manifest_url"
CONF_AUTO_INSTALL = "auto_install_on_ota_mode"

# Clicking Update verifies the image before requesting OTA entry. Firmware
# 1.4.7+ accepts a wake request; older firmware still requires the B button.
# 2026-12-03 fork: default OFF. Upstream default ON would auto-flash the gas
# meter firmware on OTA-mode entry; we flash manually via the Update button or
# the ch592_ota.flash service.
DEFAULT_AUTO_INSTALL = False

DEFAULT_DEVICE_NAME = "CH592"
DEFAULT_FIRMWARE = "www/firmware/ch592_ota.bin"

# Firmware repository published by tools/publish_firmware.py.
# Keep this list extensible so a future mirror can be added without changing
# the coordinator.
# 2026-12-03 fork: do NOT point at the gas-meter firmware manifest. Placeholder
# for our own temp/hum firmware repo (publish a manifest.json there to enable
# the 30-min auto-update polling; until then updates are manual via the flash
# service). Missing URL fails gracefully: coordinator logs 没有可用的固件清单.
DEFAULT_MANIFEST_URLS = (
    "https://raw.githubusercontent.com/NE555-PRO/ch592-temp-hum-ota/main/firmware/manifest.json",
)
DEFAULT_MANIFEST_URL = DEFAULT_MANIFEST_URLS[0]
MANIFEST_UPDATE_INTERVAL_MINUTES = 30

SERVICE_FLASH = "flash"
SERVICE_ABORT = "abort"
SERVICE_SET_GAS = "set_gas"
SERVICE_CANCEL_GAS = "cancel_gas"
SERVICE_SET_THRESHOLD = "set_threshold"
SERVICE_CANCEL_THRESHOLD = "cancel_threshold"
# Development helper: re-import the integration from disk without a HA restart.
SERVICE_RELOAD_CODE = "reload_code"

BTHOME_SERVICE_DATA_UUID = "0000fcd2-0000-1000-8000-00805f9b34fb"
OTA_SERVICE_UUID = "0000fee0-0000-1000-8000-00805f9b34fb"
OTA_CHAR_UUID = "0000fee1-0000-1000-8000-00805f9b34fb"
REMOTE_WAKE_CHAR_UUID = "0000fee3-0000-1000-8000-00805f9b34fb"
REMOTE_WAKE_REQUEST = bytes((0x88, 0x04, 0x47, 0x41, 0x53, 0x21))
REMOTE_WAKE_WAIT_SECONDS = 240

# WCH backup-OTA memory map (see OTA_Image/README.md).
IMAGE_A_START = 0x1000
IMAGE_SIZE = 216 * 1024
FLASH_BLOCK_SIZE = 4096
OTA_IMAGE_MAGIC = 0x35415347

CMD_IAP_PROM = 0x80
CMD_IAP_ERASE = 0x81
CMD_IAP_VERIFY = 0x82
CMD_IAP_END = 0x83
CMD_IAP_INFO = 0x84
CMD_IAP_CRC32 = 0x85
CMD_IAP_ASYNC_CRC = 0x89
ASYNC_CRC_TIMEOUT = 15
CMD_IAP_SET_GAS = 0x86
CMD_IAP_SET_THRESHOLD = 0x87

# Config-write protocol: payloads carry a fixed magic so a stray packet can
# never rewrite the billing counter or the detector threshold.
CONFIG_MAGIC = 0x5AA5
GAS_SET_MAGIC = CONFIG_MAGIC
GAS_MAX_UNITS = 100_000_000  # firmware rolls over at 100 000 m³
GAS_SET_PENDING_SECONDS = 15 * 60

# Pulse threshold written over the OTA channel (firmware >= 1.4.1). The default
# matches the firmware's compiled-in value; lower is more sensitive but counts
# noise, higher misses pulses.
THRESHOLD_DEFAULT = 100
THRESHOLD_MIN = 20
THRESHOLD_MAX = 2000

OTA_STATUS_OK = 0x00
OTA_STATUS_UNKNOWN_CMD = 0xFE
OTA_STATUS_BAD_ADDRESS = 0xFF

# Practical limits.
DEFAULT_CHUNK = 64
MIN_CHUNK = 16
# PROGRAM accepts unacknowledged writes; the status is read once per window.
# Protocol 6 uses 128-byte batches; unknown protocols retain 64-byte compares.
PROGRAM_STATUS_WINDOW = 32
VERIFY_CHUNK_MAX = 64
VERIFY_STATUS_WINDOW = 16
# Re-read the device INFO (which carries the supply voltage) every N status
# windows while uploading, so the voltage trace is visible during the transfer.
VDD_SAMPLE_WINDOWS = 8
# Largest PROGRAM payload the device can take once it reports page splitting
# (firmware >= 1.2.9); a single-command length field is one byte.
# Capped at 128 on purpose: the ESPHome proxy turns writes above that into
# prepare/execute long writes (dozens of round trips each), which is both slow
# and what made the 240-byte attempt fail mid-upload.
OTA_CHUNK_MAX = 128
OTA_FEATURE_PAGE_SPLIT = 0x01
OTA_FEATURE_CRC32 = 0x02
OTA_FEATURE_ASYNC_CRC = 0x10
OTA_FEATURE_SET_GAS = 0x04
OTA_FEATURE_SET_THRESHOLD = 0x08
ERASE_TIMEOUT = 60
STATUS_TIMEOUT = 20
REBOOT_TIMEOUT = 180
