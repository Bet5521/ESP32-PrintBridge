![PrintBridge 项目示意](assets/overview.svg)

# PrintBridge · 用 ESP32-S3 给老打印机加 Wi-Fi

没有无线功能的 USB 打印机，也可以从手机和电脑直接打印。这个项目在 ESP32-S3 上完成局域网发现、栅格处理、压缩和 USB 传输。打印时不用一直开着电脑，不需要拆打印机、焊接或画 PCB。

**本项目主要适配 HP LaserJet M1005 MFP（`03F0:3B17`）**：通过 XQX 驱动直接打印，不需要电脑常开，也不需要下载任何打印机启动文件。同时保留原项目的 HP LaserJet 1018 / 1020 / 1022 系列（ZjStream）支持。使用带原生 USB OTG 的 ESP32-S3 N16R8，仅限可信局域网。

> 本 fork（`Bet5521/ESP32-PrintBridge`，V2.4.5，基于 [DWCD-Bingo/ESP32-PrintBridge](https://github.com/DWCD-Bingo/ESP32-PrintBridge) V2.4.2）相对上游的改动：
>
> - 新增 HP LaserJet M1005 MFP 的 XQX 驱动（`main/drivers/xqx/`、`main/drivers/hp1020/raster.c` 的 `XQX_MODE` 分支），详见 [M1005 适配说明](docs/M1005-XQX.md)；
> - 配网热点由 `HP1020-Setup` 改为 `AirPrint-Setup`，mDNS 主机名由 `hp1020-s3` 改为 `hp`（`http://hp.local/`）；
> - 移除「支持作者 / 微信赞赏」入口与图片资源；
> - 在线更新默认源改为本 fork 的 GitHub Releases，并启用**本 fork 自己的 ECDSA P-256 签名密钥**，详见 [自签名 OTA 流程](docs/OTA-SIGNING.md)；
> - 工程名由 `hp1020lan` 改为 `hpm1005mfplan`，构建产物为 `build/hpm1005mfplan.bin`，固件版本 `2.4.5`；
> - 支持打印机经 USB 2.0 Hub 串联（如 `214B:7250`）：自动跳过 Hub 并枚举其下游打印机；
> - 网页「在线打印 / 预览测试页」按当前打印机协议自动选择 XQX 或 ZjStream 封装，修复 M1005 网页打印无反应。

> **未经授权，禁止商业使用当前 `main` 分支中受 [PolyForm Noncommercial 1.0.0](LICENSE) 约束的项目自有代码。**
>
> 上游 V2.4.2 及更早版本仍按原 GPL 条款授权，第三方组件保留各自许可，详见[来源与致谢](NOTICE.md)。
> 请勿冒充官方销售，或虚构作者授权、代言。

[支持的打印机](compatibility/README.md) · [M1005 适配说明](docs/M1005-XQX.md) · [自签名 OTA 流程](docs/OTA-SIGNING.md) · [构建与测试](docs/DEVELOPMENT.md) · [参与共建](CONTRIBUTING.md)

## 本 fork 版本 V2.4.5

| 产物 | 说明 |
|---|---|
| 整机烧录镜像 | `ESP32S3-M1005-PrintBridge-16MB.bin`（合并镜像，烧到 `0x0`；SHA256 见 [M1005 说明](docs/M1005-XQX.md)） |
| 编译产物 | `build/hpm1005mfplan.bin`（工程名 `hpm1005mfplan`） |
| 签名 OTA | `dist/PrintBridge-v2.4.5.ota`，由本 fork 私钥签名；已发布到 [Releases v2.4.5](https://github.com/Bet5521/ESP32-PrintBridge/releases/tag/v2.4.5)，网页「固件升级 → 在线更新」直接可升，也可手动上传 |

默认热点为 `AirPrint-Setup`，热点密码和网页访问码均为 `12345678`。所有设备共用默认凭据，仅限可信网络使用。请勿向公网开放设备。HP 插件和打印机启动文件不随固件分发。

> **升级提示**：本 fork 更换了签名公钥与工程名，旧固件（上游 V2.4.2 / `hp1020lan`）无法验签本 fork 的 OTA，请先用整机镜像重新烧录一次；此后即可按 [自签名 OTA 流程](docs/OTA-SIGNING.md) 签包并无线升级。

## 我家的打印机能用吗？

| 设备 | 结论 |
|---|---|
| **HP LaserJet M1005 MFP · 03F0:3B17** | **本 fork 主要适配机型。XQX 驱动，无需启动文件；AirPrint / IPP / 手机直打已实测出纸；网页在线打印与测试页在 V2.4.5 起使用 XQX 封装（已对拍，待在 2.4.5 上实测出纸）** |
| HP LaserJet 1020 Plus · 03F0:2B17 | 上游内测阶段已实测网页、Mac、iPhone、Android 出纸。本 fork 需复测 |
| HP LaserJet 1020 · 03F0:2B17 | 共用驱动路径，普通版独立实机验证待补充 |
| HP LaserJet 1018 · 03F0:4117 | 实验性，需独立的 1018 启动文件，待实机出纸 |
| HP LaserJet 1022 / 1022n / 1022nw · 03F0:2C17 / 2D17 / 3017 | 实验性，无需启动文件，待实机出纸 |
| USB 2.0 Hub 串联（如 `214B:7250`） | V2.4.4 起支持：自动跳过 Hub，枚举并驱动其下游的 M1005 等已适配打印机 |
| 其他品牌或型号 | 仅尝试读取 USB 信息，不发送打印数据。欢迎申请适配 |

Windows 原生打印待测。当前驱动支持 A4 黑白单面。系统打印使用 IPP，接收 URF / PWG Raster。网页支持单份 PDF 整份、指定页码范围、当前页，以及多张 JPEG、PNG 批量打印。暂不支持扫描、彩色、自动双面或公网远程打印。

## 一起支持更多打印机

**手上有机器就能参与。** 在「设备识别与启动诊断」导出 JSON，检查内容后在 Issues 里选「申请适配新机型」或「反馈实机测试」。请标明完整型号、硬件版本、客户端系统和实际出纸结果。只读识别也有价值。

**开发者可以从一个最小测试开始。** 先提供不含个人数据的样本和预期输出，再实现对应协议。新机型必须经过冷启动、重复打印、USB 重连的实机验证才提升支持等级。详见[共建指南](CONTRIBUTING.md)。

```mermaid
flowchart LR
    A[手机 / 电脑] -->|IPP| B[URF / PWG Raster]
    B --> C[分行处理与 JBIG 编码]
    D[网页 PDF / 图片] --> E[在浏览器生成打印数据]
    C --> F[USB 发送队列]
    E --> F
    F --> G[已匹配的打印机]
    H[未知 USB 设备] --> I[只读识别与诊断]
```

| 目录 | 入口 |
|---|---|
| `main/` | 网络、系统打印、USB 主机、诊断页面 |
| `main/drivers/` | 驱动匹配表、hp1020 ZjStream 编码、xqx M1005 编码、启动文件处理 |
| `compatibility/` | 人工可读与机器可读的适配记录 |
| `tools/` | 离线安装助手、串口安装、发布打包 |
| `tests/` | USB 标识解析、网页检查、IPP 和编码回归 |
| `docs/` | 开发说明与内测资料 |
| `.github/` | 适配、实测、故障与合并请求模板 |

[构建与测试](docs/DEVELOPMENT.md) · [安全说明](SECURITY.md) · [许可证](LICENSE) · [来源与致谢](NOTICE.md)

## 许可与使用限制

项目自有代码采用 [PolyForm Noncommercial License 1.0.0](LICENSE)，**仅限非商业使用**：

- 允许：个人使用、家庭打印、学习研究、实验与业余项目等非商业用途，可免费使用、修改和分发；
- 禁止：任何商业用途，包括但不限于销售或预装销售本固件及修改版、付费分发、收费安装或维护服务，以及作为商业产品或服务的一部分；
- 再分发时请随附 LICENSE 与 NOTICE.md。

第三方组件（JBIG-KIT、hp1020-macos-driver 衍生文件、PDF.js、tinf、qrcode-generator、ESP-IDF、mDNS）保留各自原许可，详见[来源与致谢](NOTICE.md)。已发布的 V2.4.2 及更早版本仍按 GPL-2.0-or-later 授权。
