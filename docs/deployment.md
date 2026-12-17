# GoldCage 部署与升级

[项目说明](../README.md) · [桌面操作与快捷键](studio.md) · [技术架构](architecture.md)

**先判断你要做什么。** 宿主机指运行 Docker Desktop 的 Mac 或 Windows 电脑。文中的 `docker compose` 在宿主机的项目根目录运行；`box-` 开头的命令在浏览器里的 Linux 桌面终端运行。

| 你的情况 | 该做什么 |
|---|---|
| 第一次安装 | [首次部署](#首次部署) |
| 已经能打开旧版桌面，想用新版底栏、Studio、Codex | [升级已有实例](#升级已有实例)，不要覆盖原配置 |
| 只想换主题、调画质或安装 Codex | [按需调整](#按需调整)，无需重新构建镜像 |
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

`--session` 检查 keysync 环境、XFCE 进程和启动入口；`--image` 检查系统工具、脚本语法、GTK 模块及图标。两者都不会安装 Codex、访问账户或执行联网测试，也无法代替实际输入和画面检查。

## 验收清单

- **宿主机**：`docker compose ps` 中 `net`、`desktop` 正在运行。页面能打开、输入文字、启动终端才算桌面可用，不能只看脚本提示。
- **原生桌面**：默认布局顶部为 Applications，底栏在窗口遮挡时会隐藏。把鼠标移到底边中央，点 Terminal；在终端中运行 `pwd` 应看到 `/workspace/code`。已有自定义布局可能不会自动新增第二面板。
- **Studio**：双击 Studio 或按 `Ctrl + Alt + G`。首页按 `5` 打开 Codex CLI。未安装时可输入 `n` 取消，不影响其他应用。
- **系统环境**：在 XFCE 终端执行下列命令。`LANG`、`LC_ALL` 应为 `en_US.UTF-8`，`TZ` 为 `America/Los_Angeles`。Studio 的中文文案和宿主机中文输入不改变系统语言。

```sh
printenv LANG LC_ALL TZ
command -v box-studio box-codex desktop-resize-watch
xfconf-query -c xfce4-panel -p /panels
```

`box-codex` 是启动助手，不等于 CLI 已安装。实际版本请用 `codex --version` 检查。需要查看网络状态时另行运行 `box-check`。

## 按需调整

- **应用**：`Update Claude` 负责 Claude 桌面版、Claude Code、浏览器及插件策略，不负责 Codex 或桌面镜像。Codex 入口优先复用已有 CLI；缺失时经确认调用安装器。首次使用需自行登录。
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
