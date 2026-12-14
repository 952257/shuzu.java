# 停止由 start.ps1 拉起的前后端进程
param()
$ErrorActionPreference = "Continue"
. "$PSScriptRoot\common.ps1"

$root = Get-PortableRoot
$runDir = Join-Path $root "runtime"

function Stop-PidFile([string]$File) {
    if (-not (Test-Path $File)) { return }
    $pidText = (Get-Content $File -ErrorAction SilentlyContinue | Select-Object -First 1)
    if (-not $pidText) { return }
    $procId = 0
    [void][int]::TryParse($pidText, [ref]$procId)
    if ($procId -le 0) { return }
    try {
        $p = Get-Process -Id $procId -ErrorAction SilentlyContinue
        if ($p) {
            Write-Host "结束进程 PID=$procId ($($p.ProcessName))" -ForegroundColor Yellow
            Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
            # 结束其子进程树（mvn/node 常挂在 powershell 下）
            Get-CimInstance Win32_Process -Filter "ParentProcessId=$procId" -ErrorAction SilentlyContinue |
                ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
        }
    } catch {}
    Remove-Item $File -Force -ErrorAction SilentlyContinue
}

Stop-PidFile (Join-Path $runDir "backend.pid")
Stop-PidFile (Join-Path $runDir "frontend.pid")

# 兜底：释放端口上的监听进程
foreach ($port in 8088, 5173) {
    try {
        $conns = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
        foreach ($c in $conns) {
            if ($c.OwningProcess) {
                Write-Host "释放端口 $port PID=$($c.OwningProcess)" -ForegroundColor Yellow
                Stop-Process -Id $c.OwningProcess -Force -ErrorAction SilentlyContinue
            }
        }
    } catch {}
}

Write-Host "已停止 TT 前后端（若仍占用端口请手动结束对应进程）" -ForegroundColor Green
