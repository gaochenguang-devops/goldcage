# 金丝笼 · XFCE 与 Studio

[返回 README](../README.md) · [首次部署与旧版升级](deployment.md) · [底层实现](architecture.md)

双击桌面的 **Studio**，或按 **Ctrl + Alt + G**。如果宿主系统占用了组合键，可以用应用菜单或在终端运行 `box-studio`。再次打开会唤起同一窗口；Esc 关闭。关闭后不留资源监控服务。工作台不启动 Web 服务，不需要账号，也不读取聊天内容。

## XFCE 原生桌面

- 顶部 Applications 菜单、当前窗口高亮、双行工作区缩略图与单行时钟。底部为 XFCE 内置的第二面板，不要求 Studio 常驻；有窗口覆盖时智能隐藏，移到屏幕底边中央可唤出。仅在原版单面板布局且没有冲突时创建。
- 底栏依次为 Files、浏览器、Terminal、Claude、Claude Code、Codex、VS Code、Studio、应用搜索、显示桌面。Terminal 与 Codex 默认打开 /workspace/code。
- Super + 方向键：上下左右分屏；Ctrl + Alt + K：应用搜索；Ctrl + Alt + E：代码文件夹。已有绑定不替换，若宿主机截获按键请改用面板。
- 所有模式默认关闭 GTK 动画和切窗预览，移动窗口和调整大小时实时更新内容，避免线框模式独占 X11 导致远程桌面卡死。默认终端采用深色高对比度配色；保留已有自定义配色。系统语言、时区、地区、壁纸不变。
- 配置存放于 XFCE 自有设置及用户配置目录，不替换已有 gtk.css。还原时仅删除未自行修改的生成文件。若自行调整了底栏结构，将保留自定义底栏。

## 快速启动

- 默认在工作台首页按 1、2、3、4、5、6 分别打开 Claude、Claude Code、Chrome（或 Chromium）、终端、Codex CLI 和 VS Code。第 6 张卡片会在新窗口打开 `/workspace/code`，未挂载时打开空窗口。
- VS Code：从桌面打开，或在项目目录运行 `code .`。桌面 **Update Codex & VS Code** 可更新两款工具。
- Codex：工作台经 `box-codex` 启动，优先查找 `~/.local/bin` 下的 CLI。默认在 `/workspace/code` 打开终端。没有用户版时直接运行镜像内置的 `/usr/local/bin/codex`，无需下载安装。保留既有的 `codex.desktop` 与登录配置。
- 主目录是当前用户的目录；代码、桌面、下载分别是 `/workspace/code`、`/workspace/Desktop`、`/workspace/Downloads`。是否连接宿主机取决于已有挂载配置，未配置时可能是空卷。
- 每两秒读取一次容器 cgroup v2 CPU 时间和内存、主目录所在文件系统余量。CPU 按可用 CPU 核数及配额归一化；内存含文件缓存。磁盘条显示已用比例，文字为剩余空间。不支持的计数器显示“不可用”。
- 首次登录时仅在检测到默认面板、默认深色主题且未指定菜单图标时自动应用暮色。已注册的 Ctrl + Alt + G 不会被覆盖。

## 桌面设置

暮色和晨光切换 XFCE 深浅风格，面板高 36 逻辑像素。轻量使用 30 像素面板并关闭 GTK 动画。三者都关闭 XFWM 合成器，使用灰阶抗锯齿与轻微字体微调。工作台自身保留深色。若应用使用自己的主题，可能不跟随 XFCE。

专注桌面仅切换图标显示，不删除文件。重绘调用 `xfdesktop --reload`，不重启桌面。分辨率监听使用 XRandR 事件，连续事件停止 400 ms 后检测最终大小，未变化则跳过。启动器刷新不再清空图标坐标，也不自动信任任意用户 .desktop 文件。

选“恢复原样”或运行 `box-studio --restore` 撤销工作台接管的设置；后来用其他方式单独改动过的值会保留。状态在 `~/.local/state/goldcage-studio/state.json`。若需退回旧版镜像，请先显示桌面图标、关闭工作台，然后在容器的图形终端中执行：

```bash
box-studio --uninstall
```

这同时解除工作台注册的快捷键；它本身不删除软件，下次新版容器登录将再次执行首次设置。切回不含工作台的镜像前，可以把以下三个新入口移到备份目录：`~/Desktop/goldcage-studio.desktop`、`~/.local/share/applications/goldcage-studio.desktop`、`~/.config/autostart/studio-setup.desktop`。

## 串流与部署

工作台的“轻量”只改变 XFCE，不偷偷重启容器。要调串流，编辑实例对应的 .env，然后在宿主机上用原启动流程重新创建桌面容器。先保存工作，重新创建会关闭窗口。三项的默认值与旧版一致，未修改全彩选项。下列为建议起点，并非 FPS 实测。

| 档位 | STREAM_FPS | STREAM_CRF | STREAM_STATIC_CRF |
|---|---:|---:|---:|
| 低占用 | 30 | 24 | 16 |
| 均衡 | 60 | 20 | 12 |
| 高清 | 60 | 16 | 10 |

具体步骤见[升级已有实例](deployment.md#升级已有实例)。第一次将本源码应用到旧版镜像时，在宿主机先备份数据，再用 Windows 的 `windows/rebuild.bat` 或 macOS 的 `mac/rebuild.command` 重建。仅重启旧镜像不会加入新文件。单独热安装到现有容器的文件可以跨该容器的 stop/start 保留，但重建必须使用更新后的源码。

## 回归测试

### 构建并在临时容器中验证

在项目根目录运行 `sh tools/desktop-test/check-image.sh`。如果通过 hostrun 调用 Docker，且桥接容器能读取当前项目，运行 `hostrun sh tools/desktop-test/check-image.sh`。

脚本使用 Dockerfile 默认构建参数，更新本地的 `goldcage-fastbuild-dev:check` 和 `goldcage-fastbuild-dev:tests` 两个开发标签。构建可能需要联网。测试阶段使用镜像内安装的脚本和资源，跳过桌面容器的常规启动流程，在独立 X 显示上运行以下两套测试。临时容器禁用网络，不挂载宿主机目录或现有数据卷，限用 2 核和 2 GiB 内存，120 秒超时，结束后自动删除。此流程不验证浏览器串流或完整 Compose 启动。

脚本还会以 UID/GID 1000 在一次性匿名卷中验证四个工作目录能否写入。要单独检查 Compose 的卷名隔离、旧版兼容及宿主机目录映射，在项目根目录运行 `python3 tools/desktop-test/volumes.py`，通过桥接运行时追加 `--hostrun`。这项检查仅渲染配置。

### 单独验证工作区中的脚本

在更新后的桌面容器、项目根目录运行。需要 xauth、xdotool、desktop-file-utils 和 Selkies 自带的 Xvfb。脚本仅用于测试，使用临时 HOME、独立 D-Bus 和私有 X 显示。不要在主会话直接运行 smoke.sh 或 settings.py。

```bash
bash tools/desktop-test/isolate.sh python3 -B tools/desktop-test/settings.py
bash tools/desktop-test/isolate.sh bash tools/desktop-test/smoke.sh
```

## Studio 3.0

首页显示当前项目和本地服务。进入首页时重新查询 Git 状态和端口，按端口号去重后最多列出五个。点击卡片可查看详情。窗口宽度小于 920 个逻辑像素时，侧栏只显示图标，悬停可查看名称。

| 工作台内快捷键 | 操作 |
| --- | --- |
| `Ctrl + K` | 打开命令搜索，输入页面、应用、常用目录、收藏或最近项目的名称 |
| `↑`、`↓`、`Enter` | 在搜索结果中选择并执行 |
| `Esc` | 关闭搜索框，回到工作台后再次按下关闭工作台 |
| `Ctrl + 1` 到 `Ctrl + 5` | 依次打开工作台、项目、本地服务、更新中心、桌面设置 |

例如，输入 `git` 跳到项目页，输入 `ports` 打开本地服务。选择项目路径后，在项目页选择启动工具。搜索框只执行列表中已有的操作。

### 应用和项目

- 首页右键卡片移到首位，数字键跟随新顺序。VS Code、Chrome、Claude 优先尝试激活已显示的同类窗口。底栏在 Codex 后新增 VS Code，检测到用户重排时不改布局。
- 网络曲线显示 eth0 收发合计的最近 24 个采样点，相对峰值缩放，不代表代理可用性。
- 项目页可选目录，用 VS Code、Codex、Claude Code、终端或文件管理器打开，也能复制路径。点击「☆ 收藏」将当前目录置顶。收藏与最近十个目录分开保存在 `~/.local/state/goldcage-studio/` 下的 `favorites.txt` 和 `projects.txt`。取消收藏不会删除项目文件。
- 进入项目页或切换目录时，工作台在后台读取本地 Git 状态。提交后点「刷新」更新。分离 HEAD 时显示短提交号。已暂存、未暂存按状态分别计数，同一个文件可以同时出现。未跟踪目录按一项计，忽略子模块。查询超过 5 秒会提示重试，普通目录也能照常启动工具。
- 更新中心显示本机版本。检查开发工具不会安装。Claude 与浏览器按原 box-update 脚本成组更新，需阅读日志确认各项结果。更新中请勿关闭桌面会话。

## 本地服务

例如，在桌面终端进入一个只含公开测试文件的目录，运行 `python3 -m http.server 8000 --bind 127.0.0.1`。按 `Ctrl + Alt + G`，点击「服务」，找到端口 8000。选择 HTTP 后点「预览」，桌面默认浏览器会打开 `http://127.0.0.1:8000`。回到终端按 `Ctrl + C` 停止服务，再点「刷新」确认该行消失。

- 每次进入页面或手动刷新时读取 TCP 监听信息。其他用户或共享网络的其他容器拥有的进程可能显示为「进程不可见」。
- 仅对回环地址和通配监听地址提供「预览」和「复制网址」。通配地址 `0.0.0.0` 和 `::` 分别使用 `127.0.0.1` 和 `[::1]` 访问。复制的网址用于当前桌面。
- 页面不主动探测协议。使用 TLS 的网页请选择 HTTPS。数据库、SSH 等服务也会占用 TCP 端口，请勿用浏览器预览它们。

## 性能模式

在「桌面设置」选择运行模式，独立于深浅主题。选择后写入持久化的 Studio 状态，首页采样立即切换，串流在下次桌面容器启动时应用。不同客户端和网络的实际帧率可能低于目标。

| 模式 | FPS / 动态 CRF / 静态 CRF | 窗口移动 / 缩放 | 采样 |
|---|---|---|---|
| 低配置 | 30 / 26 / 16 | 实时 / 实时 | 5 秒 |
| 高性能 | 60 / 18 / 12 | 实时 / 实时 | 2 秒 |
| 跟随部署配置（默认） | 取 Compose 的 STREAM_* | 实时 / 实时 | 2 秒 |

低配置关闭应用搜索的常驻服务选项，不强制结束现有窗口。离开首页、最小化、隐藏、关闭后移除资源采样定时器。高性能模式可能消耗更多 CPU 和带宽。恢复自定义串流参数请选「跟随部署配置」并重启桌面容器。
