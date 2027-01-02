# 版本记录

## 2.4.5 · M1005 网页打印 / 测试页修复

- 修复使用 M1005（XQX 协议）时，设备网页「在线打印」与「预览测试页 → 打印当前页」无出纸、打印机无反应的问题：网页端此前始终按 HP 1018/1020/1022 的 ZjStream（`JZJZ`）协议封装页面，M1005 不识别该格式会被直接丢弃（USB 传输本身成功，所以界面显示已提交）。现在按当前打印机协议自动选择：`XQX`（`hpm1005` 等）使用新增的 `xqx()` 封装（JBIG 编码器复用，XQX 帧结构与固件 C 实现 / OpenPrinting `foo2xqx` 逐字节一致），其余驱动继续走 `laser()`。
- 网页端 JBIG 编码提取为 `jbigPage()` 共用；已回归确认 ZjStream 输出与 2.4.4 逐字节一致，XQX 输出与 `foo2xqx` 全部 64 个 chunk 逐字节一致（仅 PJL JobAttr4 时间戳不同）。
- AirPrint / IPP / 手机直打路径未改动。

## 2.4.4 · USB Hub 兼容修复

- 修复打印机经 USB 2.0 Hub 串联时无法识别的问题：此前固件只处理根端口上的第一个 USB 设备，若最先枚举到的是 Hub（如 `214B:7250`，Huasheng USB2.0 HUB），会停在「未找到标准 USB 打印接口或输出端点」，真正的打印机（`03F0:3B17`）不会被枚举。
- 开启 ESP-IDF 外部 Hub 支持（`CONFIG_USB_HOST_HUBS_SUPPORTED` + `CONFIG_USB_HOST_HUB_MULTI_LEVEL`）：Hub 自身由 USB Host 库接管，下游打印机照常作为新设备上报；固件另加 Hub 类设备自动跳过、空闲地址列表重扫（500 ms）与失败地址记忆，插拔后可重新发现打印机；USB 主机任务栈 4096 → 6144。
- 版本号 2.4.4；重新签名 `dist/PrintBridge-v2.4.4.ota` 与整机镜像 `ESP32S3-M1005-PrintBridge-16MB.bin`（SHA256 见 [M1005 说明](docs/M1005-XQX.md)）。

## 2.4.3 · M1005 XQX fork 版

- 工程名由 `hp1020lan` 改为 `hpm1005mfplan`，构建产物为 `build/hpm1005mfplan.bin`；`sign.py`、`tools/release.py` 与 `README` 同步更新，`tools/install.py` 的迁移检查同时接受新旧工程名。
- 启用本 fork 自己的 ECDSA P-256 签名密钥：`main/release.pem` 换为新公钥（私钥位于仓库外，不随仓库分发）。**旧固件无法验证新签名，需先整机重烧一次。**
- 新增自签名工具链：`tools/keygen.py`（生成/轮换密钥）、`tools/sign_ota.py`（一键签发 `dist/PrintBridge-vX.Y.Z.ota` 并自动验签）、`tools/verify_ota.py`（按固件同一规则离线验签与版本检查），以及完整说明 `docs/OTA-SIGNING.md`。
- README 更新为以 HP LaserJet M1005 MFP 为主要适配机型，补充本 fork 产物、升级提示与自签名流程入口。

## M1005 XQX 扩展（本 fork，未发布）

- 新增 HP LaserJet M1005 MFP（`03F0:3B17`）XQX 驱动，基于 OpenPrinting `foo2xqx` 协议帧封装并复用项目自带的 JBIG 算术编码器，无需下载运行时启动文件。
- IPP 层按当前 USB VID/PID 自动分派 XQX 或 ZjStream 编码；网页、AirPrint、系统 IPP 打印共用同一路径。
- 新增 `tests/xqx.c` 帧结构验证器（含空白页与多段随机纹理页）、`docs/M1005-XQX.md` 使用说明，并更新驱动表、机型表与致谢。
- XQX 输出已与 OpenPrinting `foo2xqx` 逐字节对拍一致；兼容 ESP-IDF 5.5.3 / 5.5.7（顺带修复 `ota_verify.h` 在新版 GCC 下的截断告警）。
- 配网热点由 `HP1020-Setup` 更名为 `AirPrint-Setup`（固定名 `PB_FIXED_APNAME`，随机名前缀同步改为 `AirPrint-XXXX`）；网页前端、安装/升级说明与安装助手中的提示文字一并更新。热点密码与网页访问码不变（`12345678`）。
- 移除「支持作者 / 微信赞赏」入口、赞赏弹窗、`/bingo-wechat.jpg` 路由与内嵌图片（`assets/bingo-wechat.jpg`、`docs/coffee.md`、`.github/FUNDING.yml`），固件不再包含赞赏图片资源。
- 在线更新默认源由 `DWCD-Bingo/ESP32-PrintBridge` 改为 `Bet5521/ESP32-PrintBridge`，更新源输入框提示与 README 说明同步更新。
- mDNS 主机名由 `hp1020-s3` 改为 `hp`，配网成功页提示的局域网地址改为 `http://hp.local/`。

## 许可变更（未发布）

- 项目自有代码自本变更起改用 PolyForm Noncommercial License 1.0.0：允许个人、学习、研究等非商业用途，禁止任何商业用途。已发布的 2.4.2 及更早版本仍为 GPL-2.0-or-later。第三方组件（JBIG-KIT、hp1020-macos-driver 衍生文件、PDF.js、tinf、qrcode-generator、ESP-IDF、mDNS）保留原许可，详见 LICENSE 与 NOTICE.md。

## 2.4.2 · 可选更新

- 管理页底部新增「☕ 支持作者」。点击后才从开发板加载微信赞赏码，不依赖外网，不自动弹出，不在打印纸上添加内容。
- 打印功能、驱动和网络配置与 2.4.1 相同。赞赏完全自愿。

## 2.4.1 · 首个公开正式版

- ESP32-S3 通过 USB 连接打印机，支持 IPP 系统打印、网页多页 PDF、指定页码和多图批量打印。
- 局域网和设备热点均支持网页上传签名 .ota，保留访问码、签名、摘要、芯片、工程名和版本校验。打印和启动期间暂停升级。
- 支持在线更新、启动自检和失败回退。驱动支持按机型选择、后台获取和 USB 重连。HP 1018、1022 系列为实验性适配。

# 内测记录

## 2.4.0 · 本地试用

- 安装工具在擦除前下载并校验可选文件。保留统一热点密码和管理码。更换家庭网络失败时尝试回到旧网络。
- 已启动的打印机重连时跳过启动文件，按 USB 型号广播。1018 与 1022 系列仍需实机验证。
- 后台下载支持取消，切换型号时重新确认许可。USB 使用独立文件副本，释放旧缓存。
- 网页隔离打印与预览数据，逐页核对任务编号。OTA 核对目标版本和启动确认状态，发布工具核对各镜像内容。

- 热点配网新增 Captive Portal：连接 AirPrint-Setup 后由板端 DNS（UDP 53）应答全部域名，未匹配的 HTTP GET 请求跳转到 192.168.4.1 配网首页；诊断项新增 portalDns。
- 局域网内可直接修改 Wi-Fi 配置（/wifi 不再仅限热点），配网成功页显示局域网地址与 hp1020-s3.local。
- 浏览器记住访问码（localStorage），支持 `#k=访问码` 链接自动登录；配网成功页展示含访问码的二维码，手机扫码直达。
- 配网页驱动区块新增「同意厂商插件许可，联网后自动获取官方驱动」勾选：保存 Wi-Fi 时随 `auto` 字段写入 NVS，联网后后台自动下载校验并启用，状态在诊断区显示（pending/fetching/done/error）。
- 网页打印支持多页：单 PDF 全部页或多张图片按页批量打印，可填页码范围（如 1-3,5），逐页等待上一页 USB 传输完成再继续，可中途停止后续页面。

## 2.3.1 · 试用补丁

- 修复诊断面板在页面工具函数之前运行而导致无法登录的问题。请勿使用 2.2.0 / 2.3.0 的初始镜像。
- 新增嵌入网页运行测试，覆盖登录、Wi-Fi 扫描与保存、文件导入、诊断导出、未适配设备和升级权限。

## 2.3.0 · 试用

- 继承 2.2。新增 factory + 两个 OTA 槽位、签名文件验证、打印互斥、启动自检和失败回退路径。
- 打印机移除后尝试释放 USB 接口并重新枚举，保留 Wi-Fi。DHCP 超时后主动重连，显示断线与重试计数。
- 首次迁移需要有线更新分区表。未实机验证 OTA、断电恢复及热插拔。

## 2.2.0 · 试用

- 为提交后的状态查询短时保留 HTTP 连接，减少提交后立即查询时空响应的问题。
- 读取 VID:PID、USB 接口与 IEEE 1284 品牌、型号、指令集。未适配设备只识别。
- 显示复位原因、USB 阶段、Wi-Fi 原因码、运行时间及可用内存，可导出诊断 JSON。
- 公开构建改用每板独立口令，支持用户自行导入 HP 运行文件。仅就绪时广播队列。
- 保留 V2.1 的 USB 拔出后重启行为。

## 2.1 · 内部基线

HP LaserJet 1020 Plus 已有网页、macOS、iOS 和 Android 出纸记录。内部版本含设备配置及打印机运行数据，不公开分发。
