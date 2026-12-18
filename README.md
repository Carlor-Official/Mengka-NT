<div align="center">
  <img src="mengka-nt-logo.png" width="256" alt="Mengka" />

  <p>
    <a href="https://github.com/Carlor-Official/Mengka/releases/latest"><img src="https://img.shields.io/badge/下载-GitHub%20Releases-7C5CFC?style=flat-square" alt="GitHub Releases" /></a>
    <img src="https://img.shields.io/badge/平台-Windows%20%7C%20Linux-2684FF?style=flat-square" alt="Windows 与 Linux" />
    <img src="https://img.shields.io/badge/架构-AMD64%20%7C%20ARM64-7C5CFC?style=flat-square" alt="AMD64 与 ARM64" />
    <img src="https://img.shields.io/badge/管理-WebUI%20%7C%20Desktop-F59E0B?style=flat-square" alt="WebUI 与原生桌面端" />
    <img src="https://img.shields.io/badge/插件-插件市场%20%7C%20IPC%20%7C%20WebSocket-00ADD8?style=flat-square" alt="插件市场与接入" />
  </p>

  <p><strong>Mengka</strong></p>
  <p>统一管理 QQbot、Android 与 Linux 的跨平台 QQ 机器人框架</p>
  <p>多账号管理 · 消息与运营 · 内置插件市场 · 原生 Windows 桌面端 / Linux</p>

  <p>
    <a href="https://github.com/Carlor-Official/Mengka/releases/latest">下载最新版</a>
    · <a href="https://mengka.net/">项目官网</a>
    · <a href="https://mengka.net/plugins.html">插件市场</a>
    · <a href="https://mengka.net/guide/getting-started.html">部署指南</a>
    · <a href="https://mengka.net/api/">API 文档</a>
    · <a href="https://github.com/Carlor-Official/Mengka/issues">问题反馈</a>
  </p>
</div>

---

## 项目简介

Mengka 是一套跨平台 QQ 机器人框架，整合 QQ 官方机器人 API v2（`QQbot`）与 QQ NT 协议（`Android`、`Linux`），将账号、消息与运营控制台、内置插件市场和运行状态集中到原生 Windows 桌面端或浏览器中管理。

框架支持 Windows 与 Linux，可统一管理 `QQbot`、`Android` 与 `Linux` 三大平台账号。`Android` / `Linux` 账号自动生成并维护独立的设备信息与登录状态；`QQbot` 原生支持 `AppID` / `AppSecret`（WebSocket / Webhook）与频道、群聊、私聊完整能力。

首次使用通过注册卡完成初始化；已有部署可通过迁移保留 UID 和授权权益。完成后使用本地管理员账号登录，初始化入口自动锁定。

本仓库用于发布完整安装包、双语言统一 SDK 和更新说明。完整部署、插件开发与接口文档请访问[官网](https://mengka.net/)。

## 核心能力

| 模块 | 能力 |
| --- | --- |
| 账号管理 | 统一管理 `QQbot`、`Android` 与 `Linux` 账号，查看在线状态、会话和账号日志 |
| 协议与设备 | `QQbot` 原生对接 QQ API v2，`Android` / `Linux` 自动生成与维护账号专属设备指纹 |
| 官方机器人能力 | 群聊 / 频道 / 私聊消息、富媒体与模板消息、表情表态、频道权限、日程、公告与防刷管理 |
| 消息与社交能力 | 群聊与私聊消息、富媒体、合并转发、引用撤回、幸运字符抽取、空间个性赞与消息接收方式管理 |
| 好友与群管理 | 查询联系人、好友免打扰、处理申请与邀请，管理群成员、公告、文件和相册 |
| 等级任务 | 查看任务与加速进度，手动执行或设置自动计划 |
| 插件市场与扩展 | 内置插件市场（打通 GitHub / Gitee / Discord 三大来源，一键校验安装 IPC 托管插件、独立服务接入指引、`/releases` 最新版定时刷新与开发者自助投稿），支持 HTTP、正反向 WebSocket 与托管 IPC（统一协议 v3.1） |
| 桌面端与 WebUI | Windows 原生无边框桌面客户端（`Mengka-Desktop.exe` 系统托盘常驻）、浏览器管理后台、移动端适配与在线 API 调试 |

具体接口的协议支持范围与调用条件见 [API 文档（375 项公开动作）](https://mengka.net/api/)。

## 平台支持

| 平台 | 安装包 | 启动文件 | 架构 |
| --- | --- | --- | --- |
| Windows | ZIP | `Mengka-Desktop.exe`（桌面端推荐）/ `mengka.exe --headless`（无头命令行） | AMD64 / x86_64 |
| Linux | TAR.GZ | `mengka` | AMD64 / x86_64 |
| Linux | TAR.GZ | `mengka` | ARM64 / aarch64 |

## 快速开始

### 1. 下载与解压

从 [GitHub Releases](https://github.com/Carlor-Official/Mengka/releases/latest) 下载对应系统的安装包和 `SHA256SUMS.txt`，核对校验值后完整解压到独立目录。

### 2. 启动框架

<details open>
<summary><strong>Windows</strong></summary>

- **桌面端（推荐）**：直接双击解压目录中的 **`Mengka-Desktop.exe`**，启动原生无边框窗口与系统托盘常驻守护（在交互式桌面直接双击 `mengka.exe` 也会自动交接至 `Mengka-Desktop.exe`）。
- **无头命令行模式（Windows Server Core / 远程终端）**：

```powershell
.\mengka.exe --headless
```

详见 [Windows 部署指南](https://mengka.net/deploy/windows.html)。

</details>

<details>
<summary><strong>Linux</strong></summary>

在解压目录执行：

```bash
chmod +x ./mengka
./mengka
```

需要后台常驻运行时，按 [Linux 部署指南](https://mengka.net/deploy/linux.html) 配置服务。

</details>

### 3. 完成初始化

1. `Mengka-Desktop.exe` 启动后自动进入初始化向导；命令行模式请打开终端显示的完整初始化地址（含访问码）。
2. 输入注册卡，阅读并确认使用协议与隐私说明。
3. 设置管理员账号和密码。
4. 完成后进入框架控制台，使用管理员账号登录。

已有部署需要换机时，可在原部署发起迁移并在新部署中完成确认；无法访问原部署时，联系管理员核验后恢复。迁移完成后旧部署失效，账号数据和插件数据需另行备份、搬迁。

### 4. 添加账号

在账号列表点击“添加账号”，按需选择 **`QQbot`**、**`Android`** 或 **`Linux`** 平台：
- **`QQbot`**：填写 `AppID`、`AppSecret` 与接入模式（`Webhook` / `WebSocket`）即可快速启动，并支持在控制台管理频道、日程、成员、公告与审计日志。
- **`Android` / `Linux`**：填写 QQ 信息并选择协议（如 `QQ Phone`、`QQ Pad`、`TIM Phone`、`TIM Pad`、`QQ`），框架自动生成专属设备指纹，发起登录后按提示完成验证。

## 插件市场与插件开发

在框架管理台进入 **插件服务 → 插件市场**（或访问[官网插件市场](https://mengka.net/plugins.html)），即可浏览并一键安装托管 IPC 插件、查看独立服务接入步骤或直达 Discord 社区插件原帖。

插件开发者可直接在后台点击 **插件服务 → 插件市场 → 发布 / 我的插件** 粘贴 GitHub / Gitee 仓库或 `/releases` 链接完成三态接入能力自动检测（一键安装 / 接入指南 / 仅展示引导）、自动追踪最新版本与自助上架管理，或在官方 Discord `#插件分享` 频道发帖自动同步收录。

开发与上架文档：[插件开发入门](https://mengka.net/development/getting-started.html) · [发布插件到市场](https://mengka.net/development/publish-to-market.html) · [通信协议 v3.1](https://mengka.net/reference/protocol.html) · [托管 IPC 插件导入](https://mengka.net/reference/managed-plugins.html)

### Node.js SDK（统一协议 v3.1）

SDK 支持 HTTP、正向与反向 WebSocket、托管 IPC，统一覆盖全部 **376 项** 动作契约（含 95 项 `ob_*` 官方机器人接口与 278 项 QQ 协议/框架接口），自带完整 TypeScript 类型定义。

下载 [最新 Node.js SDK ZIP](https://github.com/Carlor-Official/Mengka/raw/refs/heads/main/sdk/releases/mengka-node-sdk.zip) 与 [SHA256 校验文件](https://github.com/Carlor-Official/Mengka/raw/refs/heads/main/sdk/releases/mengka-node-sdk.zip.sha256)，或查看 [Node.js SDK 源码](https://github.com/Carlor-Official/Mengka/tree/main/sdk/nodejs)。详细文档见 [Node.js SDK 文档](https://mengka.net/development/nodejs-sdk.html)（需要 Node.js 22+）。

### Python SDK（统一协议 v3.1）

官方配套 Python SDK（`mengka_sdk`），支持 HTTP、正反向 WebSocket 与托管 IPC，与 Node.js SDK 共享同一套 376 项 v3.1 统一契约。

下载 [最新 Python SDK ZIP](https://github.com/Carlor-Official/Mengka/raw/refs/heads/main/sdk/releases/mengka-python-sdk.zip) 与 [SHA256 校验文件](https://github.com/Carlor-Official/Mengka/raw/refs/heads/main/sdk/releases/mengka-python-sdk.zip.sha256)，或查看 [Python SDK 源码](https://github.com/Carlor-Official/Mengka/tree/main/sdk/python)。详细文档见 [Python SDK 文档](https://mengka.net/development/python-sdk.html)（需要 Python 3.10+）。

## 数据与更新

- 运行数据保存在安装目录中的 `data`，更新前请备份数据与插件目录。
- 推荐使用管理台顶部的 **在线更新**（Windows 旧版 `mengka.exe` 在线更新至 `v3.6.0+` 将自动补齐并无缝交接至 `Mengka-Desktop.exe` 原生桌面端；无头命令行环境请使用 `mengka.exe --headless`）；手动更新时，程序与 `public` 静态资源需配套替换。
- 安装包不包含用户账号、运行数据库、日志或私钥。
- 管理员密码、插件令牌和登录缓存请妥善保管，不要公开分享。

## 常见问题

<details>
<summary><strong>管理页面无法打开</strong></summary>

Windows 桌面版直接通过客户端窗口访问；命令行或服务器远程部署时确认框架已启动，检查防火墙与反向代理配置（代理需支持 WebSocket）。

</details>

<details>
<summary><strong>账号登录失败</strong></summary>

检查账号协议配置与密码，根据页面提示完成验证。查看账号日志确认失败原因，避免反复提交验证码。

</details>

<details>
<summary><strong>插件无法连接或看不到账号</strong></summary>

检查连接方式、地址、令牌及插件运行状态。托管 IPC 插件需在 `mengka-plugin.json` 清单中声明对应接口和事件权限。

</details>

## 下载与反馈

- 安装包：[GitHub Releases](https://github.com/Carlor-Official/Mengka/releases/latest)
- 插件市场：[官网插件市场](https://mengka.net/plugins.html) · [插件发布指南](https://mengka.net/development/publish-to-market.html)
- 使用与开发：[官网文档](https://mengka.net/guide/) · [API 参考](https://mengka.net/api/)
- Bug 与建议：[提交 Issue](https://github.com/Carlor-Official/Mengka/issues)
