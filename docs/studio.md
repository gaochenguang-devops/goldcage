# 金丝笼 · XFCE 与 Studio

[返回 README](../README.md) · [首次部署与旧版升级](deployment.md) · [底层实现](architecture.md)

双击桌面的 **Studio**，或按 **Ctrl + Alt + G**。如果宿主系统占用了组合键，可以用应用菜单或在终端运行 `box-studio`。再次打开会唤起同一窗口；Esc 关闭。关闭后不留资源监控服务。工作台不启动 Web 服务，不需要账号，也不读取聊天内容。

## XFCE 原生桌面

- 顶部 Applications 菜单、当前窗口高亮、双行工作区缩略图与单行时钟。底部为 XFCE 内置的第二面板，不要求 Studio 常驻；有窗口覆盖时智能隐藏，移到屏幕底边中央可唤出。仅在原版单面板布局且没有冲突时创建。
- 底栏依次为 Files、浏览器、Terminal、Claude、Claude Code、Codex、Studio、应用搜索、显示桌面。Terminal 与 Codex 默认打开 /workspace/code。
- Super + 方向键：上下左右分屏；Ctrl + Alt + K：应用搜索；Ctrl + Alt + E：代码文件夹。已有绑定不替换，若宿主机截获按键请改用面板。
- 所有模式默认关闭 GTK 动画和切窗预览，调整窗口大小只绘制边框，松手再重绘内容。轻量模式移动窗口也使用线框。默认终端采用深色高对比度配色；保留已有自定义配色。系统语言、时区、地区、壁纸不变。
- 配置存放于 XFCE 自有设置及用户配置目录，不替换已有 gtk.css。还原时仅删除未自行修改的生成文件。若自行调整了底栏结构，将保留自定义底栏。

## 快速启动

- 在工作台首页按 1、2、3、4、5 分别打开 Claude、Claude Code、Chrome（或 Chromium）、终端和 Codex CLI。前四项沿用原启动器。
- Codex：工作台经 `box-codex` 启动，优先查找 `~/.local/bin` 下的 CLI。默认在 `/workspace/code` 打开终端。已安装时直接运行；未安装时先征求确认，再使用 [OpenAI 官方安装器](https://developers.openai.com/codex/cli/)。取消不会下载。保留既有的 `codex.desktop` 与登录配置。
- 主目录是当前用户的目录；代码、桌面、下载分别是 `/workspace/code`、`/workspace/Desktop`、`/workspace/Downloads`。是否连接宿主机取决于已有挂载配置，未配置时可能是空卷。
- 每两秒读取一次容器 cgroup v2 CPU 时间和内存、主目录所在文件系统余量。CPU 按可用 CPU 核数及配额归一化；内存含文件缓存。磁盘条显示已用比例，文字为剩余空间。不支持的计数器显示“不可用”。
- 首次登录时仅在检测到默认面板、默认深色主题且未指定菜单图标时自动应用暮色。已注册的 Ctrl + Alt + G 不会被覆盖。

## 桌面设置

暮色和晨光切换 XFCE 深浅风格，面板高 36 逻辑像素。轻量使用 30 像素面板、关闭 GTK 动画并启用线框移动和缩放，适合拖动大窗口。三者都关闭 XFWM 合成器，使用灰阶抗锯齿与轻微字体微调。工作台自身保留深色。若应用使用自己的主题，可能不跟随 XFCE。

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

在更新后的桌面容器、项目根目录运行。需要 xauth、xdotool、desktop-file-utils 和 Selkies 自带的 Xvfb。脚本仅用于测试，使用临时 HOME、独立 D-Bus 和私有 X 显示。不要在主会话直接运行 smoke.sh 或 settings.py。

```bash
bash tools/desktop-test/isolate.sh python3 -B tools/desktop-test/settings.py
bash tools/desktop-test/isolate.sh bash tools/desktop-test/smoke.sh
```
