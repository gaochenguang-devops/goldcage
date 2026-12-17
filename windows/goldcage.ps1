# GoldCage Windows 控制脚本（由 start.bat / config.bat 调用）
#   -Action start  ：已在运行就直接打开窗口；否则启动（第一次运行、或保存的目录在这台电脑上不存在时询问目录）
#   -Action config ：重新设置目录，然后重启
#   修订：qGfMmHo-LjKCFXmV22SXjxnX
#   -Action rebuild：拉取最新的基础镜像并重建桌面镜像，然后重启（由 rebuild.bat 调用）
param([ValidateSet('start', 'config', 'rebuild')][string]$Action = 'start')

$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$EnvFile = Join-Path $Root '.env'

function Fail($msg) {
    Write-Host ""
    Write-Host "✗ $msg" -ForegroundColor Red
    Read-Host "按回车关闭" | Out-Null
    exit 1
}

# ---------- .env 读写（保持 UTF-8 无 BOM、LF 换行，docker compose 才能正确读取）----------
function Get-EnvLines { return @(Get-Content -LiteralPath $EnvFile -Encoding UTF8) }

function Get-EnvValue([string]$Key) {
    $line = Get-EnvLines | Where-Object { $_ -match "^$Key=" } | Select-Object -Last 1
    if ($null -eq $line) { return $null }          # 没有配置过
    return $line.Substring($Key.Length + 1)        # 可能是空字符串
}

function Set-EnvValue([string]$Key, [string]$Value) {
    $lines = [System.Collections.Generic.List[string]]::new()
    foreach ($l in Get-EnvLines) { $lines.Add($l) }
    $done = $false
    for ($i = 0; $i -lt $lines.Count; $i++) {
        if (-not $done -and $lines[$i] -match "^#?$Key=") { $lines[$i] = "$Key=$Value"; $done = $true }
    }
    if (-not $done) { $lines.Add("$Key=$Value") }
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    [IO.File]::WriteAllText($EnvFile, (($lines -join "`n") + "`n"), $utf8NoBom)
}

# ---------- 目录询问 ----------
function Clean-Path([string]$p) {
    $p = $p.Trim().Trim('"').Trim("'").Trim()
    $p = $p -replace '\\', '/'
    if ($p.Length -gt 3) { $p = $p.TrimEnd('/') }
    return $p
}

function Ask-Dir([string]$Key, [string]$Desc, [string]$Default, [bool]$AllowEmpty, [bool]$Force, [string[]]$Note = @()) {
    $cur = Get-EnvValue $Key
    $curExists = ($cur) -and (Test-Path -LiteralPath $cur -PathType Container)
    $curIsInternal = ($null -ne $cur) -and ($cur -eq '') -and $AllowEmpty

    if (-not $Force) {
        if ($curExists -or $curIsInternal) { return }
    }

    $keep = $Default
    if ($curExists) { $keep = $cur }
    elseif ($curIsInternal) { $keep = '-' }

    # 需要提问时才显示说明（已经设置过就直接返回，不打印）
    foreach ($line in $Note) { Write-Host "  $line" -ForegroundColor DarkGray }
    while ($true) {
        Write-Host ""
        Write-Host "【$Desc】" -ForegroundColor Cyan
        if ($keep -eq '-') { Write-Host "  直接回车使用：Docker 内部存储" } else { Write-Host "  直接回车使用：$keep" }
        if ($AllowEmpty) { Write-Host "  输入 - 表示不放在真机，存在 Docker 内部存储里" }
        Write-Host "  也可以把文件夹直接拖进这个窗口"
        $ans = Clean-Path (Read-Host "  请输入目录路径")
        if ($ans -eq '') { $ans = $keep }

        if ($ans -eq '-' -and $AllowEmpty) {
            Set-EnvValue $Key ''
            Write-Host "  已设置：Docker 内部存储" -ForegroundColor Green
            return
        }
        if ($ans -notmatch '^[A-Za-z]:/.+') {
            Write-Host "  ✗ 请输入完整路径，例如 D:/goldcage/data（不能直接用盘符根目录）" -ForegroundColor Yellow
            continue
        }
        $user = $env:USERNAME
        $profileDir = ($env:USERPROFILE -replace '\\', '/')
        if (($ans -like "$profileDir*") -or ($user -and $ans -match "/$([regex]::Escape($user))(/|$)")) {
            Write-Host "  ⚠ 这个路径里含有本机用户名（$user），容器里能看到挂载路径，用户名会因此暴露。" -ForegroundColor Yellow
            $yn = Read-Host "  仍然使用？(y/N)"
            if ($yn -notmatch '^[yY]') { continue }
        }
        try {
            New-Item -ItemType Directory -Force -Path $ans -ErrorAction Stop | Out-Null
        } catch {
            Write-Host "  ✗ 无法创建这个目录，请换一个" -ForegroundColor Yellow
            continue
        }
        Set-EnvValue $Key $ans
        Write-Host "  已设置：$ans" -ForegroundColor Green
        return
    }
}

function Setup-Dirs([bool]$Force) {
    $note = @(
        '说明：Windows 上把用户数据放在真机文件夹，可能出现 SSH 私钥权限报错、Chrome 偶尔变慢；',
        '      放在 Docker 内部存储最稳定（会占用 Docker 虚拟磁盘 1-2 GB）。'
    )
    Ask-Dir 'DATA_DIR' '用户数据目录（Chrome 资料、Claude 登录状态，里面有登录凭证）' '-' $true $Force $note
}

# 浏览器会沿用上次保存的窗口大小，--start-maximized 只在第一次生效，所以打开后自己把窗口最大化。
# 要在页面连上桌面之前就最大化：连上之后再改大小，桌面背景有时不会重画新出来的区域（留黑边）。
# 只认 Chrome / Edge 进程里新出现的可见窗口，不会动到别的程序
function Add-GcWin {
    if ('GcWin' -as [type]) { return }
    Add-Type -TypeDefinition @"
using System; using System.Text; using System.Collections.Generic; using System.Runtime.InteropServices;
public static class GcWin {
    delegate bool EnumProc(IntPtr h, IntPtr l);
    [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc f, IntPtr l);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] static extern int GetWindowTextLength(IntPtr h);
    [DllImport("user32.dll")] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int n);
    public static IntPtr[] List(uint[] pids) {
        var r = new List<IntPtr>();
        EnumWindows((h, l) => {
            if (!IsWindowVisible(h) || GetWindowTextLength(h) == 0) return true;
            uint pid; GetWindowThreadProcessId(h, out pid);
            if (Array.IndexOf(pids, pid) >= 0) r.Add(h);
            return true;
        }, IntPtr.Zero);
        return r.ToArray();
    }
    public static string Title(IntPtr h) { var sb = new StringBuilder(256); GetWindowText(h, sb, 256); return sb.ToString(); }
}
"@
}

function Get-BrowserWindows {
    $pids = [uint32[]]@(Get-Process chrome, msedge -ErrorAction SilentlyContinue | ForEach-Object { $_.Id })
    return @([GcWin]::List($pids))
}

function Open-AppWindow([string]$Browser, [string]$Url, [string]$Title) {
    $before = @()
    try { Add-GcWin; $before = Get-BrowserWindows } catch { }
    Start-Process -FilePath $Browser -ArgumentList "--app=$Url", '--start-maximized'
    try {
        # 每 0.1 秒找一次新窗口；10 秒后还没找到，就按页面标题找（新数据卷第一次启动时标题最多要等 60 秒）
        for ($i = 0; $i -lt 600; $i++) {
            $wins = Get-BrowserWindows
            $hit = $wins | Where-Object { $before -notcontains $_ } | Select-Object -First 1
            if (-not $hit -and $i -ge 100) { $hit = $wins | Where-Object { [GcWin]::Title($_) -eq $Title } | Select-Object -First 1 }
            if ($hit) { [void][GcWin]::ShowWindow($hit, 3); return }
            Start-Sleep -Milliseconds 100
        }
    } catch { }
}

# Chrome 优先，其次 Edge（Windows 10/11 自带）；都没有时返回空
function Get-Browser {
    return @(
        (Join-Path $env:ProgramFiles 'Google\Chrome\Application\chrome.exe'),
        (Join-Path ${env:ProgramFiles(x86)} 'Google\Chrome\Application\chrome.exe'),
        (Join-Path $env:LOCALAPPDATA 'Google\Chrome\Application\chrome.exe'),
        (Join-Path ${env:ProgramFiles(x86)} 'Microsoft\Edge\Application\msedge.exe'),
        (Join-Path $env:ProgramFiles 'Microsoft\Edge\Application\msedge.exe')
    ) | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -First 1
}

# 和 Mac 版一样用独立的应用窗口打开，并且最大化（桌面分辨率跟着窗口走）：优先 Chrome，其次 Edge（Windows 10/11 自带），都没有时用默认浏览器
function Open-Desktop([string]$url) {
    $browser = Get-Browser
    if ($browser) {
        $title = Get-EnvValue 'UI_TITLE'; if (-not $title) { $title = 'Desktop' }
        Open-AppWindow $browser $url $title
    } else { Start-Process $url }
}

# 桌面图标「GoldCage 金丝笼」：第一次启动成功后放一个，双击直接用浏览器的独立窗口打开桌面网页
# （Docker Desktop 开机自启、容器常驻后台，所以不经过脚本）。项目搬家、端口或浏览器变了会自动更新；
# 用户自己删掉后不再放回（.env 里记 DESKTOP_SHORTCUT=1）
function Update-DesktopShortcut([string]$url) {
    try {
        $browser = Get-Browser
        if (-not $browser) { return }
        $desk = [Environment]::GetFolderPath('Desktop')
        if (-not $desk) { return }
        $lnk = Join-Path $desk 'GoldCage 金丝笼.lnk'
        $arguments = "--app=$url --start-maximized"
        $icon = Join-Path $Root 'docs\assets\favicon.ico'
        if (Test-Path -LiteralPath $icon) { $iconLoc = "$icon,0" } else { $iconLoc = "$browser,0" }
        $ws = New-Object -ComObject WScript.Shell
        $isNew = -not (Test-Path -LiteralPath $lnk)
        if (-not $isNew) {
            $cur = $ws.CreateShortcut($lnk)
            if ($cur.TargetPath -eq $browser -and $cur.Arguments -eq $arguments -and $cur.IconLocation -eq $iconLoc) { return }
        } elseif (Get-EnvValue 'DESKTOP_SHORTCUT') {
            return
        }
        $s = $ws.CreateShortcut($lnk)
        $s.TargetPath = $browser
        $s.Arguments = $arguments
        $s.WorkingDirectory = Split-Path -Parent $browser
        $s.IconLocation = $iconLoc
        $s.Description = '打开 GoldCage 隔离桌面'
        $s.Save()
        Set-EnvValue 'DESKTOP_SHORTCUT' '1'
        if ($isNew) { Write-Host "已在桌面放了「GoldCage 金丝笼」图标，以后双击它就能直接打开。" -ForegroundColor Green }
    } catch { }
}

function Ensure-Docker {
    docker info *> $null
    if ($LASTEXITCODE -eq 0) { return }
    Write-Host "正在启动 Docker Desktop..."
    $exe = Join-Path $env:ProgramFiles 'Docker\Docker\Docker Desktop.exe'
    if (Test-Path $exe) { Start-Process $exe }
    for ($i = 0; $i -lt 60; $i++) {
        Start-Sleep -Seconds 2
        docker info *> $null
        if ($LASTEXITCODE -eq 0) { return }
    }
    Fail "Docker 没有启动成功，请手动打开 Docker Desktop 后重试"
}

# 每台安装独立的主机名和数据卷名：缺失或还是旧版本固定默认值时生成，之后保持不变
function Ensure-Identity {
    $h = Get-EnvValue 'BOX_HOSTNAME'
    if (-not $h -or $h -eq 'debian-desktop') {
        $names = 'alex amy andrew anna ben beth brian carlos chris claire daniel david diana emily emma eric ethan grace hannah henry isaac jack james jason jenny jessica john jordan josh julia kate kevin kyle laura leo linda lucas luke maria mark matt maya megan michael mike nate nick nina noah olivia omar paul peter rachel ryan sam sara sean sophia steve tom tony tyler victor will zoe' -split ' '
        $suf = 'desktop desktop desktop pc pc workstation linux debian dev home office tower' -split ' '
        $h = (Get-Random -InputObject $names) + '-' + (Get-Random -InputObject $suf)
        Set-EnvValue 'BOX_HOSTNAME' $h
        Write-Host "已生成主机名：$h"
    }
    $vol = Get-EnvValue 'DATA_VOLUME'
    if (-not $vol) {
        docker volume inspect claudebox-home *> $null
        if ($LASTEXITCODE -eq 0) { $vol = 'claudebox-home' } else { $vol = 'desktop_config' }
        Set-EnvValue 'DATA_VOLUME' $vol
    }
    if (-not (Get-EnvValue 'DATA_DIR')) {
        docker volume create $vol | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "无法创建数据卷 $vol，请检查卷名和存储空间" }
    }
}

# ---------- 就绪检查 ----------
function Test-DesktopReady([int]$Port, [string]$Expected = '', [bool]$Strict = $false) {
    $binding = docker compose port net 3000 2>$null
    if ($LASTEXITCODE -ne 0 -or $binding -ne "127.0.0.1:$Port") { return $false }
    $cid = docker compose ps -q desktop 2>$null
    if ($LASTEXITCODE -ne 0 -or -not $cid) { return $false }
    if ($Expected) {
        $actual = docker inspect -f '{{.Image}}' $cid 2>$null
        if ($LASTEXITCODE -ne 0 -or $actual -ne $Expected) { return $false }
    }
    try {
        $web = Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 -MaximumRedirection 0 -ErrorAction Stop "http://127.0.0.1:$Port/"
        if ($web.StatusCode -ne 200) { return $false }
    } catch { return $false }
    $labels = docker inspect -f '{{.Config.Labels}}' $cid 2>$null
    if ($LASTEXITCODE -ne 0) { return $false }
    if ($labels -like '*io.goldcage.desktop:native-v3*') {
        docker exec $cid /usr/local/bin/box-ready --session *> $null
        return ($LASTEXITCODE -eq 0)
    }
    if ($Strict) { return $false }
    docker exec $cid pgrep -x xfce4-session *> $null
    if ($LASTEXITCODE -ne 0) { return $false }
    Write-Warning "旧版镜像：请备份后运行 windows\rebuild.bat 升级原生桌面。"
    return $true
}

function Wait-Desktop([int]$Port, [string]$Expected, [bool]$Strict, [int]$Seconds = 300) {
    $timer = [Diagnostics.Stopwatch]::StartNew()
    while ($timer.Elapsed.TotalSeconds -lt $Seconds) {
        if (Test-DesktopReady $Port $Expected $Strict) { return }
        Start-Sleep -Seconds 2
    }
    docker compose ps | Out-Host
    docker compose exec -T desktop /usr/local/bin/box-ready --session | Out-Host
    throw "桌面自检超时。请检查端口 $Port，运行 docker compose logs --tail=80 net desktop（分享前请脱敏）。"
}

function Assert-DesktopPort([int]$Port) {
    if ($Port -lt 1 -or $Port -gt 65535) { throw 'DESKTOP_PORT 应为 1 到 65535' }
    if ((docker compose port net 3000 2>$null) -eq "127.0.0.1:$Port") { return }
    $client = New-Object Net.Sockets.TcpClient
    try {
        try { $busy = $client.ConnectAsync('127.0.0.1', $Port).Wait(1000) -and $client.Connected }
        catch { $busy = $false }
    } finally { $client.Close() }
    if ($busy -and (docker compose -p claudebox port net 3000 2>$null) -ne "127.0.0.1:$Port") {
        throw "端口 $Port 已被其他程序占用，请检查 DESKTOP_PORT"
    }
}

function Backup-Desktop([string]$Image, [string]$DataDir, [string]$Volume) {
    $folder = Join-Path $HOME 'goldcage-backups'
    if ($DataDir) {
        $source = (Resolve-Path -LiteralPath $DataDir -ErrorAction Stop).ProviderPath
        $prefix = $source.TrimEnd('\','/') + [IO.Path]::DirectorySeparatorChar
        if (($folder + [IO.Path]::DirectorySeparatorChar).StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) {
            throw '备份目录在 DATA_DIR 内，请先将备份目标改到数据目录以外'
        }
        $mount = "type=bind,source=$source,target=/src,readonly"
    } else {
        docker volume inspect $Volume *> $null
        if ($LASTEXITCODE -ne 0) { throw "找不到数据卷 $Volume" }
        $mount = "type=volume,source=$Volume,target=/src,readonly"
    }
    New-Item -ItemType Directory -Force -Path $folder -ErrorAction Stop | Out-Null
    $name = 'desktop-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '.tar.gz'
    $partial = Join-Path $folder ($name + '.partial')
    $dest = Join-Path $folder $name
    Write-Host "只读备份 /config 到 $dest（含登录凭据，请妥善保管）"
    docker run --rm --network none --entrypoint tar --mount $mount -v "$($folder):/bak" $Image czf "/bak/$name.partial" -C /src .
    if ($LASTEXITCODE -ne 0) { throw '备份失败，请检查磁盘空间和目录权限' }
    docker run --rm --network none --entrypoint tar -v "$($folder):/bak:ro" $Image tzf "/bak/$name.partial" >$null
    if ($LASTEXITCODE -ne 0) { throw '备份校验失败' }
    Move-Item -LiteralPath $partial -Destination $dest -ErrorAction Stop
    Write-Host "已验证备份：$dest"
}

function Rebuild-Desktop([string]$Image, [int]$Port, [string]$DataDir) {
    $cid = docker compose ps -a -q desktop
    if ($LASTEXITCODE -ne 0) { throw '无法确认旧容器状态' }
    $old = $null
    $saved = 'goldcage-recovery:windows-' + (Get-Date -Format 'yyyyMMddHHmmssfff')
    if ($cid) {
        # Reject data-source changes before building or stopping anything.
        $mounts = docker inspect -f '{{json .Mounts}}' $cid
        if ($LASTEXITCODE -ne 0) { throw '无法读取原容器挂载' }
        $config = @($mounts | ConvertFrom-Json | ForEach-Object { $_ } | Where-Object { $_.Destination -eq '/config' })
        if ($config.Count -ne 1) { throw '未找到唯一的 /config 挂载' }
        if ($DataDir) {
            $source = (Clean-Path $config[0].Source) -replace '^/(run/desktop/mnt/host|host_mnt|mnt/host|mnt)/([a-zA-Z])/', '$2:/'
            if ($config[0].Type -ne 'bind' -or $source -ne (Clean-Path $DataDir)) {
                throw '当前 /config 与 DATA_DIR 不一致，请先核对数据目录，未停止原容器。'
            }
        } elseif ($config[0].Type -ne 'volume' -or $config[0].Name -ne (Get-EnvValue 'DATA_VOLUME')) {
            throw '当前 /config 与 DATA_VOLUME 不一致，请核对数据卷。'
        }
        $old = docker inspect -f '{{.Image}}' $cid
        if ($LASTEXITCODE -ne 0 -or -not $old) { throw '无法读取原容器镜像' }
        $running = docker inspect -f '{{.State.Running}}' $cid
        if ($LASTEXITCODE -ne 0) { throw '无法确认原容器是否运行' }
        docker tag $old $saved
        if ($LASTEXITCODE -ne 0) { throw '保留旧镜像失败，已中止' }
        Write-Host "回滚镜像：$saved"
    }
    $phase = 'build'
    try {
        docker compose build --pull desktop
        if ($LASTEXITCODE -ne 0) { throw '构建失败，未停止原容器' }
        $new = docker image inspect -f '{{.Id}}' $Image
        if ($LASTEXITCODE -ne 0 -or -not $new) { throw '无法读取新镜像 ID' }
        docker run --rm --network none --entrypoint /usr/local/bin/box-ready $new --image
        if ($LASTEXITCODE -ne 0) { throw '新版桌面组件校验失败，未停止原容器' }
        if ($cid -and $running -eq 'true') {
            docker compose stop desktop
            if ($LASTEXITCODE -ne 0) { throw '旧容器停止失败，已中止' }
        }
        $phase = 'backup'
        Backup-Desktop $new $DataDir (Get-EnvValue 'DATA_VOLUME')
        $phase = 'switch'
        docker compose up -d --no-build
        if ($LASTEXITCODE -ne 0) { throw '新版桌面启动失败' }
        Wait-Desktop $Port $new $true
    } catch {
        $why = $_.Exception.Message
        if (-not $old) { throw "$why；没有可回滚的旧容器镜像。" }
        docker tag $saved $Image
        if ($LASTEXITCODE -ne 0) { throw "$why；无法恢复标签，请保留 $saved 手动处理。" }
        if ($phase -eq 'switch') {
            docker compose up -d --no-build
            if ($LASTEXITCODE -ne 0) { throw "$why；旧镜像启动失败：$saved" }
        } elseif ($phase -eq 'backup' -and $running -eq 'true') {
            docker compose start desktop
            if ($LASTEXITCODE -ne 0) { throw "$why；原容器启动失败。" }
        } else { throw $why }
        try { Wait-Desktop $Port $old $false }
        catch { throw "$why；旧镜像也未通过自检。请保留 $saved 和备份手动检查。" }
        throw "$why；已验证原桌面恢复，未自动覆盖用户数据。"
    }
}

# ---------- 启动 ----------
function Start-Box {
    Ensure-Docker
    $port = Get-EnvValue 'DESKTOP_PORT'; if (-not $port) { $port = '3000' }
    $url = "http://127.0.0.1:$port"
    Assert-DesktopPort $port
    if ($Action -eq 'start' -and (Test-DesktopReady $port)) {
        Open-Desktop $url
        Update-DesktopShortcut $url
        return
    }
    if ($Action -eq 'rebuild') {
        $existing = Get-EnvValue 'DATA_DIR'
        if ($existing -and -not (Test-Path -LiteralPath $existing -PathType Container)) {
            throw 'DATA_DIR 不存在，请先检查路径或外接磁盘'
        }
    } else { Setup-Dirs $false }
    $d = Get-EnvValue 'DATA_DIR'
    Write-Host ""
    if ($d) { Write-Host "数据目录：$d" } else { Write-Host "数据目录：（Docker 内部存储）" }

    Ensure-Identity
    # 平时直接用本机已有的镜像启动，不检查更新（更新镜像请双击 windows\rebuild.bat）；只有第一次没有镜像时才构建
    $img = Get-EnvValue 'DESKTOP_IMAGE'; if (-not $img) { $img = 'goldcage-desktop:latest' }
    docker image inspect $img *> $null
    if ($Action -ne 'rebuild' -and $LASTEXITCODE -ne 0) {
        Write-Host "第一次运行要下载并构建桌面镜像（约 6 GB），通常需要 10–30 分钟，请不要关闭这个窗口。" -ForegroundColor Yellow
        docker compose build
        if ($LASTEXITCODE -ne 0) { Fail "镜像构建失败，请根据上面的报错排查，或附上这段输出到项目 Issue 反馈" }
    }

    if ($Action -eq 'rebuild') {
        if (docker ps -aq --filter label=com.docker.compose.project=claudebox) {
            throw '请先用 start.bat 完成旧项目迁移，再重建。'
        }
        Rebuild-Desktop $img $port $d
    } else {
        # Docker 虚拟机里有 DMI 硬件信息时，启用伪造覆盖层
        Remove-Item -LiteralPath (Join-Path $Root 'compose.override.yaml') -ErrorAction SilentlyContinue
        docker compose run --rm --no-deps -T --entrypoint test desktop -d /sys/devices/virtual/dmi/id *> $null
        if ($LASTEXITCODE -eq 0) { Copy-Item (Join-Path $Root 'compose.dmi.yaml') (Join-Path $Root 'compose.override.yaml') -Force }

        # 项目改名前（ClaudeBox）的旧容器属于 compose 项目 claudebox：先移除，否则会抢同一个端口（数据卷保留）
        $legacy = docker ps -aq --filter label=com.docker.compose.project=claudebox
        if ($legacy) { docker compose -p claudebox down *> $null }

        docker compose up -d
        if ($LASTEXITCODE -ne 0) { throw '启动失败，请检查 docker compose ps 和端口映射' }
        Write-Host "等待桌面就绪..."
        Wait-Desktop $port '' $false
    }
    Open-Desktop $url
    Write-Host "GoldCage 已启动：$url（建议用 Chrome 或 Edge 打开，剪贴板才能双向使用）" -ForegroundColor Green
    Update-DesktopShortcut $url
    Start-Sleep -Seconds 5
}

# 从 Windows 这一侧试一次代理：本机代理用 127.0.0.1，局域网代理用填写的地址
function Test-Proxy([string]$ProxyHost, [int]$Port) {
    $h = $ProxyHost
    if ($h -eq 'host.docker.internal') { $h = '127.0.0.1' }
    $curl = Join-Path $env:SystemRoot 'System32\curl.exe'
    if (Test-Path -LiteralPath $curl) {
        $code = & $curl -s -o NUL -m 8 -w '%{http_code}' --socks5-hostname "${h}:$Port" 'https://www.gstatic.com/generate_204' 2>$null
        return ($code -eq '204')
    }
    $c = New-Object Net.Sockets.TcpClient
    try { return ($c.ConnectAsync($h, $Port).Wait(3000) -and $c.Connected) } catch { return $false } finally { $c.Close() }
}

# 首次使用（例如刚克隆开源仓库）：从 .example 模板生成本机配置，并询问上游代理
$Example = Join-Path $Root '.env.example'
if (-not (Test-Path -LiteralPath $EnvFile) -and (Test-Path -LiteralPath $Example)) {
    Copy-Item -LiteralPath $Example -Destination $EnvFile
    # 模板按 Mac Retina 屏默认 2 倍缩放；Windows 按系统显示缩放选：200% 及以上用 2，其余用 1
    $dpi = (Get-ItemProperty 'HKCU:\Control Panel\Desktop\WindowMetrics' -Name AppliedDPI -ErrorAction SilentlyContinue).AppliedDPI
    if (-not $dpi) { $dpi = 96 }
    if ($dpi -ge 192) { Set-EnvValue 'BOX_SCALE' '2' } else { Set-EnvValue 'BOX_SCALE' '1' }
}
$SingBox = Join-Path $Root 'proxy/sing-box.json'
$SingBoxExample = Join-Path $Root 'proxy/sing-box.json.example'
if (-not (Test-Path -LiteralPath $SingBox) -and (Test-Path -LiteralPath $SingBoxExample)) {
    Write-Host ""
    Write-Host "【首次配置：上游代理】" -ForegroundColor Cyan
    Write-Host "  容器的全部流量会经 sing-box 透明网关转发到这个代理，它要同时支持 SOCKS5 和 HTTP（混合端口）。"
    Write-Host "  代理软件装在这台电脑上：只填端口，例如 7890"
    Write-Host "  代理在局域网另一台电脑上：填 IP:端口，例如 192.168.1.10:7890（那台电脑的代理要开启「允许局域网连接」）"
    while ($true) {
        $raw = Read-Host "  请输入代理（直接回车默认 7890）"
        if ($null -eq $raw) { Fail "没有读到输入，请双击 windows\start.bat 运行" }
        $ans = $raw.Trim() -replace '^[A-Za-z0-9]+://', '' -replace '/+$', ''
        if ($ans -eq '') { $ans = '7890' }
        if ($ans -match '^([0-9]{1,5})$') { $proxyHost = 'host.docker.internal'; $port = [int]$Matches[1] }
        elseif ($ans -match '^([A-Za-z0-9.\-]+):([0-9]{1,5})$') { $proxyHost = $Matches[1]; $port = [int]$Matches[2] }
        else { Write-Host "  ✗ 格式不对：只填端口（7890），或者填 IP:端口（192.168.1.10:7890）" -ForegroundColor Yellow; continue }
        if ($port -lt 1 -or $port -gt 65535) { Write-Host "  ✗ 端口要在 1 到 65535 之间" -ForegroundColor Yellow; continue }
        # 容器里的 127.0.0.1 是容器自己，本机代理要经 host.docker.internal 访问
        if ($proxyHost -in 'localhost', '127.0.0.1') { $proxyHost = 'host.docker.internal' }
        Write-Host "  正在测试代理..." -NoNewline
        if (Test-Proxy $proxyHost $port) { Write-Host " 可以连通" -ForegroundColor Green; break }
        Write-Host " 连不通" -ForegroundColor Yellow
        $yn = Read-Host "  请确认代理软件开着、端口没填错。直接回车重新填写，输入 y 仍然使用这个地址"
        if ($null -eq $yn) { Fail "没有读到输入，请双击 windows\start.bat 运行" }
        if ($yn -match '^[yY]') { break }
    }
    $json = [IO.File]::ReadAllText($SingBoxExample)
    $json = $json -replace '"server": "host\.docker\.internal"', ('"server": "' + $proxyHost + '"')
    $json = $json -replace '"server_port": [0-9]+', ('"server_port": ' + $port)
    [IO.File]::WriteAllText($SingBox, $json, (New-Object Text.UTF8Encoding($false)))
    if (Test-Path -LiteralPath $EnvFile) { Set-EnvValue 'PROXY_URL' "http://${proxyHost}:$port" }
    if ($proxyHost -eq 'host.docker.internal') { $shown = "本机端口 $port" } else { $shown = "${proxyHost}:$port" }
    Write-Host "  已写入上游代理：$shown" -ForegroundColor Green
}
if (-not (Test-Path -LiteralPath $EnvFile)) { Fail "找不到 .env 配置文件，也没有 .env.example 模板，请确认项目文件完整" }

if ($Action -eq 'config') {
    Setup-Dirs $true
    Write-Host ""
    Write-Host "提示：数据目录改了以后，之前的登录状态不会自动搬过去，需要重新登录（或者自己把旧目录里的文件拷过去）。"
    $yn = Read-Host "现在重启 GoldCage 让新目录生效？(Y/n)"
    if ($yn -match '^[nN]') { exit 0 }
    docker compose down *> $null
}
try { Start-Box } catch { Fail $_.Exception.Message }
