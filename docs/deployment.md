# GoldCage 部署与升级

[项目说明](../README.md) · [桌面操作与快捷键](studio.md) · [技术架构](architecture.md)

**先判断你要做什么。** 宿主机指运行 Docker Desktop 的 Mac 或 Windows 电脑。文中的 `docker compose` 在宿主机的项目根目录运行；`box-` 开头的命令在浏览器里的 Linux 桌面终端运行。

| 你的情况 | 该做什么 |
|---|---|
| 第一次安装 | [首次部署](#首次部署) |
| 已经能打开旧版桌面，想用新版底栏、Studio、Codex | [升级已有实例](#升级已有实例)，不要覆盖原配置 |
| 只想换主题、调画质或登录 Codex | [按需调整](#按需调整)，无需重新构建镜像 |
| 想撤销改动 | [还原与排障](#还原与排障) |

## 首次部署

1. 准备 Docker Desktop（Windows 使用 WSL 2）、Chrome 或 Edge、可用的代理。建议宿主机内存至少 16 GB、磁盘空余至少 15 GB。模板的桌面内存上限为 6 GB，给 Docker 虚拟机预留额外余量。
2. **选择一种启动方式**。双击脚本会生成缺失的配置；使用手动方式则自行填写。已有实例不要重复复制模板。
3. 首次下载和构建可能需要较长时间。浏览器打开 `http://127.0.0.1:3000` 后，按[验收清单](#验收清单)检查。自定义端口以 `DESKTOP_PORT` 为准。

| 平台 | 在宿主机操作 |
|---|---|
| Windows | 解压项目，启动 Docker Desktop，双击 `windows\start.bat`。根据提示填写代理、选择数据目录。脚本会根据显示缩放设置 `BOX_SCALE`。 |
| macOS | 解压项目，双击 `mac/start.command`，按提示配置代理和数据目录。多实例时注意选择正确的实例。 |

### 手动部署

以下命令适用于**全新的默认实例**，在项目根目录执行。项目自带 `.env.example` 和 `proxy/sing-box.json.example`，不附带用户私有配置。

```sh
cp .env.example .env
cp proxy/sing-box.json.example proxy/sing-box.json
```

编辑以下配置。运行时走 SOCKS5，构建时用 HTTP；使用混合端口时两项才填同一端口。

| 位置 | 怎么填 |
|---|---|
| `proxy/sing-box.json` → SOCKS 出站的 `server_port` | 上游 SOCKS5 端口。宿主机代理地址使用 `host.docker.internal`。 |
| `.env` → `PROXY_URL` | 例如 `http://host.docker.internal:7890`，端口填 HTTP 代理端口。 |
| `BOX_HOSTNAME`、`DESKTOP_PORT` | 设置主机名和未占用的端口，默认端口 3000。 |
| `DATA_DIR`、`DATA_VOLUME` | 选用宿主机目录时填写 `DATA_DIR`；留空则使用命名卷。新模板卷名为 `desktop_config`。 |
| `CODE_DIR` | 可选。填宿主机项目目录的绝对路径，挂载到 `/workspace/code`；未填时不要把这里当作宿主机项目目录。 |

```sh
docker compose config --quiet
docker volume create desktop_config
docker compose build desktop
docker compose up -d
docker compose ps
```

卷名与 `DATA_VOLUME` 保持一致，若换了名字请替换示例值。手动方式与双击脚本的差异见 [README 快速部署](../README.md#快速部署)。

## 升级已有实例

**保存工作、确认数据位置并做好备份，再重建。** 重建会关闭桌面窗口。只点 `Update Claude`、刷新浏览器或重新启动旧容器，都不会把 `desktop/` 下的新代码加入旧镜像。

1. 在原项目目录核对 `.env`、`proxy/sing-box.json`、`compose.override.yaml` 和 `instances/`（如有）。保留这些文件和目录的备份。替换新版项目文件时不要用模板覆盖它们；保留原 Compose 项目名、挂载路径和卷名。旧安装未设置 `DATA_VOLUME` 时可能仍在用 `claudebox-home`。
2. 若需确认实际数据位置，在停止前运行 `docker compose ps -q desktop`，复制返回的容器 ID，在 `docker inspect 容器ID` 输出的 `Mounts` 中找 `Destination` 为 `/config` 的条目。只在本机查看，不要公开完整输出。多实例须先选对项目。
3. 备份数据时先停止对应桌面，宿主机目录模式复制整个 `DATA_DIR`（含隐藏文件）；命名卷模式参照 [README 备份示例](../README.md#安全与注意事项)，使用实际卷名和未占用的备份文件名。共享代码等目录需单独备份。不要把备份或登录数据提交到仓库。
4. 按下表选择重建方式。升级后若看起来像全新桌面，先核对 `/config` 挂载是否与原来相同，勿删除旧卷。

| 方式 | 操作与限制 |
|---|---|
| Windows | 双击 `windows\rebuild.bat`。先检查旧容器的 `/config` 与配置是否一致，构建及验收镜像，再备份数据、启动并自检。旧容器存在时保留原镜像供失败回滚。 |
| macOS | 双击 `mac/rebuild.command`。命名卷会备份到 `~/goldcage-backups/`，宿主机目录不会打包。能保留旧镜像时才可自动回滚镜像。`--check` 不停止桌面，但会构建并检查镜像。 |
| 手动 | 在原项目目录执行 `docker compose build --pull desktop`，成功后再执行 `docker compose up -d`。自行负责备份与回滚。 |

多实例不要对错误的项目运行默认命令。Mac 示例：`mac/rebuild.command work`。手动命令使用原来的项目名和环境文件，例如：

```sh
docker compose -p goldcage-work --env-file .env --env-file instances/work/.env ps
```

## 重建保护与诊断

- **Windows**：`rebuild.bat` 在用户主目录的 `goldcage-backups` 下为 `/config` 创建时间戳归档，支持命名卷和 `DATA_DIR`。写入 `.partial`，用 tar 读完整个目录清单后才改为 `.tar.gz`。请留出足够空间，避免将备份目录放在数据目录内。备份失败则不切换新容器，并尝试重启之前正在运行的桌面。若检测到旧 `claudebox` 项目，请先备份并完成迁移。
- **Mac**：`rebuild.command` 自动打包命名卷，不打包 `DATA_DIR`。`--check` 会构建并验收镜像，不停止桌面。两平台均不备份共享工作目录、项目配置或宿主机其他文件。
- **镜像回滚不等于数据还原**。重建脚本会为旧容器镜像保留独立的 `goldcage-recovery:...` 标签。新版切换失败时尝试恢复原镜像并重新检查。即使回滚成功，重建命令仍返回失败。没有旧容器时没有自动回滚来源。不自动解包或覆盖用户数据。归档可能包含登录凭据，请妥善保管并另行备份。
- **启动超时**：脚本约等待 5 分钟，超时不打开浏览器。先在宿主机检查 `docker compose ps` 和 `docker compose port net 3000`，映射应为 `127.0.0.1:实例端口`。若网页已返回 200 但仍未通过，在宿主机运行以下命令。仅新版镜像支持；输出缺失项时，先检查日志，勿直接清空数据。

```sh
docker compose exec -T desktop /usr/local/bin/box-ready --session
docker compose exec -T desktop /usr/local/bin/box-ready --image
```

`--session` 检查 keysync 环境、XFCE 进程和启动入口；`--image` 检查系统工具、脚本语法、GTK 模块、图标，并在临时用户目录运行内置 Codex 的版本检查。两者都不会安装 Codex、访问账户或执行联网测试，也无法代替实际输入和画面检查。

## 验收清单

- **宿主机**：`docker compose ps` 中 `net`、`desktop` 正在运行。页面能打开、输入文字、启动终端才算桌面可用，不能只看脚本提示。
- **原生桌面**：默认布局顶部为 Applications，底栏在窗口遮挡时会隐藏。把鼠标移到底边中央，点 Terminal；在终端中运行 `pwd` 应看到 `/workspace/code`。已有自定义布局可能不会自动新增第二面板。
- **Studio**：双击 Studio 或按 `Ctrl + Alt + G`。首页按 `5` 打开 Codex CLI，按 `6` 用 VS Code 打开 `/workspace/code`。镜像已预装，无需首次下载。
- **系统环境**：在 XFCE 终端执行下列命令。`LANG`、`LC_ALL` 应为 `en_US.UTF-8`，`TZ` 为 `America/Los_Angeles`。Studio 的中文文案和宿主机中文输入不改变系统语言。

```sh
printenv LANG LC_ALL TZ
command -v box-studio box-codex desktop-resize-watch
xfconf-query -c xfce4-panel -p /panels
```

用 `/usr/local/bin/codex --version` 检查镜像版，用 `box-codex --version` 检查桌面实际使用的版本。旧镜像需要重建，单纯重启不会增加预装版。需要查看网络状态时另行运行 `box-check`。

## 按需调整

- **应用**：`Update Claude` 负责 Claude 桌面版、Claude Code、浏览器及插件策略，不负责 Codex 或桌面镜像。Codex 入口优先复用用户版，否则使用预装版。构建时需能下载 GitHub Releases 上的 Codex 包。首次使用需自行登录。
- **桌面**：Studio → 桌面设置可即时切换风格。关闭 Studio 不会关闭底栏。
- **串流**：`STREAM_FPS`、`STREAM_CRF`、`STREAM_STATIC_CRF` 默认分别为 `60 / 20 / 12`，默认关闭全彩。详见[参数表](studio.md#串流与部署)。修改实例的 `.env` 后，保存工作，在宿主机运行对应项目的 `docker compose up -d` 更新容器配置。无需重新构建镜像，但桌面可能重启。

## 还原与排障

| 现象 | 处理 |
|---|---|
| 页面打不开或一直等待 | 检查端口、Docker Desktop 和代理；在宿主机执行 `docker compose logs --tail=80 net desktop`。对外分享前遮盖个人路径、地址和凭据。 |
| 重建后没有 Studio | 在 XFCE 终端运行 `command -v box-studio`。若无结果，核对项目目录、选用的实例和镜像是否确实更新。 |
| 有 Studio 但没有底栏 | 先检查智能隐藏和 `xfconf-query -c xfce4-panel -p /panels`。自定义布局或已有插件可能阻止创建。不要删除整个 XFCE 配置。 |
| 快捷键无响应 | 点击桌面让浏览器获得焦点；若被宿主机拦截，使用面板和桌面图标。 |
| 想还原外观 | 关闭旧版 Studio 后在桌面终端运行 `box-studio --restore`，保留 Studio 快捷键。若准备换回旧镜像，先按[卸载说明](studio.md#桌面设置)运行 `box-studio --uninstall`，再用旧源码和原挂载重建。还原外观不等于恢复数据。 |

## 开发工具更新

新版镜像预装微软 VS Code 和 Codex CLI。旧镜像需重建一次。构建需要访问微软下载站和 GitHub Releases，更新还需访问 update.code.visualstudio.com 与 releases.openai.com（备用 api.github.com）。

保存工作并关闭待更新的应用，双击桌面 **Update Codex & VS Code**，或在桌面终端运行（无需 sudo）：

```bash
box-dev-update --check   # 仅检查稳定版
box-dev-update           # 更新两款
box-dev-update vscode    # 仅更新 VS Code
box-dev-update codex     # 仅更新 Codex CLI
```

更新会核对官方元数据中的 SHA-256 并试运行新版，再替换 `~/.local/lib/vscode` 或 `~/.local/lib/codex`。保留 /config 即可跨重建使用；不改镜像底包、登录信息、扩展和系统语言。自定义安装请使用原包管理器更新。重开应用后用 `code --version` 和 `codex --version` 验证。原 Update Claude 入口仍单独管理 Claude 和浏览器。

容器内 VS Code 与原有桌面入口一样使用 `--no-sandbox`，不应打开不可信项目或安装不可信扩展。

### Studio 2.0 更新中心

Ctrl + Alt + G → 更新中心。刷新版本只读本机，检查开发工具联网查询 Codex / VS Code。确认“更新全部”后依次执行 box-dev-update 和 box-update。进度条表示任务运行中，并非下载百分比；失败后可按组重试。日志位于 ~/.local/state/goldcage-studio/updates.log。

开发工具成功替换已有用户版后，保留一个上个版本，需预留磁盘空间。关闭相关应用后，可使用回退按钮或 box-dev-update codex --rollback / box-dev-update vscode --rollback 互换版本。首次从镜像版安装、无历史副本时不能回退。Claude 和浏览器不支持此回退。旧镜像需重建以包含新版面板和工作台。

### 桌面性能升级

旧镜像需先重建。Ctrl + Alt + G → 桌面设置 → [性能模式](studio.md#性能模式)。保存工作后在对应实例执行 `docker compose restart desktop`，重新连接浏览器；不必为切换模式重新构建。仅刷新网页不会重新加载服务端配置。

新实例启动不再等待 Claude Code 安装。首次从工作台或桌面打开 Claude Code 时确认下载，已有安装直接复用。也可在终端执行 `box-claude-code`。此优化不代表应用登录、更新或镜像构建可以脱机完成。

BuildKit 分架构缓存 Codex 与 VS Code 安装包，复用前校验 SHA-256。缓存位于构建器，不写入最终镜像；清理构建缓存后需要重新下载。

### VS Code 构建慢怎么办？

VS Code 构建先检查 BuildKit 缓存，再检查 `desktop/vscode-cache/` 中匹配架构的安装包。可放入微软原版安装包，文件名见 `desktop/install-vscode.sh`（amd64 为 `code-stable-x64-1797317908.tar.gz`）。SHA-256 校验通过后跳过下载，日志显示 `verified local archive`。目录只读挂载，压缩包不会写入最终镜像。Git 忽略压缩包，复制源码时如需离线安装请一并复制。使用远程构建器时需先传输本地包。

没有可用包时，按实例 `.env` 中的 `VSCODE_ROUTE` 下载。默认 `auto` 优先直连微软，已配置代理时，直连失败或持续 10 秒低于 128 KiB/s 会改用构建代理。需要沿用原构建网络时选 `proxy`，仅直连时选 `direct`。该选项只作用于 VS Code 安装脚本，无法绕过宿主机的透明代理。

`VSCODE_CONNECTIONS` 可设为 1 到 4，默认 4。启用并发时先请求首段，再分批下载其余段。每段 16 MiB，相同构建器和架构可复用已完成的分段，最后校验完整 SHA-256。分段失败会尝试单连接。代理不支持 Range 时可设为 1。

用 `docker compose --progress plain build desktop` 查看详细日志：
- `downloaded part` / `cached part` 是分段编号，不按顺序完成。
- `verified archive cache hit` 表示无需下载，但仍要解压。整个阶段显示 `CACHED` 时可直接跳过安装。
- `extracting` 之后主要是解压和文件系统写入，镜像导出另计。amd64 安装包约 348 MiB，展开约 965 MiB。多个相同架构的构建争用同一下载缓存时会等待锁。

## 桌面返回空响应

如果浏览器显示 `ERR_EMPTY_RESPONSE`，在宿主机用 `docker compose exec -u abc desktop gc doctor` 检查网络。多实例需指定该实例的项目名和环境文件。若 Docker 的 eth0 子网覆盖了 tun0 隧道地址，例如 `172.19.0.0/16` 与 `172.19.0.0/30`，即使桌面内部返回 HTTP 200，外部访问也可能失败。

新建独立实例时，可以在实例环境文件中设置 `GC_SUBNET`，并显式加载 `compose.subnet.yaml`。先核对已有 Docker 网络、宿主机路由和 VPN，选择未使用的私网段。以下示例假定已按多开说明准备好 work 实例，并已在其环境文件填写子网。

```bash
docker compose -p goldcage-work --env-file .env --env-file instances/work/.env -f compose.yaml -f compose.subnet.yaml config --quiet
docker compose -p goldcage-work --env-file .env --env-file instances/work/.env -f compose.yaml -f compose.subnet.yaml up -d
```

后续管理这个实例时要沿用相同的文件组合。显式指定文件后 Compose 不会自动合并默认覆盖文件，如需要请追加相应的 `-f` 参数。已有实例更换网络需要停机，先备份数据并检查实际挂载，切勿删除数据卷。该覆盖不会自动修改已运行的网络。

在宿主机安装 Python 3 后运行 `python3 tools/desktop-test/preview.py --port 3100`（Windows 可用 `py -3`）。按实际端口替换 3100。脚本验证 Selkies 页面和 WebSocket 握手，不检查视频解码、键鼠操作或外部网络出口。
