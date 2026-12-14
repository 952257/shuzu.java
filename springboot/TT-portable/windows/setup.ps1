# 检测缺失组件 → 下载/安装 → 配置依赖与数据库
param(
    [switch]$SkipMysql,
    [switch]$InitSchema,
    [switch]$ImportDb
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\common.ps1"

$root = Get-PortableRoot
Import-TtEnv
if ($SkipMysql -or $env:TT_SKIP_MYSQL_INSTALL -eq "1") { $SkipMysql = $true }
if ($InitSchema -or $env:TT_INIT_SCHEMA -eq "1") { $InitSchema = $true }

Write-Host "TT 便携包根目录: $root" -ForegroundColor Cyan
New-Item -ItemType Directory -Force -Path (Get-ToolsDir) | Out-Null

Use-PortableToolsIfPresent
$r = Get-EnvReport
Write-EnvReport $r

# ---- JDK ----
if (-not $r.JavaOK) {
    Write-Host "`n[1/5] 安装 JDK 17 ..." -ForegroundColor Cyan
    $ok = Try-WingetInstall "EclipseAdoptium.Temurin.17.JDK" "Temurin JDK 17"
    Use-PortableToolsIfPresent
    if ((Get-JavaMajor) -lt 17) {
        Install-PortableJdk
        Use-PortableToolsIfPresent
    }
    if ((Get-JavaMajor) -lt 17) {
        throw "JDK 17 安装失败，请手动安装后重试。"
    }
    Write-Host "JDK OK: $(java -version 2>&1 | Select-Object -First 1)" -ForegroundColor Green
} else {
    Write-Host "`n[1/5] JDK 已就绪" -ForegroundColor Green
}

# ---- Maven ----
Use-PortableToolsIfPresent
if (-not (Test-Command "mvn")) {
    Write-Host "`n[2/5] 安装 Maven ..." -ForegroundColor Cyan
    $ok = Try-WingetInstall "Apache.Maven" "Maven"
    # 刷新 PATH（winget 新装可能在新会话才生效）
    $machinePath = [Environment]::GetEnvironmentVariable("Path", "Machine")
    $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
    $env:PATH = "$machinePath;$userPath;$env:PATH"
    Use-PortableToolsIfPresent
    if (-not (Test-Command "mvn")) {
        Install-PortableMaven
        Use-PortableToolsIfPresent
    }
    if (-not (Test-Command "mvn")) {
        throw "Maven 安装失败。"
    }
    Write-Host "Maven OK: $(mvn -v | Select-Object -First 1)" -ForegroundColor Green
} else {
    Write-Host "`n[2/5] Maven 已就绪" -ForegroundColor Green
}

# ---- Node ----
Use-PortableToolsIfPresent
$nodeOk = $false
if (Test-Command "node") {
    $v = (& node -v).TrimStart("v")
    if ($v -match '^(\d+)' -and [int]$Matches[1] -ge 18) { $nodeOk = $true }
}
if (-not $nodeOk) {
    Write-Host "`n[3/5] 安装 Node.js 18+ ..." -ForegroundColor Cyan
    Try-WingetInstall "OpenJS.NodeJS.LTS" "Node.js LTS" | Out-Null
    $machinePath = [Environment]::GetEnvironmentVariable("Path", "Machine")
    $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
    $env:PATH = "$machinePath;$userPath;$env:PATH"
    Use-PortableToolsIfPresent
    $nodeOk = $false
    if (Test-Command "node") {
        $v = (& node -v).TrimStart("v")
        if ($v -match '^(\d+)' -and [int]$Matches[1] -ge 18) { $nodeOk = $true }
    }
    if (-not $nodeOk) {
        Install-PortableNode
        Use-PortableToolsIfPresent
    }
    if (-not (Test-Command "node")) { throw "Node.js 安装失败。" }
    Write-Host "Node OK: $(node -v) / npm $(npm -v)" -ForegroundColor Green
} else {
    Write-Host "`n[3/5] Node.js 已就绪" -ForegroundColor Green
}

# ---- MySQL ----
Write-Host "`n[4/5] 检查 MySQL ..." -ForegroundColor Cyan
Use-PortableToolsIfPresent
$tcpOk = $false
try {
    $tcp = Test-NetConnection -ComputerName $env:MYSQL_HOST -Port ([int]$env:MYSQL_PORT) -WarningAction SilentlyContinue
    $tcpOk = [bool]$tcp.TcpTestSucceeded
} catch {}

if (-not $tcpOk -and -not $SkipMysql) {
    Write-Host "MySQL 端口未通，尝试 winget 安装 MySQL ..." -ForegroundColor Yellow
    Try-WingetInstall "Oracle.MySQL" "MySQL" | Out-Null
    Start-Sleep -Seconds 3
    try {
        $tcp = Test-NetConnection -ComputerName $env:MYSQL_HOST -Port ([int]$env:MYSQL_PORT) -WarningAction SilentlyContinue
        $tcpOk = [bool]$tcp.TcpTestSucceeded
    } catch {}
}

$dump = Join-Path $root "db\TT.sql"
if (-not $tcpOk) {
    Write-Host @"

警告: 无法连上 MySQL $($env:MYSQL_HOST):$($env:MYSQL_PORT)
请任选其一：
  1) 本机安装并启动 MySQL 8，创建库 TT
  2) 修改 config\env.ps1 指向已有数据库
  3) 安装完成后导入完整备份：
       .\setup.ps1 -ImportDb
     或只要演示数据：
       mysql -u root -p < ..\backend\src\main\resources\db\schema.sql
       mysql -u root -p TT < ..\backend\src\main\resources\db\seed_demo.sql

"@ -ForegroundColor Yellow
} else {
    Write-Host "MySQL 端口可达" -ForegroundColor Green
    if ($ImportDb) {
        if (-not (Test-Path $dump)) { throw "找不到数据库备份: $dump" }
        if (-not (Test-Command "mysql")) { throw "未找到 mysql 客户端，无法导入 db\TT.sql" }
        Write-Host "导入 db\TT.sql（会重建并覆盖数据库 $($env:MYSQL_DB)）..." -ForegroundColor Yellow
        $env:MYSQL_PWD = $env:MYSQL_PASSWORD
        $import = Start-Process -FilePath "mysql" -ArgumentList @(
            "-h", $env:MYSQL_HOST,
            "-P", $env:MYSQL_PORT,
            "-u", $env:MYSQL_USER,
            "--default-character-set=utf8mb4"
        ) -RedirectStandardInput $dump -Wait -PassThru -NoNewWindow
        Remove-Item Env:MYSQL_PWD -ErrorAction SilentlyContinue
        if ($import.ExitCode -ne 0) { throw "导入 TT.sql 失败，退出码 $($import.ExitCode)" }
        Write-Host "数据库导入完成" -ForegroundColor Green
    } elseif ($InitSchema -and (Test-Command "mysql")) {
        $schema = Join-Path $root "backend\src\main\resources\db\schema.sql"
        $seed = Join-Path $root "backend\src\main\resources\db\seed_demo.sql"
        Write-Host "执行 schema.sql（含 DROP，慎用）..." -ForegroundColor Yellow
        $env:MYSQL_PWD = $env:MYSQL_PASSWORD
        Get-Content -Path $schema -Raw -Encoding UTF8 | & mysql -h $env:MYSQL_HOST -P $env:MYSQL_PORT -u $env:MYSQL_USER --default-character-set=utf8mb4
        if (Test-Path $seed) {
            Get-Content -Path $seed -Raw -Encoding UTF8 | & mysql -h $env:MYSQL_HOST -P $env:MYSQL_PORT -u $env:MYSQL_USER --default-character-set=utf8mb4 $env:MYSQL_DB
        }
        Remove-Item Env:MYSQL_PWD -ErrorAction SilentlyContinue
        Write-Host "数据库初始化完成" -ForegroundColor Green
    } elseif (-not (Test-Command "mysql")) {
        Write-Host "未找到 mysql 客户端；请自行建库 TT 并导入 db\TT.sql 或 schema/seed。" -ForegroundColor DarkYellow
    } else {
        Write-Host "导入当前电脑的完整数据: .\setup.ps1 -ImportDb" -ForegroundColor DarkGray
        Write-Host "只要空演示库: .\setup.ps1 -InitSchema" -ForegroundColor DarkGray
    }
}

# ---- 前端依赖 ----
Write-Host "`n[5/5] 安装前端 npm 依赖 ..." -ForegroundColor Cyan
Use-PortableToolsIfPresent
$fe = Join-Path $root "frontend"
Push-Location $fe
try {
    if (-not (Test-Path "node_modules")) {
        npm install
    } else {
        Write-Host "node_modules 已存在，跳过 npm install（如需重装请删掉该目录）" -ForegroundColor DarkGray
    }
} finally {
    Pop-Location
}

# ---- 预下载 Maven 依赖（可选加速首次启动）----
Write-Host "`n预下载后端 Maven 依赖 ..." -ForegroundColor Cyan
$be = Join-Path $root "backend"
Push-Location $be
try {
    mvn -q -DskipTests dependency:resolve
} catch {
    Write-Host "Maven 依赖下载警告: $($_.Exception.Message)" -ForegroundColor DarkYellow
} finally {
    Pop-Location
}

Write-Host "`n======== setup 完成 ========" -ForegroundColor Green
Write-EnvReport (Get-EnvReport)
Write-Host "下一步: .\start.ps1" -ForegroundColor Cyan
Write-Host "浏览器: http://localhost:5173  账号 admin / admin" -ForegroundColor Cyan
