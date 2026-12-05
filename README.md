# CH592 OTA

> **本仓库是 [ChicLSJ/ch592_ota](https://github.com/ChicLSJ/ch592_ota) 的 fork**（`NE555-PRO/ch592_ota`），适配 **CH592F LCD 温湿度计**（HTU21D 传感器，BTHome v2 广播）。职责为**纯 OTA**：温湿度、电量等传感器数据由 Home Assistant 核心 **BTHome 集成**负责，本集成只做固件升级。

当前版本 **0.6.31**，配套固件 **1.6.0**。实测（2026-12-05，ESPHome 蓝牙代理）：唤醒→END **27.3 秒**（擦除 1.2s、上传 216K 24.6s @128B/块、整图 CRC32 校验约 1.5s、END），含 IAP 拷贝 B→A 与重启约 **31 秒**，全程零错误。

## 与上游的差异

| 改动 | 说明 |
|------|------|
| 移除燃气表 UI 与服务 | 删除 `number` 平台（燃气值/脉冲阈值草稿）、写入/取消按钮、`set_gas`/`set_threshold` 等服务及相关翻译。设备对未知命令回 `0xFE`，这些功能本无意义 |
| 蓝牙自动发现 | manifest 声明 `bluetooth` 匹配器（`0xFCD2` BTHome 服务数据、`local_name`/`name`）。设备广播时 HA「发现新集成」出现确认卡片，一键添加，无需手填 MAC |
| 手动添加下拉 | 优先列出已见到的 CH592 设备；HA 版本无 `async_discovered_devices`/`async_discovered_service_info` 时自动退化为手填 MAC。下拉条目来自 `0xFCD2` 广播（ESPHome 代理不转发扫描响应包，设备名可能不可见） |
| 设备型号 | 显示为 `CH592 BLE Temp/Hum Sensor` |
| OTA 引擎 | `ble_ota.py`、协议 7 分段 CRC、分片策略、唤醒/等待逻辑与上游一致，**未改动** |

> 温湿度数据看核心 BTHome 集成（BTHome 发现卡片照常配置）；本集成只提供 `update` 实体和 OTA 相关实体，两者可安装在同一台设备上并存。

## 安装

### 方式一：HACS 自定义仓库（推荐）

1. HACS → 右上角 ⋮ → **自定义仓库**；
2. 添加 `https://github.com/NE555-PRO/ch592_ota`，类型选 **集成（Integration）**；
3. 搜索 “CH592 OTA” 安装，然后**重启 HA**。

> **HACS 更新注意事项**：HACS 会用短哈希拼 `archive/refs/heads/<短sha>.zip` 下载，GitHub 可能返回 404 导致"更新了但没生效"。更新后请到设备上确认：
> `cat /config/custom_components/ch592_ota/manifest.json | grep version`。
> 也可用下面方式二直接拉取。

### 方式二：git clone（可靠）

```bash
cd /config
rm -rf /tmp/ch592_ota_repo
git clone --depth 1 https://github.com/NE555-PRO/ch592_ota.git /tmp/ch592_ota_repo
rm -rf /config/custom_components/ch592_ota
cp -rf /tmp/ch592_ota_repo/custom_components/ch592_ota /config/custom_components/
rm -rf /tmp/ch592_ota_repo
docker restart hass     # 或 HA 界面重启
```

需要 HA 的 `bluetooth`（2025.11 实测），以及可连接的 ESPHome 蓝牙代理：

```yaml
esp32_ble_tracker:
  scan_parameters:
    active: true
bluetooth_proxy:
  active: true
```

## 配置

装好后 **设置 → 设备与服务 → 添加集成 → 搜索 “CH592 OTA”**：

- **自动发现（推荐）**：设备广播后，设置 → 设备与服务页出现 `CH592 OTA` 发现卡片 → 点“配置” → 确认页显示设备名和 MAC → 提交。
- **手动添加**：地址字段为下拉框（列出 HA 已看到的设备，显示为 `BTHome (D0:F8:AD:9D:4C:45)` 或 `CH592 TempHum (…:45)`）；没有候选时手填 MAC（`AA:BB:CC:DD:EE:FF` 大写）。
- 设备名称、固件路径为可选字段。

> 设备是省电广播：数据变化（温度 ±0.5°C）时立即广播，否则最长约 20 分钟一轮。发现卡片/下拉为空时，捂热传感器触发广播后再试。

## 升级

### 方式一：update 实体（推荐）

HA 里 `update.<设备>_firmware` 点“安装/更新”。集成自动：下载并校验固件到本地 → 等普通广播窗口 → 自动唤醒设备进 OTA → 上传 → 校验 → 设备重启 → 确认新版本广播。

手动指定固件时用服务：

```yaml
action: ch592_ota.flash
data:
  firmware: www/firmware/ota_payload_1_6_0.bin   # 相对 /config
  version: "1.6.0"
  chunk:            # 留空按 MTU/能力自动选（推荐）
```

取消升级：`button.<设备>_abort_ota` 或 `ch592_ota.abort`。

### 更新集成自身（不重启 HA）

复制文件后调用热重载服务（1~2 秒生效）：

```
开发者工具 → 动作 → ch592_ota.reload_code
```

改了 `manifest.json`、新增/删除平台或文件时必须真正重启 HA。

## 分片与协议（重要，不要随意改）

| 阶段 | 分片 | 原因 |
|------|------|------|
| PROGRAM | **128**（`OTA_CHUNK_MAX`） | ESPHome 代理对 >128 字节的写会退化成 prepare/execute 长写，每片十几次往返，慢且易断链（240 字节实测中途失败） |
| VERIFY | 协议 7：整图 CRC32；协议 6：128B 一组读一次状态 | 见下 |
| 设备能力 | `INFO` byte9 = features | bit0 = PAGE_SPLIT（PROGRAM/VERIFY 接受 >64B 块，固件 ≥1.2.9）；bit4 = 支持 `0x89` 分段 CRC（协议 7，固件 ≥1.5.1）。**老固件不上报 bit0 时块固定 64B** |
| 校验方式 | `INFO` byte10 = protocol | =7 且 features bit4：发一条 `0x89`（nonce+期望 CRC32）→ 设备分片累算整图 CRC → 读进度帧比对；否则逐块 `0x82` VERIFY |
| 失败回退 | 128 → 64 → 32 → 16 | 每降一档整片重传，代价高，默认值要选对 |

### 协议 7 分段 CRC（固件 1.6.0）

- 命令 `0x89`：`[len=8][nonce LE32][期望 CRC32 LE32]`
- 进度帧（`0xFEE1` 读）：`[0]=0x89 [1]=state(1 计算中/2 通过/3 失败) [2:6]=nonce [6:10]=已算字节数 [10:14]=设备 CRC [14]=错误标志`
- 设备用 TMOS 事件每 8KB 分片累算 Image B（216K），避免在 BLE 回调里长时间阻塞导致断链
- CRC 与 `zlib.crc32` 一致（反射多项式 `0xEDB88320`）；整图校验同时覆盖"命令丢失/写入错误"，比逐块比对更严格

### 设备端要点

- OTA 广播服务 `0xFEE0`（特征 `0xFEE1`），进入 OTA 模式后不再发 BTHome；正常模式广播 BTHome `0xFCD2` + 版本文本 `0x53`
- 命令：`0x80` PROGRAM、`0x81` ERASE、`0x82` VERIFY、`0x83` END、`0x84` INFO、`0x89` 分段 CRC
- 正常广播判定用 `0xFCD2` 服务数据，**不要用设备名**（HA 会缓存名字；代理转发可能不带扫描响应包）
- 断电安全：END 之前断电 → 继续跑旧固件；END 之后（ImageFlag=03）断电 → 下次上电 IAP 重新拷贝 B→A

## 实体

| 实体 | 说明 |
|------|------|
| `update.<设备>_firmware` | 固件更新（安装 + 进度） |
| `binary_sensor.<设备>_ota_mode` | 是否处于 OTA 模式（属性含 `auto_note`、最近广播诊断） |
| `sensor.<设备>_ota_status` | `idle` / `running` / `rebooting` / `success` / `failed` / `aborted`（属性含 `phase`/`error`/`chunk`/`mtu`/`vdd_mv`/`duration_s`/`device_protocol`） |
| `sensor.<设备>_ota_progress` | 上传进度 0–100 % |
| `sensor.<设备>_firmware_version` | 设备 BTHome `0x53` 上报的固件版本（诊断类，默认禁用） |
| `button.<设备>_abort_ota` | 取消升级 |
| `button.<设备>_check_for_updates` | 立即检查固件清单 |

## 故障排查

| 现象 | 处理 |
|------|------|
| 发现卡片不出现 | 设备省电广播，等下一轮（最长约 20 分钟）或捂热传感器；也可手动添加（下拉/手填 MAC） |
| 手动添加报 `Invalid handler specified` | config_flow 导入失败：确认部署的是 0.6.25+（`async_discovered_devices` 防御性导入），并已重启 HA |
| 下拉为空但设备在线 | 下拉来自最近广播缓存；触发一次广播后再打开表单 |
| HACS 更新后行为没变 | 检查设备上 manifest 版本，HACS 短哈希下载可能 404，用 git clone 方式更新 |
| `Failed to connect after 3 attempt(s)` | 设备没进 OTA 模式或已退出；集成会自动等待下一轮广播重试，超时后再点一次更新 |
| `CRC 不匹配` | 停止升级、旧固件继续运行；对比串口打印的 `CRC done/exp` 与 `zlib.crc32`，多为写入链路问题，重试 |
| 升级中途断电 | END 前：旧固件继续运行；END 后：下次上电 IAP 自动重拷 |

## 版本要点（fork）

| 版本 | 关键改动 |
|------|---------|
| 0.6.22（fork 基线 7443c7e） | 关闭 `auto_install_on_ota_mode` 默认值；移除燃气表固件 manifest 源；删除燃气/阈值 UI 与服务（0920782） |
| 0.6.23 | 版本号修复（HACS 更新识别） |
| 0.6.24 | 增加 `name` 匹配器（扫描响应包场景） |
| 0.6.25 | `async_discovered_devices` 防御性导入，修复旧 HA 上 config_flow 崩溃（Invalid handler） |
| 0.6.26 | 下拉改用 `async_discovered_service_info`（HA 2025.11 可用） |
| 0.6.27 | 发现匹配改用 `0xFCD2` 服务数据（代理不转发扫描响应，名字匹配失效） |
| 0.6.28 | 下拉同时列出无名的 BTHome 广播（按地址） |
| 0.6.29 | 修正 `vol.In` 字典方向（提交值/显示标签）与中文文案 |
| 0.6.30 | （已回滚）尝试把温湿度电量并入本集成 |
| 0.6.31 | 回滚 0.6.30：本集成只做 OTA，传感器数据归核心 BTHome；保留正确的设备型号名 |

上游历史见 [CHANGELOG.md](CHANGELOG.md)。**语言：[中文](README.md) | [English](README.en.md)**
