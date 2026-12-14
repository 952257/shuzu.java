# 只检查运行所需环境，不下载不修改
param()
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\common.ps1"
Import-TtEnv
Use-PortableToolsIfPresent
$r = Get-EnvReport
Write-EnvReport $r

$missing = @()
if (-not $r.JavaOK) { $missing += "JDK 17+" }
if (-not $r.MavenOK) { $missing += "Maven" }
if (-not $r.NodeOK) { $missing += "Node.js 18+" }
if (-not $r.NpmOK) { $missing += "npm" }
if (-not $r.MysqlPortOK) { $missing += "MySQL($($env:MYSQL_HOST):$($env:MYSQL_PORT))" }
if (-not $r.BackendDir) { $missing += "backend 源码" }
if (-not $r.FrontendDir) { $missing += "frontend 源码" }

if ($missing.Count -eq 0) {
    Write-Host "环境齐全，可执行 .\start.ps1" -ForegroundColor Green
    exit 0
}

Write-Host "缺少: $($missing -join ', ')" -ForegroundColor Red
Write-Host "请执行 .\setup.ps1 自动下载并配置" -ForegroundColor Yellow
exit 1
