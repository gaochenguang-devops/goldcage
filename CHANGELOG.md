# 更新记录

## 2026-12-18 · 开发分支（尚未发布）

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
