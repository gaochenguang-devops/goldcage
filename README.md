<h1 align="center">GoldCage · 金丝笼</h1>

<p align="center">
  <b>给 Claude 一只金丝笼。</b>在 Docker 里运行的隔离 Linux 桌面，内置 Claude 桌面版和浏览器，支持 Claude Code 与 Codex CLI。<br>
  全部流量经宿主机代理，代理一断就断网；每台安装身份随机；一台电脑可以多开。
</p>

<p align="center">
  <a href="LICENSE"><img alt="许可：PolyForm Noncommercial 1.0.0" src="https://img.shields.io/badge/license-PolyForm%20Noncommercial%201.0.0-b03a2e"></a>
  <img alt="宿主机：macOS / Windows" src="https://img.shields.io/badge/host-macOS%20%7C%20Windows-5c1022">
  <img alt="架构：arm64 / amd64" src="https://img.shields.io/badge/arch-arm64%20%7C%20amd64-5c1022">
  <img alt="运行在 Docker Desktop" src="https://img.shields.io/badge/runs%20on-Docker%20Desktop-c9a24a">
</p>

<p align="center">
  <a href="#快速部署">快速开始</a> ·
  <a href="docs/deployment.md">部署与升级</a> ·
  <a href="docs/studio.md">原生桌面与 Studio</a> ·
  <a href="CHANGELOG.md">更新记录</a> ·
  <a href="docs/development.md">开发规划</a> ·
  <a href="docs/development-steps.md">开发步骤</a> ·
  <a href="docs/architecture.md">技术架构</a> ·
  <a href="#一机多开多个账号">一机多开</a> ·
  <a href="docs/architecture.md#10-安全模型与已知限制">已知限制</a> ·
  <a href="https://jidouqie.github.io/goldcage/">项目主页</a>
</p>

> [!IMPORTANT]
> **本方案免费、源码公开。**

<table>
<tr>
<td width="33%" valign="top"><b>开箱即用</b><br>内置 XFCE 双面板与 Studio。Claude Code 首次打开时确认安装，VS Code 和 Codex CLI 随镜像预装。</td>
<td width="33%" valign="top"><b>只走代理</b><br>sing-box TUN 接管全部流量和 DNS，没有直连出口；代理断开就断网，不会退回直连暴露真实 IP。</td>
<td width="33%" valign="top"><b>环境统一</b><br>洛杉矶时区、美区英文环境，Chrome 锁定英文；容器里看不到真机的 Wi‑Fi、蓝牙和硬件信息。</td>
</tr>
<tr>
<td valign="top"><b>每台身份随机</b><br>主机名、硬件身份、machine-id 首次启动时随机生成，像真实的商用电脑，之后不再变化。</td>
<td valign="top"><b>一机多开</b><br>每套有独立的端口、数据卷和上游代理，可以各登录一个账号。</td>
<td valign="top"><b>重活交回宿主机</b><br>可选的 hostrun 把编译、转码等重任务交给宿主机执行，发挥真机性能。</td>
</tr>
</table>

> [!NOTE]
> GoldCage 防的是 Claude 和它打开的网页通过常见途径读到你电脑的硬件、网络和地区特征，它不是防御恶意代码的沙箱。开启 hostrun 后，容器对宿主机有完整的 shell 权限；网页桌面默认不需要登录。部署前请先读 [已知限制](docs/architecture.md#10-安全模型与已知限制)。

## 为什么选择 GoldCage（对比传统虚拟机）

传统方案通常把 Claude 塞进 Parallels / VMware / UTM 等完整虚拟机里，但存在三个老大难问题：**磁盘与内存占用极大、无法发挥宿主机真实硬件性能、且容易因手动装中文环境/代理配置疏漏暴露环境特征**。GoldCage 从架构上解决了这三点：

| 维度 | 传统虚拟机方案 | GoldCage（Docker 隔离大脑 + 宿主机身体） |
|---|---|---|
| **空间与内存占用** | 动辄占用 30–60 GB 磁盘，且常驻切走大块内存 | 镜像仅 ~5.7 GB，CPU/内存按需动态占用，空闲极低，数据卷 `external: true` 防误删 |
| **算力与硬件性能** | 受限于虚拟化层，编译、渲染、本地工具严重缩水 | 通过内置 `hostrun` + 目录映射（`/workspace/*`、`/skills`），重活直接交给物理机 100% 满血跑 |
| **网络与 DNS 防泄漏** | 依赖手工设代理，易遗漏裸 TCP/UDP/DNS 或分流直连 | 独立 `sing-box` TUN 透明网关接管全流量与远端 DoH，无明文代理变量，**宿主机断代理自动硬断流（Kill-Switch）** |
| **环境纯净度** | 容易残留中文输入法、浏览器同步中文、错误时区 | 锁死 `America/Los_Angeles` / `en_US.UTF-8`、无输入法进程、Chrome 策略锁纯英文并禁偏好同步、无真机 DMI/MAC/WiFi/蓝牙、每台独立随机的主机名、硬件身份和 `machine-id` |
| **应用与维护** | 手工设置启动器和升级 | 提供原生快捷栏、Studio 与 CLI 入口；应用更新和桌面重建分开操作 |

## 原生桌面

### v2.22.0 · 桌面快捷键和浏览器

在 Linux 桌面中，`Ctrl + Tab` 和 `Alt + Tab` 都能切换应用窗口，加入 `Shift` 可反向切换。网页和 HTML 文件默认使用 Google Chrome，仅安装 Chromium 时使用 Chromium。外层浏览器可能会截获快捷键，详见[桌面设置](docs/studio.md#桌面设置)。

### v2.21.0 · SSH 分屏与命令收藏

在 SSH 终端点「分屏」，选择当前主机或另一台已保存的服务器，左右或上下并排操作。每个分屏都有独立的命令历史和日志导出入口。点「命令」可以收藏或填入单行命令，核对后按回车执行。[会话操作说明](docs/studio.md#ssh-分屏与命令收藏)

![SSH 双会话演示](docs/assets/studio-ssh-split.png)

### v2.20.2 · 工作台精简

移除独立监控页和进程排行。首页仍显示 CPU、内存与存储概览，可在布局设置中隐藏。

### v2.20.1 · 日夜欢迎卡片

工作台白天显示晨光插画，夜晚显示月夜插画。切换时问候语、日期与下方内容保持原位。

### v2.20.0 · GoldCage SSH

在 SSH 页拖动「透明度」，工作台和 SSH 窗口会同步调整背景。日夜模式切换时，终端会同步更新文字和光标颜色。

按 `Ctrl + 0` 打开已保存的服务器列表。点「新建连接」填写参数并保存，列表会自动刷新。可按分组筛选，或搜索名称、主机、用户。主机信息在左侧，右侧的紧凑按钮排成一行，依次为 SSH、SFTP、SFTP 终端、检测连接、端口转发、编辑和删除。

点「SSH」在工作台自带的多标签窗口登录，支持复制粘贴、断开确认和重连，点「SFTP」打开图形文件管理器，点「SFTP 终端」使用命令行。支持密码、私钥、SSH Agent、跳板机和三种端口转发。[使用说明](docs/studio.md#ssh-连接管理)

![SSH 连接管理](docs/assets/studio-ssh.png)

### v2.15.0 · 日夜切换

按 `Ctrl + D` 切换日夜模式。工作台预加载两套主题并淡出旧画面，XFCE 在后台同步。连续点击以最后一次选择为准。

### v2.14.0 · Git 管理中心

按 `Ctrl + 2` 选项目，再按 `Ctrl + G`。可以克隆仓库、对比文件、按文件暂存、提交、查看历史、储藏改动和同步 origin。提交前核对全部暂存文件，推送前核对远程地址与分支。[使用步骤和限制](docs/studio.md#git-管理中心)

![Git 管理中心](docs/assets/git-center.png)

### v2.13.1 · 壁纸兼容修复

旧版桌面保存在 `/config/Pictures/moonlit-goldcage.png` 的内置壁纸副本现在可随日夜模式切换，个人壁纸仍会保留。

### v2.13.0 · 日夜壁纸与白天透明度

在 Studio 按 `Ctrl + D`，白天显示日出，夜晚和轻量模式显示月夜。使用自定义壁纸的工作区会保留原图。白天的边栏、卡片和首页横幅更通透，原来的透明度设置继续生效，可按 `Ctrl + 5` 调整。

![白天模式与日出壁纸](docs/assets/studio-daylight.png)

### v2.12.0 · 分支、标签与工作树

按 `Ctrl + 2`，在「项目」选择本地分支或标签。想测试旧版又不打断正在做的修改，可以选中标签后直接点「新建工作树」，在另一个目录里启动编辑器或终端。[操作说明](docs/studio.md#分支与标签)

![从标签创建独立工作树](docs/assets/studio-git-refs.png)

### v2.11.1 · 统一工具链

按 `Ctrl + 8`，在同一个列表中管理 Node.js、Go、Python、Java 和 Maven。左边显示当前版本，右边选择要安装或切换的版本。使用 Maven 前请先启用 Java。所有工具统一安装到 `~/.local/share/goldcage/sdk/<架构>/<工具>/<版本>/`。旧版 Node.js 自动迁移，保留当前版本和下拉框里的回退选项。

![工具链面板](docs/assets/studio-toolchains.png)

首次安装会下载并校验二进制包。已安装版本可离线切换，新 Bash 终端会加载环境变量。重建桌面时请复用同一个 `/config`。[配置与使用](docs/studio.md#持久化工具链)

### v2.6.1 · AI 工具面板

**Claude Desktop** 是桌面应用，**Claude Code CLI** 是终端命令。两者分开安装，桌面的 Claude Code 快捷方式也可用于首次安装。面板分别显示两者的状态。新版容器启动时会修复 root 创建的 `/config/.cache` 目录归属，解决创建安装暂存目录时报 `EACCES` 的问题。

在 Studio 按 `Ctrl + 7`，选择项目目录，查看 Codex 和 Claude Code 的本地版本与可执行文件路径。点击「在终端启动」从选中目录运行工具。Claude Code 未安装时可选择「开始安装」，下载前需在终端确认。

![AI 工具面板](docs/assets/studio-ai.png)

已有安装需重建桌面镜像与容器，保留配置卷。版本检查可离线运行，不验证账号或在线服务。详见[工作台说明](docs/studio.md#ai-工具面板)。

### v2.5.1 · 桌面透明度与中英切换

点击顶栏的 **中文 / English** 切换 Studio 语言。按 `Ctrl + 5` 调节透明度，透过窗口看到壁纸或后方应用。最高档保留 15% 底色，截图或共享屏幕时请留意后方内容。桌面滚轮不再切换工作区，浅色主题下未选中的图标文字使用透明底色。

![中文工作台与桌面透视](docs/assets/studio-transparent.png)

### v2.5.0 · 自定义透明度与首页布局

在工作台按 `Ctrl + 5` 打开 Settings。拖动 **Glass transparency** 预览底色变化。展开 **Dashboard layout**，勾选要显示的区域，点击上下箭头调序，再点 **View dashboard** 查看结果。设置自动保存，透明度和布局可以分别重置。

![透明度和首页布局设置](docs/assets/studio-layout.png)

已有安装需重建桌面镜像与容器，保留配置卷。新版透明度依赖 XFWM 窗口合成。详见[工作台说明](docs/studio.md#首页个性化)。

### v2.4.2 · 英文工作台

Studio 的页面、命令搜索和离线更新记录已改为英文。按 `Ctrl + K` 搜索 `Projects` 或 `Release notes`。侧栏和目录采用线条图标，首页保留 CPU、内存和磁盘曲线，停止采集和展示带宽。升级时重建桌面镜像与容器，保留原数据卷。

### v2.4.1 · 工作台毛玻璃主题

按 `Ctrl + D` 在晨光和夜色之间切换。柔光背景透过侧栏、工具栏和卡片显示，不会采集或模糊其他窗口。已有安装需重建桌面镜像和容器，保留原数据卷。

| 白天 · 晨光玻璃 | 夜晚 · 夜色玻璃 |
| --- | --- |
| ![白天模式](docs/assets/studio-day.png) | ![夜晚模式](docs/assets/studio-dusk.png) |

### v2.4.0 · 项目卡片与分支状态

在工作台按 `Ctrl + 2` 进入项目页。当前项目高亮显示，旁边优先列出收藏，再列最近使用的目录。点击卡片可切换工作树或项目，再启动编辑器或终端。分支领先和落后数量来自本地上游记录，更新远端引用后点击「刷新」。已有安装需重建桌面镜像和桌面容器，保留原数据卷。

![项目卡片与 Git 状态](docs/assets/studio-projects.png)

### v2.3.0 · Studio 3.5

首页可直接切换最近项目，在选定目录启动编辑器、终端和 AI 工具。资源卡显示最近 48 次使用率采样，服务卡可刷新并打开本地网页。已有安装需重建桌面镜像并重建桌面容器，保留原数据卷。

工作台右上角可以一键切换，也可以在工作台内按 `Ctrl + D`。打开「桌面设置」可预览白天、夜晚和轻量三种外观。工作台记住上次选择，保留自定义壁纸和个人终端配色。

### 工作树与更新记录

已修复远程桌面下拉列表点击后立即收起的问题。点击展开，选择项目、工作树或协议，按 `Esc` 可取消。

打开工作台，点击首页版本按钮或侧栏「更新记录」，也可以按 `Ctrl + 6`。页面按版本列出新增功能和使用方法，离线可读。查看[更新记录实拍](docs/assets/release-notes.png)。

在「项目」选中已有提交的 Git 仓库，点击「新建工作树」，即可在独立目录处理另一条分支。原目录中尚未提交的改动保留在原处。详见[工作树操作](docs/studio.md#git-工作树)。

### Studio 3.5

按 `Ctrl + Alt + G` 打开工作台。首页可查看当前项目的 Git 状态和本地端口，点击「All projects」或「All」进入详情。按 `Ctrl + K` 搜索应用、项目、页面或目录。窄窗口会自动收起侧栏文字。夜晚横幅沿用月夜壁纸，白天使用晨光插画。

上方截图来自隔离测试容器。

默认布局使用 XFCE 自带的双面板。鼠标移到底边中央可唤出快捷栏，直接打开文件管理器、浏览器、终端、Claude 或 Codex，不必常驻工作台。`Super + 方向键` 分屏，`Ctrl + Alt + K` 搜索应用，`Ctrl + Alt + E` 打开代码目录。

构建 VS Code 时默认并行下载，支持复用已完成的分段。网络较慢或代理限制并发时，参见 [构建排查](docs/deployment.md#vs-code-构建慢怎么办)。

**第一次使用**请看[部署指南](docs/deployment.md#首次部署)；**已经安装旧版**请看[原地升级](docs/deployment.md#升级已有实例)。只想调整桌面和画质？看[Studio 使用说明](docs/studio.md)。

## v1.1.0 · 桌面连接检查

`gc doctor` 可识别 Docker 网络和代理隧道的 IPv4 网段重叠。遇到浏览器空响应时，参照[部署排查](docs/deployment.md#桌面返回空响应)检查独立子网设置。在宿主机运行 `python3 tools/desktop-test/preview.py --port 3100` 验证预览页和 WebSocket，正式桌面的默认端口为 3000。

## 开发者常用操作

| 想做什么 | 操作 |
|---|---|
| 了解当前版本 | 工作台内按 `Ctrl + 6` 查看本版和历史更新 |
| 继续上次开发 | 按 `Ctrl + Alt + G` →「项目」，选择收藏或最近目录，查看 Git 改动，启动 VS Code、Codex 或 Claude Code |
| 预览本地网页 | 启动开发服务器后，打开「服务」，按端口找到对应进程，选择 HTTP 或 HTTPS，点击「预览」 |
| 排查端口占用 | 在「服务」点击「刷新」，查看监听地址和可见的进程名、PID |
| 检查开发环境 | 在桌面终端运行 `gc doctor`，自动化脚本可用 `gc doctor --json` |

「服务」仅在容器内预览，不会向宿主机发布端口。TCP 列表也包含数据库等非网页服务。详见[使用示例](docs/studio.md#本地服务)和[更新记录](CHANGELOG.md)。

## 特性一览

- **VS Code 与 Codex 更新**：桌面双击 **Update Codex & VS Code**。可用 `box-dev-update --check` 只检查版本，[查看单独更新命令](docs/deployment.md#开发工具更新)。
- **性能模式**：工作台 → 桌面设置，选择低配置（30 FPS）或高性能（60 FPS）。拖动与采样即时调整，重启桌面容器后切换串流参数。默认跟随部署配置。
- **Studio 3.5**：右键置顶应用，在「项目」收藏常用目录、查看 Git 分支和改动，再从选中目录启动编辑器、Codex、Claude Code 或终端，或进入「更新中心」确认更新及回退。详见 [工作台说明](docs/studio.md)。
- **Studio 快速启动**：`Ctrl + Alt + G` 打开工作台，首页按 `5` 启动 Codex CLI，按 `6` 用 VS Code 打开 `/workspace/code`。Codex 优先使用用户已安装的 CLI，否则直接使用镜像内置版。`Update Claude` 不更新 Codex。

- **开箱即用的 Claude 全家桶**
  - **Claude Desktop**：官方 Linux 桌面端（支持 `arm64` / `amd64`）
  - **Claude Code CLI**：首次打开时确认安装，桌面快捷方式带 `--chrome` 参数
  - **Claude Duet**：桌面独立 Web App 入口（`https://claude.ai/duet`）
  - **Google Chrome + 官方 Claude 插件**：通过 Chrome 托管策略（`ExtensionInstallForcelist`）自动预装官方 **Claude in Chrome** 插件（`fcoeoabgfenejglbffodgkkbkcdhcgfn`）并随 Chrome 自动保持最新
  - **一键升级（`Update Claude`）**：桌面图标 / 应用菜单 / 终端 `box-update` 同步检查升级 Claude Desktop、Claude Code CLI、Chrome 及插件托管策略
- **零泄漏透明全局代理 + 断流保护（Kill-Switch）**
  - 独立 `net` sidecar（`sing-box` TUN）接管全部出站流量与 DoH DNS，容器内无需暴露明文 `HTTP_PROXY` 环境变量
  - 强制锁死 `/etc/resolv.conf` 走 `tun0` 远端 DoH，防止裸 DNS 泄漏
  - 无 `direct` 兜底出站：宿主机代理异常中断时，容器直接断网，**不会回退直连泄露真实 IP**
  - `desktop` 容器本身无 `NET_ADMIN` / `SYS_ADMIN` / `SYS_TIME` 权限，即便容器内使用 `sudo` 也无法改路由、绕过代理或篡改系统时钟
- **环境与显示优化**
  - 默认固定美国洛杉矶时区与美区英文环境（`America/Los_Angeles` / `en_US.UTF-8`）
  - 每台安装首次启动时随机生成主机名、硬件身份（厂商、型号、序列号、UUID）和 `machine-id`：取值像真实的商用电脑，存在数据卷里不再变化，不同安装之间互不相同
  - 桌面会话启动前清掉容器配置用的环境变量，桌面里的程序看到的是普通桌面的环境
  - Retina 屏通常用 `BOX_SCALE=2`，1080p 屏可用 `1`。默认多线程 H.264、4:2:0、目标 60 FPS；可在 `.env` 调整串流参数，实际帧率取决于负载。
- **一机多开**：同一台电脑可以同时运行多套，每套有独立的端口、数据卷（可以各登录一个账号）、主机名、硬件身份和上游代理，见下文"一机多开"

---

## 目录结构

```text
goldcage/
├─ CHANGELOG.md                 更新记录与升级提示
├─ compose.yaml                 容器编排（net 透明代理网关 + desktop 桌面）
├─ compose.dmi.yaml             DMI 硬件信息伪造覆盖层（按需自动启用）
├─ LICENSE                      许可证：PolyForm Noncommercial 1.0.0（禁止商用）
├─ .env.example                 环境变量模板（复制为 .env 使用）
├─ proxy/
│  ├─ sing-box.json.example     sing-box 透明代理配置模板（复制为 sing-box.json）
│  └─ resolv.conf               只读 DNS 配置（配合 tun0 走远端 DoH）
├─ desktop/                     桌面镜像 Dockerfile 与初始化 / 工具脚本
│  └─ keysync/                  GTK 输入法模块源码（防中文丢字，构建镜像时编译）
├─ docs/
│  ├─ index.html                项目主页（可用 GitHub Pages 发布：Settings → Pages → main 分支的 /docs）
│  ├─ assets/                   项目形象素材与原生桌面实拍
│  ├─ deployment.md             新装、旧版升级、备份与验收
│  ├─ studio.md                 XFCE、Studio、Codex、串流与快捷键
│  ├─ architecture.md           技术架构、隔离做法与已知限制
│  └─ input-drop.md             中文输入丢字的原因、证据与修复
├─ tools/
│  ├─ desktop-test/             独立 XFCE 会话回归测试
│  └─ input-repro/              丢字复现与回归测试工具（在桌面容器里运行）
├─ mac/                         macOS 双击脚本（start / stop / update / check / config / rebuild）
└─ windows/                     Windows 双击脚本与 .wslconfig 示例
```

---

## 快速部署

> **仅首次安装**：先启动 Docker Desktop，在 Windows 双击 `windows\start.bat`，在 macOS 双击 `mac/start.command`。若选择脚本方式，无需再手动复制模板或重复构建。已有配置请先阅读[升级指南](docs/deployment.md#升级已有实例)。

### 1. 环境要求

- **macOS**（Apple Silicon / Intel）或 **Windows 10/11 64 位**（WSL 2）。主要在 macOS（Apple 芯片）上测试；Windows 脚本已在 Windows 11 + Docker Desktop 4.55（WSL 2）上实测。
- 建议宿主机内存 **16 GB+**，Docker Desktop 默认推荐分配 **10 核 CPU / 8 GB 内存**（容器 `MEM_LIMIT=6g` 留出 2 GB 余量防 OOM；按需动态占用），磁盘剩余 **15 GB+**
- 已安装 **Docker Desktop** 和本机代理软件（Clash / Mihomo / sing-box / Karing 等支持 SOCKS5 的客户端）
- 本机浏览器建议使用 **Chrome** 或 **Edge**

> **拉取镜像提示**：如果宿主机网络无法直连 `lscr.io` / `ghcr.io`，请在 **Docker Desktop → Settings → Resources → Proxies** 中填写本机代理地址后重启 Docker Desktop。

### 2. 配置代理（必做）

复制模板文件并填入你宿主机代理的端口。这个端口需要**同时支持 SOCKS5 和 HTTP**（即"混合端口"，Clash / Mihomo、Karing、v2rayN 等软件的默认端口就是）：运行时容器的全部流量经 SOCKS5 走代理，构建镜像时的下载经 HTTP 走代理。建议在代理软件中使用全局模式，避免国内域名被分流直连。如果你的软件把两种协议分在两个端口，下面第 1 步填 SOCKS5 端口，第 2 步填 HTTP 端口。原因和其他代理情况见 [docs/architecture.md](docs/architecture.md) 的"代理协议"一节。

```bash
cp .env.example .env
cp proxy/sing-box.json.example proxy/sing-box.json
```

1. 编辑 `proxy/sing-box.json`，将 `outbounds[0].server_port` 改为你的宿主机 SOCKS5 代理端口（例如 `7890`）：
   ```json
   "outbounds": [
     {
       "type": "socks",
       "tag": "upstream-proxy",
       "server": "host.docker.internal",
       "server_port": 7890,
       "version": "5"
     }
   ]
   ```
2. 编辑 `.env`，将 `PROXY_URL` 设为 HTTP 代理地址，只有混合端口才与上一步相同（构建镜像时用 HTTP 协议访问）；如需在容器内直接操作宿主机的 skill 库、桌面、下载或代码目录（并由 `hostrun` 自动换算到宿主机满血执行），按需配置以下映射（全部支持自定义目录）：
   ```env
   PROXY_URL=http://host.docker.internal:7890
   # 可选：自定义宿主机目录映射（容器内统一挂载在 /skills 与 /workspace/*）
   SKILLS_DIR=/Users/yourname/.agents/skills
   DESKTOP_DIR=/Users/yourname/Desktop
   DOWNLOADS_DIR=/Users/yourname/Downloads
   CODE_DIR=/Users/yourname/code
   ```

> **macOS 快捷方式**：首次直接双击 `mac/start.command` 时，如果未创建 `.env` 和 `proxy/sing-box.json`，脚本会自动从模板复制并询问代理：代理软件在这台电脑上时只填端口；代理在局域网另一台电脑上时填 `IP:端口`（那台电脑的代理要开启"允许局域网连接"）。填完会当场测试能不能连通，再询问共享目录。
> 若 macOS 15+ 提示无法打开下载的脚本，可在项目目录执行一次：`xattr -dr com.apple.quarantine .`
>
> **Windows 快捷方式**：首次双击 `windows\start.bat` 时，脚本同样会从模板生成配置、询问代理（填法同上）并当场测试，再询问数据目录，并按 Windows 的显示缩放设置 `BOX_SCALE`：200% 及以上用 2，其余用 1。启动完成后，用 Chrome（没有时用 Edge）的独立应用窗口打开桌面并最大化。代理软件请用全局模式：规则模式下国内网站会直连，暴露真实 IP，双击 `windows\check.bat` 可以看到两个出口是否一致。
>
> **桌面图标**：第一次启动成功后，脚本会在桌面放一个「GoldCage 金丝笼」图标（Mac 上是一个小程序，Windows 上是浏览器快捷方式）。双击它直接用 Chrome（Windows 上没有 Chrome 时用 Edge）的独立窗口打开 `http://127.0.0.1:3000`，不经过脚本。容器常驻后台，所以请把 Docker Desktop 设成开机自启（Settings → General → Start Docker Desktop when you sign in）。端口或项目位置变了，下次启动会自动更新图标；把图标删掉后，脚本不会再放回来。

### 3. 构建并启动

手动部署时，先在 `.env` 里给 `BOX_HOSTNAME` 填一个像真实电脑的名字（例如 `maya-desktop`，不要用别人也会用的固定值）。双击 `mac/start.command` 会自动生成。

```bash
docker volume create desktop_config   # 数据卷，名字与 .env 的 DATA_VOLUME 一致；仅首次需要
docker compose build
docker compose up -d
```

硬件身份和 machine-id 在容器首次启动时自动生成，不用手动设置。

> 手动部署不会自动启用 DMI 覆盖层。Docker Desktop for Mac 的虚拟机没有 DMI，不需要它；其他环境可以照 `mac/start.command` 里的检测逻辑，把 `compose.dmi.yaml` 复制为 `compose.override.yaml`。

启动完成后，用 Chrome / Edge 打开：

```text
http://127.0.0.1:3000
```

> 只能用 `127.0.0.1` 或 `localhost` 打开：网页客户端需要浏览器的安全上下文，换成其他地址的 HTTP 会提示需要 HTTPS。
>
> `compose.yaml` 固定了默认项目名 `goldcage`。同一台电脑上不要在另一个目录再启动一份，否则会替换掉正在运行的那套容器。需要多套并存时，用 `mac/new-instance.command` 或下文"一机多开"的方式。

---

## 启动与升级验收

双击启动脚本将核对本实例的端口映射、网页 HTTP 200 与 XFCE 会话。新版镜像包含 `box-ready` 自检，旧镜像可继续使用但会提示升级。超时或端口冲突不再自动打开网页。重建前请保存工作；备份范围、回滚条件和诊断命令见[部署指南](docs/deployment.md#重建保护与诊断)。

## 日常操作入口

| 操作 | 桌面内操作 | Mac 脚本 | Windows 脚本 | 命令行 |
|---|---|---|---|---|
| 启动桌面（已经在运行就直接打开窗口；有多套时会让你选一套或全部） | — | 双击 `mac/start.command`，之后也可以双击桌面图标 | 双击 `windows\start.bat`，之后也可以双击桌面图标 | `docker compose up -d` |
| 停止桌面（同上） | — | 双击 `mac/stop.command` | 双击 `windows\stop.bat` | `docker compose stop` |
| **新建一套（多开）** | — | 双击 `mac/new-instance.command` | — | 见下文"一机多开" |
| **一键升级 Claude 全家桶** | 双击桌面 **`Update Claude`** | 双击 `mac/update.command` | 双击 `windows\update.bat` | `docker compose exec -u root desktop box-update` |
| 开发环境诊断 | 桌面终端运行 `gc doctor` | — | — | `docker compose exec -u abc desktop gc doctor --json` |
| 隐私与网络出口自检 | 终端运行 `box-check` | 双击 `mac/check.command` | 双击 `windows\check.bat` | `docker compose exec -u root desktop box-check` |
| 修改共享 / 数据目录 | — | 双击 `mac/config.command` | 双击 `windows\config.bat` | 编辑 `.env` |
| 更新镜像：更新了项目代码、改了 `desktop/` 后，或者想换上最新的底座（平时启动不会自动更新） | — | 双击 `mac/rebuild.command`（命名卷自动备份，`DATA_DIR` 需自行备份；有旧镜像时可回滚；`--check` 构建并检查但不停止桌面） | 双击 `windows\rebuild.bat`（备份并校验 `/config`，切换失败时尝试恢复旧镜像） | `docker compose build --pull` 后 `docker compose up -d` |

Mac 脚本也可以在终端里带实例名运行，例如 `mac/start.command work`、`mac/rebuild.command --check work`。命令行方式操作某一套时，加上项目名和它的 env 文件：`docker compose -p goldcage-work --env-file .env --env-file instances/work/.env <命令>`。

---

## 开发环境诊断

在新版桌面终端运行 `gc doctor`，可检查 Git、VS Code 和 Codex 命令是否可用，查看用户目录和代码目录的权限、剩余空间以及 XFCE 会话状态。未升级镜像时，在项目根目录运行 `python3 desktop/root/usr/local/bin/gc doctor`。请用日常开发账号运行，避免 root 权限掩盖目录问题。

- **错误**表示缺少必要命令或目录权限不足。目录检查使用系统权限查询，不会创建测试文件。
- **提醒**包括剩余空间低于 2 GiB、以 root 运行或桌面会话未就绪。会话问题可用 `box-ready --session` 进一步定位。
- **信息**包括可选工具安装情况和 hostrun 默认配置是否存在。诊断不联网、不执行安装器、不验证账号登录或 SSH 连通性。

自动化脚本可使用 `gc doctor --json` 读取 `errors`、`warnings` 和 `checks`。每条检查包含 `id`、`label`、`status`、`detail`。存在错误时退出码为 1，只有提醒或信息时为 0。

## 一机多开（多个账号）

同一台电脑可以同时运行多套 GoldCage。每套互相独立：
- **数据卷**：登录状态、Chrome 资料、Claude Code 各存各的，可以各登录一个账号；
- **端口**：默认实例用 3000，新实例从 3100 起自动分配，浏览器里分别打开；
- **身份**：主机名、硬件身份、machine-id 各自随机生成；
- **上游代理**：每套有自己的 `sing-box.json`，可以指向宿主机上不同的 SOCKS5 端口。

**工作目录隔离**。新安装及通过 Mac 脚本新增的实例默认开启 `SCRATCH_BY_PROJECT=1`。未指定宿主机目录时，代码、桌面、下载和 Skills 分别使用当前 Compose 项目的命名卷。例如，默认实例使用 `goldcage-scratch-code`，work 实例使用 `goldcage-work-scratch-code`。显式配置或继承同一个 `CODE_DIR` 时，两个实例仍共享该目录。需要单独存放时，在实例配置里写入 `CODE_DIR=` 并开启工作卷隔离。

**旧安装升级**。原配置没有这个变量时仍使用旧的 `scratch-*` 卷。开启前请先备份这些卷，确认每个实例需要的文件，再分别复制到新卷。开关非空即启用，留空恢复旧卷名。修改根配置会影响继承该配置的实例。切换卷名不会自动迁移数据，`docker compose down -v` 会删除这些工作卷。

**新建**：双击 `mac/new-instance.command`，输入名字（例如 `work`），再确认这套用哪个代理（本机端口或局域网的 `IP:端口`），它会生成 `instances/work/` 下的配置并启动。新实例使用 支持多个 `--env-file` 的 Docker Compose 分层读取配置：先读根目录 `.env`，再读 `instances/work/.env`。共享目录、缩放、内存、镜像等跟随根配置。只想调整 work 的内存，就在实例文件中添加 `MEM_LIMIT=4g`，删除该行恢复继承。更改后用下方命令重建容器（会中断该实例会话）：

```bash
docker compose -p goldcage-work --env-file .env --env-file instances/work/.env up -d
```

端口、主机名、数据卷、数据目录、代理配置和构建代理独立，勿删除这六项；`DATA_DIR=` 表示使用独立卷。旧实例不自动迁移：没有 `INHERIT_DEFAULTS=1` 时，脚本仍只读取实例文件，手动命令也请省略第一个 `--env-file .env`。如需迁移，先备份实例配置，确认六项完整，再添加标记并删除想继承的通用设置。

构建需启用 BuildKit。sing-box 固定在 `compose.yaml` 的 net.image；升级时修改版本并验证代理配置。

**内存**：每套空闲时约占 1–2 GB，打开 Claude 和 Chrome 后会更多。每多开一套，建议在 Docker Desktop 里多分配 4–6 GB，并按需调低各套 `.env` 里的 `MEM_LIMIT`。

**删除一套**（会永久删除这套的登录状态等数据，先确认不再需要）：
```bash
docker compose -p goldcage-work --env-file .env --env-file instances/work/.env down
docker volume rm desktop-work_config
rm -r instances/work
```

Windows 脚本暂时只管理默认实例，多开请用上面的命令行方式。每个账号都需要遵守 Anthropic 的使用条款。

---

## 首次使用

1. 打开 `http://127.0.0.1:3000`（端口按配置）。双击 **Studio**，在首页按 `1–6` 分别打开 Claude、Claude Code、浏览器、终端、Codex CLI 和 VS Code。
2. 打开 **Google Chrome**，托管策略会自动拉取安装官方 **Claude in Chrome** 插件，登录后即可使用。
3. 按需登录 Claude 和 Codex。Codex CLI 的默认工作目录为 `/workspace/code`；若要编辑宿主机项目，请先配置 `CODE_DIR`。
4. 运行一次自检（`box-check`），确认国内外出口 IP、DNS、时区与语言均符合预期。

---

## 可选进阶：对接宿主机满血性能（`hostrun`）

容器镜像已内置 `hostrun` 与一键对接工具 `box-hostrun-setup`（默认未激活，不影响纯隔离模式）。当需要让容器内的 Claude Code 把编译、视频硬件转码（`ffmpeg`）、本地工具等重活交给物理宿主机执行时，可按以下两步开启：

1. 在宿主机开启 SSH（macOS：**系统设置 → 通用 → 共享 → 远程登录**）。
2. 在容器终端运行：
   ```bash
   box-hostrun-setup --host-user <你的宿主机用户名>
   ```
   - 首次运行会在容器内生成独立 SSH 密钥并打印公钥；按提示将公钥追加到宿主机 `~/.ssh/authorized_keys` 后，再重跑一次 `box-hostrun-setup` 即可自动完成宿主机 `tmux` 环境快照、`/workspace/*` 与 `/skills` 路径映射、宿主机 skill 全量符号链接同步（`hostrun --sync`）、全局 `CLAUDE.md` 与 skill 写入和端到端自检。
   - **自定义目录映射**：如需挂载其他自定义目录，可在 `compose.yaml` 中添加挂载并在运行 `box-hostrun-setup` 时追加 `--map 容器路径=宿主机路径`（可多次指定）。
   - 如需读取宿主机钥匙串（如 `gh` / `lark-cli`），加 `--keychain on`。
   - 如只需限制宿主机可执行命令，可在宿主机 `authorized_keys` 对应公钥前加上 `restrict,command="<你的白名单脚本>"`。

---

## 安全与注意事项

- **持久化运行与关键数据防误删**：
  - `net` 与 `desktop` 均已配置 `restart: unless-stopped`，配合 Docker Desktop 开机自启，电脑重启后容器会自动拉起。
  - 数据卷（名字见 `.env` 的 `DATA_VOLUME`，含所有登录态、Chrome 资料、Claude Code、SSH 密钥、身份文件）已在 `compose.yaml` 设为 `external: true`，即使误执行 `docker compose down -v` **也不会删除该卷**。旧版本安装没有设置 `DATA_VOLUME` 时，沿用原来的 `claudebox-home`。
  - 如需备份数据卷到本机压缩包（把 `desktop_config` 换成你的卷名），或者直接用 `mac/rebuild.command`，它会备份命名卷（使用 `DATA_DIR` 时需自行备份宿主机目录）。备份前请保存工作并停止写入：
    ```bash
    docker run --rm -v desktop_config:/src:ro -v "$PWD":/bak alpine tar czf /bak/desktop_config-backup.tar.gz -C /src .
    ```
- **宿主机代理中断不会泄露 IP（Kill-Switch）**：`proxy/sing-box.json` 仅配置 `upstream-proxy` 出站且无 `direct` 回退；宿主机代理断开时容器会直接断网，待代理恢复后自动恢复连通。
- **切换网络时会短暂断网**：插拔网线、换 Wi‑Fi 时，部分代理软件（例如 Karing）会重启代理核心，容器会因此断网一两分钟，正在进行的 Claude 请求需要重发。网关已开启 DNS 乐观缓存，能让代理恢复后立即连通。修改 `proxy/sing-box.json` 后，用 `docker kill -s HUP goldcage-net-1` 热加载，不要重启 `net` 容器（会把桌面一起断网）。详见 [docs/architecture.md](docs/architecture.md)。
- **Skill 映射与创建规范**：
  - 宿主机 skill 库通过 `SKILLS_DIR` 读写挂载到容器 `/skills`，由 `hostrun --sync` 在 `~/.claude/skills/` 内自动建符号链接；**不要直接覆盖挂载 `/config/.claude/skills/`**（会覆盖内置 `claude-vm-hostrun` skill）。
  - 在容器内新建或安装 skill 时，一律放入 `/skills/<名字>/`（对应宿主机 `~/.agents/skills/<名字>/`）并执行 `hostrun --link-skill <名字>`，确保与物理机始终是同一份。
- **Claude Code「本地」模式入口**：
  - 需使用桌面上的 **`Claude`** 图标（Claude Desktop）里的 Code 标签页，或 **`Claude Code`** 终端；在 Chrome 网页版打开 `claude.ai/code` 会提示「本地（仅限桌面应用）」。
- **Chrome 纯英文环境与开机免弹窗**：
  - 已通过托管策略锁死 `en-US`、`ForcedLanguages: ["en-US", "en"]` 并禁用 Google `preferences` 偏好同步（防止登录 Google 账号后同步回中文）；同时已启用 `--password-store=basic` 避免刚开机弹出 GNOME Keyring 解锁授权框。
- **中文输入防丢字（keysync 模块）**：
  - 原因：键盘布局里没有的字（所有汉字）由 Selkies 临时绑到一个空闲 X 键码上，约 26 ms 后再按下这个键码。Chrome / Claude 桌面版通过 GTK 输入法上下文把按键换成文字，查的是 GTK 自己缓存的键码表；这份缓存要等程序主线程空下来才刷新。主线程一忙（Claude 桌面版同时跑着几个 Claude Code 会话时很常见），按键就按旧表翻译：这个字会丢掉，或者变成该键码上一次绑过的字。所以丢字时有时无，越是 Claude 正在输出时越容易出现。
  - 修法：镜像里编译并启用了一个很小的 GTK 输入法模块 `keysync`（`desktop/keysync/im-keysync.c`，环境变量 `GTK_IM_MODULE=keysync`）。按键时它直接向 X 服务器查询这个键码**当前**绑定的字符再提交，不依赖过期的缓存；其他按键原样交给 GTK 默认处理。它不是中文输入法，也不起任何进程。
  - 还有一种丢字：主线程卡顿过一次之后，Chrome 可能把轮换中的某个键码一直认成 Meta 修饰键，绑在这个键码上的字每次都丢。Selkies 让一个字一直占着同一个键码，所以表现为"总是那几个字打不进去，'的'却没事"。keysync 把这类字推迟到键抬起之后再提交，避开 Chrome 丢字的那段时间。
  - 效果：测试台里，主线程反复卡顿和卡顿之后的空闲输入都是 0 丢字、0 错字。测试台用的是 Google Chrome，Claude 桌面版的实际效果要靠日常使用确认；仍遇到丢字时，重启 Claude 桌面版即可清掉被认错的键码。详见 [docs/input-drop.md](docs/input-drop.md)。
  - 桌面启动时仍会预占 `keycode 8 / 93 / 197 / 202`（`30-user-setup`）。实测预占与否对丢字没有明显影响，保留只是为了少改动。
  - 只对 GTK 3 程序生效（Chrome、Claude 桌面版、xfce4-terminal 等）。密码框不经过输入法模块。
  - 排查经过、测试数据和回归测试方法见 [docs/input-drop.md](docs/input-drop.md)。
- **内存分配说明**：
  - Docker Desktop 与容器 `MEM_LIMIT` 均为**按需动态分配**（启动时仅占几十 MB～1-2 GB，不会直接吃满）。建议 Docker Desktop 虚拟机内存设 **8 GB**、`.env` 里 `MEM_LIMIT=6g`（留 2 GB 余量防虚拟机 OOM）；彻底退出 Docker Desktop 后内存会 100% 归还宿主机。
- **macOS `Cmd+W` 快捷键说明**：
  - macOS 原生菜单栏会优先拦截普通浏览器的 `Cmd+W`。建议把 `http://127.0.0.1:3000` 装成独立 App：Chrome 菜单 →「投射、保存和分享」→「将页面作为应用安装…」，在弹出的对话框里可以把名字改成 **`GoldCage`**。应用默认名字取自 `.env` 的 `UI_TITLE`（默认 `Desktop`：这个值在容器里也读得到，所以默认不用项目名；不在乎的话可以直接设成 `UI_TITLE=GoldCage`）。然后在 **系统设置 → 键盘 → 键盘快捷键 → App 快捷键** 中，单独给这个 App 把 `关闭窗口`（英文 `Close Window`）改绑为其他组合键（如 `⌃⌥⌘W`）；或在窗口模式下直接使用 **`Ctrl+W`**。
- **多块显示器**：浏览器窗口在 Retina 屏和普通屏之间拖动时，桌面的分辨率和界面大小保持不变。网页客户端把像素密度固定为 `BOX_SCALE`，普通屏上的画面是按 2 倍分辨率渲染后缩小显示，更清晰。
- **时区与地区**：默认锁定 `America/Los_Angeles` / `en_US.UTF-8`；若使用其他地区代理节点，可按需调整 `compose.yaml`、`desktop/Dockerfile` 与 `desktop/root/custom-cont-init.d/05-locale-proxy`。
- **容器限制**：
  - Claude Desktop 的 **Cowork**（需 KVM 嵌套虚拟化）在 Docker 容器内不可用，建议直接用桌面里的 **Claude Code** 替代。
  - Docker Desktop for Mac 无物理 GPU 直通，重度编译或视频硬件转码可通过 `hostrun` 交给物理宿主机执行。
  - 仅绑定 `127.0.0.1:3000`；如需额外开启网页登录密码，可在 `compose.yaml` 的 `desktop.environment` 中添加 `CUSTOM_USER` 和 `PASSWORD`。

---

## 许可证

本项目自己的代码、脚本、配置和文档，按 **[PolyForm Noncommercial License 1.0.0](LICENSE)** 授权（SPDX：`PolyForm-Noncommercial-1.0.0`）。这是"源码公开、禁止商用"的许可证，不属于 OSI 定义的开源许可证。

**允许（免费）：**
- 个人使用：个人学习、研究、实验、测试、爱好项目、私人娱乐，前提是没有预期的商业用途；
- 非营利机构使用：慈善组织、教育机构、公共研究机构、公共安全或卫生机构、环保组织、政府机构；
- 在上述用途范围内复制、修改、二次分发，但必须附上许可证全文（或其网址），并保留 LICENSE 开头以 `Required Notice:` 开头的版权声明行。

**不允许：**
- 任何商业用途。例如：公司或个人用它开展业务、拿它做付费服务或付费产品、把它或修改版出售或打包出售。公司内部用于业务也算商业用途。

需要商用授权，请先通过 GitHub 联系[项目维护者](https://github.com/jidouqie)。以上只是通俗说明，一切以 [LICENSE](LICENSE) 原文为准。

### 形象素材

`docs/assets/` 里的图片是「Claude 大小姐 · 金丝笼」形象，由 jidouqie 用 AI 生成，形象基于 B 站画师 ZipZipPipe 的「Claude娘」二创。这些图片不包含在上面的代码许可证里。

### 第三方软件

本仓库只包含 GoldCage 自己的脚本、配置和文档，不包含任何第三方程序。下列软件分别在构建、启动或用户确认安装时获取。它们各自遵循自己的许可证或服务条款，不受本项目许可证约束，也不因本项目而获得额外授权：
- LinuxServer.io 的 `webtop` 底座镜像，以及其中的 Selkies、XFCE、Debian 软件包；
- `ghcr.io/sagernet/sing-box`；
- Claude 桌面版、Claude Code（Anthropic）和 Claude in Chrome 插件；
- Microsoft Visual Studio Code（镜像预装，使用须遵守其许可条款）；
- OpenAI Codex CLI（镜像预装，首次使用需自行登录）；
- Google Chrome（arm64 上可能改装 Chromium）；
- GTK 等编译 keysync 模块时用到的系统库。

使用 Claude、Chrome 或 Codex 时，请遵守相应服务提供方的条款。
