# CloudBook Air 24RTW → Debian 13 (Trixie) 桌面

中国移动 / 中兴云电脑笔电 **eCloudBook Air 24RTW**（`RK3568B2` · 4 GB LPDDR4 · 32 GB eMMC · 1920×1200 eDP · MT7663S Wi-Fi/BT）的主线 Linux + Debian 桌面移植构建仓库。

本仓库**只放**设备树、内核补丁、打包/槽位脚本与 CI。内核源码由 GitHub Actions 现拉现编，厂商二进制与原厂分区镜像一律不入库。

---

## 1. 硬件事实（真机实测）

| 项目 | 值 |
|---|---|
| 型号 | `eCloudBook Air 24RTW` |
| SoC | Rockchip `RK3568`（`rk3568_r_w600d2`） |
| 原厂系统 | Android 11、`userdebug`、`V2.24.30P6-20241112` |
| 内存 / 存储 | 4 GB / 32 GB eMMC（`mmcblk2`，29820 MiB） |
| 屏 | `card0-eDP-1` 1920×1200 @ 240 dpi |
| Wi-Fi / BT | SDIO `037a:7603` / `037a:7663` → **MT7663S** |
| 音频 | `rockchip_rk809-codec` + PDM 数字麦 |
| 键鼠 | `258a:0001` SINO WEALTH USB / `0911:5288` I2C-HID 触控板 |
| 安全启动 | `ro.boot.secureboot=1`，`verifiedbootstate=orange` |
| 当前槽位 | `ro.boot.slot_suffix=_b` |

## 2. 分区布局（真机 GPT 实测）

| 分区 | 节点 | 大小 | 用途 |
|---|---|---|---|
| `security` | p1 | 4 MiB | 原厂签名，**禁止写** |
| `uboot_a` / `uboot_b` | p2 / p3 | 4 MiB | 原厂签名，**禁止写** |
| `trust_a` / `trust_b` | p4 / p5 | 4 MiB | 原厂签名，**禁止写** |
| `misc` | p6 | 4 MiB | A/B 槽位决策 |
| `dtbo_a` / `dtbo_b` | p7 / p8 | 4 MiB | |
| `vbmeta_a` / `vbmeta_b` | p9 / p10 | 1 MiB | |
| **`boot_a`** | p11 | 160 MiB | ★ 刷 Linux 内核 |
| `boot_b` | p12 | 160 MiB | 原厂 Android，保留 |
| `backup` | p13 | 1.5 GiB | |
| `cache` | p14 | 384 MiB | |
| `metadata` | p15 | 16 MiB | |
| `baseparameter` | p16 | 1 MiB | |
| `logo` | p17 | 32 MiB | |
| `zteparameter` | p18 | 32 MiB | |
| `super` | p19 | 5.0 GiB | Android 系统，保留 |
| **`userdata`** | p20 | 22 GiB | ★ Linux rootfs |

**绝对红线**：eMMC 前 8 MiB、`uboot_a/b`、`trust_a/b`、`security` 一个字节都不能写。芯片已熔断签名校验。

## 3. 构建（GitHub Actions）

推送即编译，产物在 Actions → Artifacts：

```
dist/Image-6.12.117-cloudbook      # arm64 内核
dist/rk3568-ecloudbook-air-24rtw.dtb
dist/modules-6.12.117-cloudbook.tar.gz
dist/config-6.12.117-cloudbook
dist/SHA256SUMS
```

打 `v*` tag 会自动发布到 Release。

本地复现（可选，需要 clang + lld + dtc）：

```bash
curl -fLO https://cdn.kernel.org/pub/linux/kernel/v6.x/linux-6.12.117.tar.xz
mkdir -p linux-6.12 && tar -xf linux-6.12.117.tar.xz -C linux-6.12 --strip-components=1
BUILD_MODULES=1 ./build_kernel_612.sh
```

## 4. 打包 boot 镜像

`pack_boot_linux.py` 需要一份**本机原厂 `boot_b` 里提取的 `resource.img`** 作为模板（原厂 U-Boot 靠其中的 DTB 条目名做板级识别，含本机 SARADC 值，不能通用）：

```bash
python3 scripts/extract_resource_from_boot.py factory_backup/boot_b.img -o artifacts/extracted_resource.img
```

然后：

```bash
RAMDISK=artifacts/initramfs-6.12.117-cloudbook-usb.img \
CMDLINE='console=tty0 console=ttyS2,115200n8 root=LABEL=ROOTFS rootfstype=ext4 rootwait rw net.ifnames=0 clk_ignore_unused pd_ignore_unused cpuidle.off=1 no_console_suspend' \
./build_boot_linux_612.sh artifacts/boot_linux_612_v28_usb.img
```

## 5. A/B 槽位切换

```bash
python3 switch_ab_slot.py test_slot_a    /tmp/misc_test_a.img    # 试跑 Linux，3 次失败自动回 Android
python3 switch_ab_slot.py commit_slot_a  /tmp/misc_commit_a.img  # 永久锁定 Linux
python3 switch_ab_slot.py restore_slot_b /tmp/misc_restore_b.img # 立刻回 Android
```

写到 `misc`（Android 下 `/dev/block/by-name/misc`，Linux 下 `/dev/mmcblk0p6`）后重启生效。

## 6. 内核补丁清单

| 补丁 | 内容 |
|---|---|
| `0001` | r8152 增加 CoreChips SR9900 USB 网卡 ID |
| `0003` | RK3568 增加 `659 MHz` VPLL 频点（1920×1200@60Hz eDP） |
| `0005` | 从主线 `mt76` 隔离 MT7663S SDIO 驱动 |
| `0006` | `btmtksdio` 与 `mt7663s` 共享 eFuse 生命周期协调 |
| `0007` | mac80211 速率上报修正 |
| `0008` | 南芯 SC2021 PD + TI BQ25700/25703A 充电 |
| `0009` | RK3568 Naneng eDP PHY |
| `0010` | Analogix DP + BOE NV140WUM-N44 面板 |
| `0011`–`0013` | MT7663S P2P 隔离 / 2.4G↔5G 切频 / SDIO 吞吐 |
| `0014` | SBS 电池充电与 LED 状态对齐 |

`0002`（看门狗早期诊断）为诊断用，默认跳过；`0004` 已被 `v23` DTS 的 CMD11 方案取代。

## 7. 上游与致谢

设备树、补丁序列与板级配置源自
[`eastwoodnet/cloudbook-air-mainline-linux`](https://github.com/eastwoodnet/cloudbook-air-mainline-linux)（GPL-2.0 / MIT），本仓库在其基础上把内核编译搬进 CI 并适配到 Debian 13。
