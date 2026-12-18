# 更新记录

## v1.1.0 · 2026-12-18

### 桌面连接

- `gc doctor` 新增 eth0 与 tun0 的 IPv4 网段重叠检查。发现冲突时返回错误，缺少接口时给出提醒。
- 新增可选的 `compose.subnet.yaml` 和宿主机入口检查脚本，检查 Selkies 页面及 WebSocket 握手。见[故障排查](docs/deployment.md#桌面返回空响应)。
- 已在 Windows Docker Desktop 的 Linux amd64 预览环境完成独立镜像构建、XFCE 回归、容器内与映射端口检查。未验证 macOS、arm64 和真实浏览器键鼠操作。

### 工作台

- 新增「服务」页。打开页面时列出当前网络中的 IPv4 和 IPv6 TCP 监听地址、端口及可见的进程信息。可手动刷新、复制本地网址或在桌面浏览器中预览。详见[服务页说明](docs/studio.md#本地服务)。
- 「项目」支持收藏置顶，显示当前分支、分离 HEAD、冲突、已暂存、未暂存及未跟踪项。切换项目时会忽略旧目录的迟到结果。见 [dbde003](https://github.com/gaochenguang-devops/goldcage/commit/dbde003)。

### 开发环境

- 新增离线诊断命令 `gc doctor`，支持 `--json`，检查开发工具、目录权限、可用空间和桌面会话。见 [beb0385](https://github.com/gaochenguang-devops/goldcage/commit/beb0385)。
- 新安装及 Mac 脚本新增实例按 Compose 项目隔离未映射的工作卷，修复普通用户无法写入新空卷的问题。见 [789ae02](https://github.com/gaochenguang-devops/goldcage/commit/789ae02)。
- 修复 hostrun 在 BusyBox 下的解码和输出读取问题，加入[独立镜像回归测试](docs/studio.md#回归测试)。见 [0a271f4](https://github.com/gaochenguang-devops/goldcage/commit/0a271f4)。

### 升级提示

- 旧配置未指定 `SCRATCH_BY_PROJECT` 时沿用原卷。开启前请备份工作卷并安排文件迁移。显式指定相同宿主机路径仍会共享文件。
- 修改源码后需[重建桌面镜像](docs/deployment.md)才能使用新界面。服务页不会新增宿主机端口映射。
