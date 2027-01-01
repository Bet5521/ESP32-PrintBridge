# 自签名 OTA 流程（本 fork 专用）

本 fork 使用**自己的 ECDSA P-256 密钥对**签发 `.ota`，不再依赖上游 DWCD-Bingo 的签名。
本文说明密钥在哪、怎么签一个新版本、怎么发布到 GitHub Releases，以及为什么**换签名后必须先整机重烧一次**。

## 1. 密钥与位置

| 文件 | 位置 | 说明 |
|---|---|---|
| 私钥 | `D:\workbuddy\ESP32\keys\printbridge-private.pem` | **只在本地保存，绝不提交、不上传、不发给任何人** |
| 公钥 | `D:\workbuddy\ESP32\keys\printbridge-public.pem` | 与私钥配对的公钥 |
| 固件内嵌公钥 | 仓库 `main/release.pem` | 与上面公钥一致，编译进固件，用于验签 |

- 私钥已在仓库外（`D:\workbuddy\ESP32\keys\`），`.gitignore` 也会忽略 `*.pem`（`main/release.pem` 例外）。
- **请自备一份离线备份**（U 盘或密码管理器）。私钥丢失后无法再签出能被现有板子接受的 OTA，只能重新生成密钥并再整机重烧一次。
- 任何签过 OTA 的电脑都不要随手把 `keys/` 目录打包发给别人。

### 备份与恢复

```powershell
# 备份（示例：带日期的独立目录 + 校验和）
$bk = "D:\buddy\backups\PrintBridge-signing-$(Get-Date -Format yyyy-MM-dd)"
New-Item -ItemType Directory -Force $bk | Out-Null
Copy-Item D:\workbuddy\ESP32\keys\printbridge-*.pem $bk
Get-FileHash "$bk\printbridge-private.pem" -Algorithm SHA256 | Out-File -Encoding utf8 "$bk\SHA256SUMS.txt"

# 恢复（把备份的两个 pem 拷回 keys 目录）
Copy-Item "$bk\printbridge-private.pem","$bk\printbridge-public.pem" D:\workbuddy\ESP32\keys\
```

备份后可用 `Get-FileHash` 记录私钥 SHA-256，并再拷一份 zip 到 U 盘等离线介质。私钥未换、公钥未换时，恢复备份即可继续签；只有重新生成密钥才需要重编并整机重烧。

## 2. 为什么换完必须重烧一次

固件验签用的是**编译时嵌进固件的公钥**（`main/release.pem`）和 **APP 描述里的工程名**（`hpm1005mfplan`）：

- 之前板子上跑的固件内嵌的是上游公钥（`DWCD-Bingo`），工程名是 `hp1020lan`；
- 用新私钥签的 `.ota` 在旧固件里必然报「固件签名或格式校验未通过」；
- 旧固件也无法接受工程名不同的镜像。

所以升级路径是：**先用 USB 整机烧一次新版合并镜像 → 之后所有后续版本都能用本流程签 `.ota` 无线升级。**
本 README 同级的 `ESP32S3-M1005-PrintBridge-16MB.bin` 已经是用新公钥、新工程名（`hpm1005mfplan`）、版本 `2.4.4` 编出来的，直接烧它即可完成切换。

## 3. 签一个新版本（日常 5 步）

以下命令在仓库根目录 `D:\workbuddy\ESP32\fork-PrintBridge` 执行。Python 用 ESP-IDF 自带的即可：

```bat
set PY=D:\Espressif\Tools\python_env\idf5.5_py3.11_env\Scripts\python.exe
```

### 准备：加载 ESP-IDF 环境（Windows PowerShell）

`idf.py` 需先激活 ESP-IDF 环境；每次新开 PowerShell 窗口执行一次：

```powershell
$env:PATH = "D:\Espressif\Tools\python_env\idf5.5_py3.11_env\Scripts;" + $env:PATH
$env:IDF_TOOLS_PATH = "D:\Espressif\Tools"
. "D:\Espressif\Tools\frameworks\esp-idf-v5.5.7\export.ps1"
Set-Location D:\workbuddy\ESP32\fork-PrintBridge
```

之后 `python package.py`、`idf.py ... build`、`python tools\sign_ota.py`、`python tools\verify_ota.py ...` 均可直接执行。

### ① 改版本号

编辑 `CMakeLists.txt` 里的 `PROJECT_VER`，例如 `2.4.3` → `2.4.4`。

- 必须**严格高于**板子当前版本，在线更新才会放行；
- 主版本号（`2`）必须与当前固件一致（`main/ota_verify.h` 与 `ota_online.c` 都要求同 major）；
- 版本号必须形如 `X.Y.Z`，只能含数字和点。

### ② 编译

```bat
python package.py
idf.py -DIDF_TARGET=esp32s3 build
```

产物为 `build\hpm1005mfplan.bin`（工程名已从 `hp1020lan` 改为 `hpm1005mfplan`）。

### ③ 一键签名

```bat
%PY% tools\sign_ota.py
```

它会自动读取 `CMakeLists.txt` 的版本号，用 `D:\workbuddy\ESP32\keys\printbridge-private.pem` 签 `build\hpm1005mfplan.bin`，输出：

```
D:\workbuddy\ESP32\dist\PrintBridge-v2.4.4.ota
```

并立即用 `main/release.pem` 做一次验签。想换路径/私钥时：

```bat
%PY% tools\sign_ota.py --key D:\path\to\private.pem --app build\hpm1005mfplan.bin --out D:\workbuddy\ESP32\dist
```

### ④ 独立验签（发布前自检）

```bat
%PY% tools\verify_ota.py D:\workbuddy\ESP32\dist\PrintBridge-v2.4.4.ota --min-version 2.4.3
```

它会核对：`PB23OTA1` 信封、长度、SHA-256、ECDSA 签名（对 `main/release.pem`）、ESP32-S3 应用镜像头、工程名 `hpm1005mfplan`、以及版本是否高于 `--min-version`。输出 `OTA OK: ...` 才算通过。

### ⑤ 发布到 GitHub Releases

**推荐：一条命令发布**（读取 `PROJECT_VER` 与 `CHANGELOG.md`，自动建 tag、建 Release、上传 `.ota`，最后用未登录的公开 API 复检资产可下载且哈希一致）：

```bat
%PY% tools\publish_release.py            :: 先 --dry-run 可预览要发布的标题/说明
```

令牌取值顺序：`%GITHUB_TOKEN%` / `%GH_TOKEN%`，否则向 git 凭据管理器索取（本机已登录过推送即可）。已存在同 tag 的 Release 时默认拒绝，加 `--force` 才会替换资产与说明。

**或手动**：在 `https://github.com/Bet5521/ESP32-PrintBridge/releases/new`：

| 项目 | 要求 |
|---|---|
| Tag | `v2.4.4`（`v` 可带可不带，版本部分必须与固件版本号完全一致） |
| 资产文件名 | **`PrintBridge-v2.4.4.ota`**（大小写、连字符都要一致，设备按这个名字找） |
| 发布状态 | 不要勾选 draft / prerelease（设备会跳过这两类） |
| 可选 | 同时上传 `SHA256SUMS`、`PrintBridge-v2.4.4-factory.bin`、`PrintBridge-v2.4.4.zip` |

设备网页「检查更新」默认读取：

```
https://api.github.com/repos/Bet5521/ESP32-PrintBridge/releases?per_page=5
```

规则：取同 major 的最新稳定 tag，找名为 `PrintBridge-v<tag>.ota` 的资产；下载后先验签，再校验「固件版本 > 当前版本」与「固件版本 == tag」，全部通过才写入备用分区并重启。

### 手动上传 / 热点升级

同一局域网打开 `http://hp.local/`（或板子 IP）或连热点 `AirPrint-Setup` 打开 `http://192.168.4.1/`，在网页里直接选 `.ota` 上传即可。手动上传允许**同版本重装**（例如重签同版本用于回退/重刷），但仍强制验签、校验工程名与芯片。

## 4. 可选：完整发行包

需要 ZIP 安装包/合并镜像/源码包时，用仓库自带发布脚本（私钥路径放仓库外）：

```bat
%PY% tools\release.py --out D:\workbuddy\ESP32\dist-release --key D:\workbuddy\ESP32\keys\printbridge-private.pem
```

- 先 `git add`/`commit` 新文件，`release.py` 默认按 Git 索引打包源码；
- 输出目录必须不存在，避免混杂旧产物；
- 脚本会调用 `sign.py` 签 `hpm1005mfplan.bin`，并自动比对 OTA、合并镜像、ZIP 与源码包。

## 5. 密钥轮换（一般不需要）

```bat
%PY% tools\keygen.py --force --install-pub
```

会重新生成 `..\keys\printbridge-{private,public}.pem` 并把新公钥写入 `main/release.pem`。
之后必须**重新编译 + 整机重烧**，旧固件不认新公钥。若只是怀疑私钥泄露，立即轮换并重烧。

## 6. 常见失败对照

| 设备提示 | 原因 / 处理 |
|---|---|
| 固件签名或格式校验未通过 | 签 `.ota` 的私钥与固件内嵌 `main/release.pem` 不配对；或换公钥后没整机重烧；或文件传输损坏 |
| 目标固件版本未高于当前版本或机型不匹配 | `PROJECT_VER` 没改大；或工程名不是 `hpm1005mfplan`（改了 `CMakeLists.txt` 没重烧） |
| 发布标签与固件版本不一致 | GitHub tag 与 `CMakeLists.txt` 的 `PROJECT_VER` 不一致 |
| 未找到与本机兼容的稳定版 | tag 不是 `vX.Y.Z` 或 major 不同、资产名不是 `PrintBridge-vX.Y.Z.ota`、被标成 draft/prerelease |
| 当前已是最新版本 | Release 里的版本没有高于板子当前版本 |
| 时间同步失败，无法校验 HTTPS 证书 | 设备连不上 NTP，先确认能正常上网再检查更新（可先手动上传 `.ota`） |
| GitHub API 限流 HTTP 403/429 | 稍后重试，或在「更新源设置（高级）」填 `.ota` 直链 |

## 7. 签名包结构（备查）

`.ota` = **128 字节头 + 原始应用镜像**：

```
offset 0   8B  "PB23OTA1"
offset 8   4B  uint32 小端：应用镜像长度
offset 12  32B 应用镜像 SHA-256
offset 44  1B  签名 DER 长度（8..72）
offset 45  72B ECDSA P-256 签名（对 SHA-256(应用镜像) 签名），尾部补 0
offset 128     ESP32-S3 应用镜像（build/hpm1005mfplan.bin）
```

相关实现：`sign.py`（签名）、`tools/sign_ota.py`（一键签发）、`tools/verify_ota.py`（离线验签）、`main/ota_verify.h`（固件端验签）、`main/ota_online.c`（在线检查更新）。
