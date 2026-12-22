# syntax=docker/dockerfile:1
# GoldCage 桌面镜像：Debian + XFCE 桌面（Selkies 串流，浏览器访问）
# 预装：VS Code、Codex CLI、Claude 桌面版（官方 apt 源）、Google Chrome（arm64 无官方包时退回 Chromium）、
#       中文字体、fcitx5（已安装，默认不启动）、gnome-keyring（保存 Claude 登录状态）、ssh 客户端、keysync 输入法模块
ARG BASE_IMAGE=lscr.io/linuxserver/webtop:debian-xfce

# BuildKit can prepare VS Code alongside keysync and the main desktop packages.
FROM ${BASE_IMAGE} AS vscode
ARG TARGETARCH
RUN if ! command -v curl >/dev/null || [ ! -s /etc/ssl/certs/ca-certificates.crt ]; then \
        apt-get update && apt-get install -y --no-install-recommends curl ca-certificates; \
    fi
ARG VSCODE_CONNECTIONS=4
ARG VSCODE_ROUTE=auto
COPY install-vscode.sh /tmp/install-vscode.sh
RUN --mount=type=cache,id=gc-vscode-${TARGETARCH},target=/var/cache/gc,sharing=locked \
    --mount=type=bind,source=vscode-cache,target=/mnt/vscode-cache,readonly \
    sed -i 's/\r$//' /tmp/install-vscode.sh && \
    sh /tmp/install-vscode.sh "$TARGETARCH" /opt/vscode /var/cache/gc /mnt/vscode-cache && \
    rm /tmp/install-vscode.sh

# --- 编译 keysync GTK 输入法模块（防丢字，原理见 keysync/im-keysync.c 开头注释）---
# 用同一个底座编译，保证和运行时的 GTK 版本一致；编译工具只留在这一阶段，不进最终镜像
# 构建缓存键：e4lpDJndLrgPtYbLi6bYfkdo
FROM ${BASE_IMAGE} AS keysync
ARG TARGETARCH
RUN --mount=type=cache,id=gc-build-apt-${TARGETARCH},target=/var/cache/apt,sharing=locked \
    --mount=type=cache,id=gc-build-lists-${TARGETARCH},target=/var/lib/apt/lists,sharing=locked \
    set -eux; \
    if [ -f /etc/apt/apt.conf.d/docker-clean ]; then mv /etc/apt/apt.conf.d/docker-clean /tmp/gc-clean; fi; \
    trap 'if [ -f /tmp/gc-clean ]; then mv /tmp/gc-clean /etc/apt/apt.conf.d/docker-clean; fi' EXIT; \
    retry() { n=0; until "$@"; do n=$((n+1)); [ "$n" -ge 3 ] && return 1; sleep 2; done; }; \
    retry apt-get update; \
    retry env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        gcc libc6-dev pkg-config libgtk-3-dev
COPY keysync/im-keysync.c /src/
RUN gcc -shared -fPIC -O2 -Wall -Werror -o /src/im-keysync.so /src/im-keysync.c \
        $(pkg-config --cflags --libs gtk+-3.0 x11)

FROM ${BASE_IMAGE}

LABEL org.opencontainers.image.title="GoldCage" \
      org.opencontainers.image.description="GoldCage 金丝笼：免费、源码公开的 Claude 隔离桌面方案。" \
      org.opencontainers.image.source="https://github.com/jidouqie/goldcage" \
      org.opencontainers.image.licenses="PolyForm-Noncommercial-1.0.0"

ARG CLAUDE_KEY_FPR=31DDDE24DDFAB679F42D7BD2BAA929FF1A7ECACE

ENV TZ=America/Los_Angeles \
    LANG=en_US.UTF-8 \
    LC_ALL=en_US.UTF-8 \
    LANGUAGE=en_US:en \
    GTK_IM_MODULE=keysync

ARG TARGETARCH
RUN --mount=type=cache,id=gc-apt-${TARGETARCH},target=/var/cache/apt,sharing=locked \
    --mount=type=cache,id=gc-lists-${TARGETARCH},target=/var/lib/apt/lists,sharing=locked \
    set -eux; \
    if [ -f /etc/apt/apt.conf.d/docker-clean ]; then mv /etc/apt/apt.conf.d/docker-clean /tmp/gc-clean; fi; \
    trap 'if [ -f /tmp/gc-clean ]; then mv /tmp/gc-clean /etc/apt/apt.conf.d/docker-clean; fi' EXIT; \
    printf 'Acquire::Retries "5";\nAcquire::http::Pipeline-Depth "0";\n' > /etc/apt/apt.conf.d/80retries; \
    retry() { n=0; until "$@"; do n=$((n+1)); [ "$n" -ge 3 ] && return 1; sleep 2; done; }; \
    retry apt-get update; \
    retry env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        tzdata locales \
        ca-certificates curl gnupg sudo openssh-client jq procps iproute2 \
        fonts-noto-cjk fonts-noto-color-emoji \
        fcitx5 fcitx5-chinese-addons fcitx5-frontend-gtk3 fcitx5-frontend-gtk4 \
        fcitx5-frontend-qt5 fcitx5-config-qt im-config \
        gnome-keyring libsecret-1-0 libsecret-tools dbus-x11 xfce4-terminal python3-gi gir1.2-gtk-3.0 thunar x11-utils xdotool \
        xfce4-appfinder xfce4-panel xfce4-session xfdesktop4 xfwm4 xfconf x11-xserver-utils util-linux libglib2.0-bin; \
    \
    # --- 固定时区、地区与语言为美国洛杉矶 (America/Los_Angeles / en_US.UTF-8) ---
    ln -snf /usr/share/zoneinfo/America/Los_Angeles /etc/localtime; \
    echo "America/Los_Angeles" > /etc/timezone; \
    sed -i 's/^# *en_US.UTF-8 UTF-8/en_US.UTF-8 UTF-8/' /etc/locale.gen; \
    locale-gen en_US.UTF-8; \
    update-locale LANG=en_US.UTF-8 LC_ALL=en_US.UTF-8 LANGUAGE=en_US:en

ARG TARGETARCH
RUN --mount=type=cache,id=gc-apt-${TARGETARCH},target=/var/cache/apt,sharing=locked \
    --mount=type=cache,id=gc-lists-${TARGETARCH},target=/var/lib/apt/lists,sharing=locked \
    set -eux; \
    if [ -f /etc/apt/apt.conf.d/docker-clean ]; then mv /etc/apt/apt.conf.d/docker-clean /tmp/gc-clean; fi; \
    trap 'if [ -f /tmp/gc-clean ]; then mv /tmp/gc-clean /etc/apt/apt.conf.d/docker-clean; fi' EXIT; \
    retry() { n=0; until "$@"; do n=$((n+1)); [ "$n" -ge 3 ] && return 1; sleep 2; done; }; \
    # --- Claude 桌面版官方 apt 源（校验签名指纹）---
    retry curl -fsSLo /usr/share/keyrings/claude-desktop-archive-keyring.asc \
        https://downloads.claude.ai/claude-desktop/key.asc; \
    gpg --show-keys --with-colons /usr/share/keyrings/claude-desktop-archive-keyring.asc \
        | grep -q "fpr:::::::::${CLAUDE_KEY_FPR}:"; \
    echo "deb [arch=amd64,arm64 signed-by=/usr/share/keyrings/claude-desktop-archive-keyring.asc] https://downloads.claude.ai/claude-desktop/apt/stable stable main" \
        > /etc/apt/sources.list.d/claude-desktop.list; \
    \
    # --- Google Chrome 官方 apt 源 ---
    retry curl -fsSL https://dl.google.com/linux/linux_signing_key.pub \
        | gpg --dearmor -o /usr/share/keyrings/google-chrome.gpg; \
    echo "deb [arch=amd64,arm64 signed-by=/usr/share/keyrings/google-chrome.gpg] https://dl.google.com/linux/chrome/deb/ stable main" \
        > /etc/apt/sources.list.d/google-chrome.list; \
    \
    retry apt-get update; \
    # 不装推荐包：Cowork 需要的 QEMU/KVM 在容器里用不了
    retry env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends claude-desktop; \
    retry env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends google-chrome-stable \
        || retry env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends chromium; \
    \
    # 固定、与真机无关的 machine-id
    echo "c1a0deb0c1a0deb0c1a0deb0c1a0deb0" > /etc/machine-id; \
    mkdir -p /var/lib/dbus; cp /etc/machine-id /var/lib/dbus/machine-id

# keysync 输入法模块：装进 GTK 3 模块目录并登记；ENV GTK_IM_MODULE=keysync 让所有 GTK 程序
# （Chrome、Claude 桌面版、终端）使用它。它不是中文输入法，也不起任何进程。
COPY --from=keysync /src/im-keysync.so /tmp/im-keysync.so
RUN set -eux; \
    dir="$(ls -d /usr/lib/*/gtk-3.0/3.0.0/immodules | head -n1)"; \
    install -m 644 /tmp/im-keysync.so "$dir/im-keysync.so"; rm -f /tmp/im-keysync.so; \
    "$(ls /usr/lib/*/libgtk-3-0*/gtk-query-immodules-3.0 | head -n1)" --update-cache; \
    grep -q '"keysync"' "$dir/../immodules.cache"

# 桌面会话入口：底座原来的 startwm.sh 改名保留，由本仓库的 startwm.sh 先清理环境变量再调用它
RUN test -f /defaults/startwm.sh && mv /defaults/startwm.sh /defaults/startwm.base.sh

COPY root/usr/local/share/notice/dpr-snippet.html /usr/local/share/notice/
RUN set -eux; \
    cp -a /usr/share/selkies/web /usr/share/selkies/web-fixed; \
    perl -0pi -e 'BEGIN { local $/; open my $f, "<", "/usr/local/share/notice/dpr-snippet.html" or die; $s = <$f> } s#<head>#<head>$s#' \
        /usr/share/selkies/web-fixed/index.html; \
    grep -q '/\*dpr\*/' /usr/share/selkies/web-fixed/index.html

# Keep the binary outside /config and the script normalization pass below.
COPY install-codex.sh /tmp/install-codex.sh
RUN --mount=type=cache,id=gc-codex-${TARGETARCH},target=/var/cache/gc,sharing=locked \
    sed -i 's/\r$//' /tmp/install-codex.sh && \
    sh /tmp/install-codex.sh "$TARGETARCH" /opt/codex /var/cache/gc && \
    ln -s /opt/codex/bin/codex /usr/local/bin/codex && \
    rm /tmp/install-codex.sh

# Link a reusable output layer, independent of changes to the desktop or Codex.
COPY --link --from=vscode /opt/vscode/ /opt/vscode/

# SFTP uses an OpenSSH subprocess for authentication and Paramiko for file operations.
ARG SSH_DEBIAN_MIRROR=https://deb.debian.org
RUN --mount=type=cache,id=gc-sftp-lists-${TARGETARCH},target=/var/lib/apt/lists,sharing=locked \
    set -eu; . /etc/os-release; \
    printf 'deb [by-hash=no] %s/debian %s main\ndeb https://deb.debian.org/debian-security %s-security main\n' \
        "$SSH_DEBIAN_MIRROR" "$VERSION_CODENAME" "$VERSION_CODENAME" >/tmp/ssh.list; \
    ssh_apt() { apt-get -o Dir::Etc::sourcelist=/tmp/ssh.list -o Dir::Etc::sourceparts=- \
        -o Acquire::Languages=none -o Acquire::https::Timeout=45 -o Acquire::Retries=2 "$@"; }; \
    ssh_apt update --error-on=any; \
    DEBIAN_FRONTEND=noninteractive ssh_apt install -y --no-install-recommends python3-paramiko ssh-askpass-gnome gir1.2-vte-2.91; \
    rm /tmp/ssh.list

# Some Webtop versions discard the URL and force Chromium for --launch WebBrowser.
RUN if [ -x /usr/bin/exo-open-real ] && grep -Fq '/usr/share/applications/chromium.desktop' /usr/bin/exo-open; then \
        ln -sf exo-open-real /usr/bin/exo-open; \
    fi

# Docker copies these permissions into new empty volumes. Never chown host bind mounts.
RUN install -d -o 1000 -g 1000 -m 0755 /skills /workspace/Desktop /workspace/Downloads /workspace/code
COPY root/ /
# Debian OpenJDK registers manpage alternatives even on stripped desktop images.
RUN mkdir -p /usr/share/man/man1
RUN find /custom-cont-init.d /usr/local/bin /defaults/startwm.sh -type f \
        -exec sed -i 's/\r$//' {} + -exec chmod 755 {} +
RUN sed -i 's/\r$//' /usr/local/share/studio/*.desktop && \
    /usr/local/bin/box-ready --image
LABEL io.goldcage.desktop="native-v3"
