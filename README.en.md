# CH592 OTA

> **Fork of [ChicLSJ/ch592_ota](https://github.com/ChicLSJ/ch592_ota)** (`NE555-PRO/ch592_ota`) for the **CH592F LCD temperature/humidity sensor** (HTU21D, BTHome v2 broadcasts). This integration is **OTA only**: sensor data (temperature, humidity, battery) belongs to Home Assistant's core **BTHome** integration; here we only upgrade firmware.

Current version **0.6.31**, firmware **1.6.0**. Measured (2026-12-05, ESPHome Bluetooth proxy): wake → END **27.3 s** (erase 1.2 s, 216K upload 24.6 s at 128-byte chunks, whole-image CRC32 verify ~1.5 s), ~31 s including the IAP B→A copy and reboot, zero errors.

## Differences from upstream

| Change | Details |
|--------|---------|
| Gas-meter UI removed | Deleted the `number` platform (gas/pulse-threshold drafts), write/cancel buttons, `set_gas`/`set_threshold` services and translations. The firmware answers unknown commands with `0xFE`; these features never applied |
| Bluetooth discovery | `bluetooth` matchers in the manifest (`0xFCD2` service data, `local_name`/`name`). A discovery card appears in HA; one click adds the device — no MAC to type |
| Manual flow dropdown | Lists already-seen CH592 devices; falls back to a MAC field on HA versions without the discovery helpers. Entries come from `0xFCD2` advertisements (ESPHome proxies do not forward scan responses, so the name may be missing) |
| Device model | Shown as `CH592 BLE Temp/Hum Sensor` |
| OTA engine | `ble_ota.py`, protocol-7 segmented CRC, chunking and wake-up logic are **unchanged** from upstream |

> Temperature/humidity remain with the core BTHome integration (configure its discovery card as usual). This integration only provides the `update` entity and OTA entities; both can coexist on the same device.

## Install

### Option 1: HACS custom repository (recommended)

1. HACS → ⋮ → **Custom repositories**;
2. Add `https://github.com/NE555-PRO/ch592_ota` as an **Integration**;
3. Search "CH592 OTA", install, then **restart Home Assistant**.

> **HACS update caveat**: HACS builds `archive/refs/heads/<short-sha>.zip` URLs which GitHub may answer with 404 ("updated" but nothing changed). After updating, verify on the host: `cat /config/custom_components/ch592_ota/manifest.json | grep version`.

### Option 2: git clone (reliable)

```bash
cd /config
rm -rf /tmp/ch592_ota_repo
git clone --depth 1 https://github.com/NE555-PRO/ch592_ota.git /tmp/ch592_ota_repo
rm -rf /config/custom_components/ch592_ota
cp -rf /tmp/ch592_ota_repo/custom_components/ch592_ota /config/custom_components/
rm -rf /tmp/ch592_ota_repo
docker restart hass
```

Requires the `bluetooth` integration (tested on HA 2025.11) and a reachable ESPHome Bluetooth proxy:

```yaml
esp32_ble_tracker:
  scan_parameters:
    active: true
bluetooth_proxy:
  active: true
```

## Configuration

**Settings → Devices & Services → Add integration → "CH592 OTA"**:

- **Discovery (recommended)**: once the device advertises, a `CH592 OTA` card appears; click *Configure* → confirm the name/MAC → Submit.
- **Manual**: the address field is a dropdown of seen devices (`BTHome (D0:F8:AD:9D:4C:45)`); type `AA:BB:CC:DD:EE:FF` when empty.

> The sensor advertises on data change (±0.5 °C) and at most every ~20 minutes otherwise. If the card/dropdown is empty, warm the sensor and try again.

## Upgrading

Click *Install* on `update.<device>_firmware`. The integration downloads and verifies the image, waits for a normal advertisement window, wakes the device into OTA mode, uploads, verifies (protocol-7 whole-image CRC32), reboots and confirms the new version.

Manual / scripted:

```yaml
action: ch592_ota.flash
data:
  firmware: www/firmware/ota_payload_1_6_0.bin
  version: "1.6.0"
  chunk:          # leave empty: auto-picked from MTU/capabilities
```

Abort with `button.<device>_abort_ota` or `ch592_ota.abort`. Hot-reload the integration itself with `ch592_ota.reload_code` (restart HA after manifest or platform changes).

## Chunking and protocol (do not change casually)

| Phase | Chunk | Why |
|-------|-------|-----|
| PROGRAM | **128** (`OTA_CHUNK_MAX`) | The ESPHome proxy turns writes >128 bytes into prepare/execute long writes (many round trips per chunk; a 240-byte attempt failed mid-upload) |
| VERIFY | protocol 7: whole-image CRC32; protocol 6: 128 B per command, status read per window | see below |
| Capabilities | `INFO` byte 9 (features) | bit0 = PAGE_SPLIT (accepts >64 B chunks, firmware ≥1.2.9); bit4 = `0x89` segmented CRC (protocol 7, firmware ≥1.5.1). Firmware without bit0 keeps 64-byte chunks |
| Verify method | `INFO` byte 10 (protocol) | 7 + bit4: one `0x89` command (nonce + expected CRC32), device computes the whole-image CRC in slices, poll a 16-byte progress frame; otherwise per-chunk `0x82` VERIFY |
| Fallback | 128 → 64 → 32 → 16 | Each step re-sends the whole image |

### Protocol-7 segmented CRC (firmware 1.6.0)

- Command `0x89`: `[len=8][nonce LE32][expected CRC32 LE32]`
- Progress frame (`0xFEE1` read): `[0]=0x89 [1]=state(1 running/2 pass/3 fail) [2:6]=nonce [6:10]=done [10:14]=device CRC [14]=error flag`
- The device accumulates the CRC over Image B (216 K) in 8 KB slices from a TMOS event, keeping the BLE stack responsive (a synchronous whole-image CRC previously dropped the link)
- Algorithm matches `zlib.crc32` (reflected `0xEDB88320`); the whole-image CRC also catches lost/overwritten commands

### Device side

- OTA advertising service `0xFEE0` (characteristic `0xFEE1`); BTHome `0xFCD2` + version text object `0x53` in normal mode
- Commands: `0x80` PROGRAM, `0x81` ERASE, `0x82` VERIFY, `0x83` END, `0x84` INFO, `0x89` segmented CRC
- Normal/OTA mode detection uses `0xFCD2` service data, never the device name (HA caches names; proxies may drop the scan response)
- Power-loss safety: before END the old firmware keeps running; after END (ImageFlag=03) the IAP re-copies B→A on the next boot

## Entities

| Entity | Purpose |
|--------|---------|
| `update.<device>_firmware` | Firmware update (install + progress) |
| `binary_sensor.<device>_ota_mode` | OTA mode state (attributes: `auto_note`, last advertisement diagnostics) |
| `sensor.<device>_ota_status` | `idle` / `running` / `rebooting` / `success` / `failed` / `aborted` (attributes: `phase`/`error`/`chunk`/`mtu`/`vdd_mv`/`duration_s`/`device_protocol`) |
| `sensor.<device>_ota_progress` | Upload progress 0–100 % |
| `sensor.<device>_firmware_version` | Version from BTHome `0x53` (diagnostic, disabled by default) |
| `button.<device>_abort_ota` | Abort the upload |
| `button.<device>_check_for_updates` | Refresh the firmware manifest now |

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| No discovery card | The device advertises lazily (~20 min max); warm the sensor or add manually (dropdown / MAC) |
| `Invalid handler specified` on add | config_flow import failed: use 0.6.25+ and restart HA |
| Empty dropdown though the device is online | The list comes from the advertisement cache; trigger an advertisement, then reopen the form |
| HACS update appears to do nothing | Check the deployed manifest version; the short-SHA download may 404 — update via git clone |
| `Failed to connect after 3 attempt(s)` | Device not in OTA mode; the integration retries on the next advertisement — click update again after the timeout |
| `CRC mismatch` | Upload aborted safely, old firmware keeps running; compare the device's `CRC done/exp` serial print with `zlib.crc32`, then retry |
| Power loss mid-upgrade | Before END: old firmware continues; after END: IAP re-copies on next boot |

## Fork version notes

| Version | Change |
|---------|--------|
| 0.6.22 (fork baseline 7443c7e) | `auto_install_on_ota_mode` off by default; gas-manifest source removed; gas/threshold UI and services deleted (0920782) |
| 0.6.23 | Version bump so HACS sees the update |
| 0.6.24 | Added a `name` matcher |
| 0.6.25 | Defensive `async_discovered_devices` import (fixes config-flow crash on older HA) |
| 0.6.26 | Dropdown via `async_discovered_service_info` (available on HA 2025.11) |
| 0.6.27 | Discovery matches `0xFCD2` service data (proxies drop the scan response, so name matching fails) |
| 0.6.28 | Dropdown also lists nameless BTHome advertisements (by address) |
| 0.6.29 | Fixed `vol.In` orientation and Chinese wording |
| 0.6.30 | (Reverted) temporarily merged temp/humidity/battery sensors into this integration |
| 0.6.31 | Reverted 0.6.30: OTA only, sensor data stays in core BTHome; kept the accurate model name |

Upstream history lives in [CHANGELOG.md](CHANGELOG.md). **Language: [中文](README.md) | English**
