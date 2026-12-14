# 启动后端 (8088) + 前端 (5173)
param()
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\common.ps1"

$root = Get-PortableRoot
Import-TtEnv
Use-PortableToolsIfPresent

$r = Get-EnvReport
if (-not $r.JavaOK -or -not $r.MavenOK -or -not $r.NodeOK) {
    Write-EnvReport $r
    throw "环境不完整，请先运行 .\setup.ps1"
}

$runDir = Join-Path $root "runtime"
New-Item -ItemType Directory -Force -Path $runDir | Out-Null
$backendLog = Join-Path $runDir "backend.log"
$frontendLog = Join-Path $runDir "frontend.log"
$backendPidFile = Join-Path $runDir "backend.pid"
$frontendPidFile = Join-Path $runDir "frontend.pid"

function Test-PortInUse([int]$Port) {
    try {
        $c = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
        return [bool]$c
    } catch {
        return $false
    }
}

if (Test-PortInUse 8088) {
    Write-Host "端口 8088 已被占用，跳过后端启动（可能已在运行）" -ForegroundColor Yellow
} else {
    Write-Host "启动后端 Spring Boot (8088) ..." -ForegroundColor Cyan
    $be = Join-Path $root "backend"
    $backendCmd = @"
`$ErrorActionPreference='Continue'
Set-Location '$be'
`$env:MYSQL_HOST='$($env:MYSQL_HOST)'
`$env:MYSQL_PORT='$($env:MYSQL_PORT)'
`$env:MYSQL_DB='$($env:MYSQL_DB)'
`$env:MYSQL_USER='$($env:MYSQL_USER)'
`$env:MYSQL_PASSWORD='$($env:MYSQL_PASSWORD)'
`$env:JAVA_HOME='$($env:JAVA_HOME)'
`$env:PATH='$($env:PATH)'
mvn -DskipTests spring-boot:run *>&1 | Tee-Object -FilePath '$backendLog'
"@
    $backendScript = Join-Path $runDir "run-backend.ps1"
    Set-Content -Path $backendScript -Value $backendCmd -Encoding UTF8
    $bp = Start-Process -FilePath "powershell.exe" -ArgumentList @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $backendScript) -WindowStyle Minimized -PassThru
    Set-Content -Path $backendPidFile -Value $bp.Id
    Write-Host "后端已后台启动 PID=$($bp.Id)，日志: $backendLog" -ForegroundColor Green
}

if (Test-PortInUse 5173) {
    Write-Host "端口 5173 已被占用，跳过前端启动（可能已在运行）" -ForegroundColor Yellow
} else {
    Write-Host "启动前端 Vite (5173) ..." -ForegroundColor Cyan
    $fe = Join-Path $root "frontend"
    if (-not (Test-Path (Join-Path $fe "node_modules"))) {
        Write-Host "未找到 node_modules，正在 npm install ..." -ForegroundColor Yellow
        Push-Location $fe
        npm install
        Pop-Location
    }
    $frontendCmd = @"
`$ErrorActionPreference='Continue'
Set-Location '$fe'
`$env:PATH='$($env:PATH)'
npm run dev -- --host 0.0.0.0 --port 5173 *>&1 | Tee-Object -FilePath '$frontendLog'
"@
    $frontendScript = Join-Path $runDir "run-frontend.ps1"
    Set-Content -Path $frontendScript -Value $frontendCmd -Encoding UTF8
    $fp = Start-Process -FilePath "powershell.exe" -ArgumentList @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $frontendScript) -WindowStyle Minimized -PassThru
    Set-Content -Path $frontendPidFile -Value $fp.Id
    Write-Host "前端已后台启动 PID=$($fp.Id)，日志: $frontendLog" -ForegroundColor Green
}

Write-Host ""
Write-Host "等待服务就绪（约 20~60 秒，首次编译更久）..." -ForegroundColor DarkGray
$deadline = (Get-Date).AddMinutes(3)
$backendReady = $false
$frontendReady = $false
while ((Get-Date) -lt $deadline) {
    if (-not $backendReady) {
        try {
            $resp = Invoke-WebRequest -Uri "http://127.0.0.1:8088" -UseBasicParsing -TimeoutSec 2 -ErrorAction SilentlyContinue
            if ($resp.StatusCode -ge 200) { $backendReady = $true }
        } catch {
            # Spring 未就绪时常见连接失败
            if (Test-PortInUse 8088) { $backendReady = $true }
        }
    }
    if (-not $frontendReady) {
        if (Test-PortInUse 5173) { $frontendReady = $true }
    }
    if ($backendReady -and $frontendReady) { break }
    Start-Sleep -Seconds 2
}

Write-Host ""
Write-Host "======== 启动状态 ========" -ForegroundColor Cyan
Write-Host ("后端 8088 : {0}" -f ($(if ($backendReady -or (Test-PortInUse 8088)) { "运行中" } else { "启动中/查看日志" })))
Write-Host ("前端 5173 : {0}" -f ($(if ($frontendReady -or (Test-PortInUse 5173)) { "运行中" } else { "启动中/查看日志" })))
Write-Host "前端地址  : http://localhost:5173"
Write-Host "演示账号  : admin / admin"
Write-Host "日志目录  : $runDir"
Write-Host "停止服务  : .\stop.ps1"
Write-Host "==========================" -ForegroundColor Cyan

try {
    Start-Process "http://localhost:5173"
} catch {}
