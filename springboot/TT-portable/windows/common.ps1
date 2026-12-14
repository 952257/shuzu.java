# 公共函数：供 check / setup / start / stop 调用
$ErrorActionPreference = "Stop"

function Get-PortableRoot {
    return (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
}

function Get-ToolsDir {
    return (Join-Path (Get-PortableRoot) "tools")
}

function Import-TtEnv {
    $envFile = Join-Path (Get-PortableRoot) "config\env.ps1"
    if (Test-Path $envFile) {
        . $envFile
        Write-Host "[env] loaded $envFile" -ForegroundColor DarkGray
    }
    if (-not $env:MYSQL_HOST) { $env:MYSQL_HOST = "localhost" }
    if (-not $env:MYSQL_PORT) { $env:MYSQL_PORT = "3306" }
    if (-not $env:MYSQL_DB) { $env:MYSQL_DB = "TT" }
    if (-not $env:MYSQL_USER) { $env:MYSQL_USER = "root" }
    if (-not $env:MYSQL_PASSWORD) { $env:MYSQL_PASSWORD = "hjx127307" }
}

function Test-Command($Name) {
    return [bool](Get-Command $Name -ErrorAction SilentlyContinue)
}

function Get-JavaMajor {
    try {
        $out = & java -version 2>&1 | Out-String
        if ($out -match 'version "(\d+)') { return [int]$Matches[1] }
        if ($out -match 'version "1\.(\d+)') { return [int]$Matches[1] }
    } catch {}
    return 0
}

function Ensure-PathPrepend([string]$Dir) {
    if (-not (Test-Path $Dir)) { return }
    if ($env:PATH -notlike "*$Dir*") {
        $env:PATH = "$Dir;$env:PATH"
    }
}

function Use-PortableToolsIfPresent {
    $tools = Get-ToolsDir
    $jdkBin = Join-Path $tools "jdk\bin"
    $mvnBin = Join-Path $tools "maven\bin"
    $nodeBin = Join-Path $tools "node"
    if (Test-Path $jdkBin) {
        Ensure-PathPrepend $jdkBin
        $env:JAVA_HOME = (Resolve-Path (Join-Path $tools "jdk")).Path
    }
    if (Test-Path $mvnBin) {
        Ensure-PathPrepend $mvnBin
        $env:MAVEN_HOME = (Resolve-Path (Join-Path $tools "maven")).Path
    }
    if (Test-Path $nodeBin) {
        Ensure-PathPrepend $nodeBin
    }
}

function Get-EnvReport {
    Use-PortableToolsIfPresent
    $javaMajor = Get-JavaMajor
    $hasJava = $javaMajor -ge 17
    $hasMvn = Test-Command "mvn"
    $hasNode = Test-Command "node"
    $nodeMajor = 0
    if ($hasNode) {
        try {
            $v = (& node -v).TrimStart("v")
            if ($v -match '^(\d+)') { $nodeMajor = [int]$Matches[1] }
        } catch {}
    }
    $hasNpm = Test-Command "npm"
    $hasMysql = Test-Command "mysql"
    $mysqlPortOpen = $false
    try {
        $tcp = Test-NetConnection -ComputerName $env:MYSQL_HOST -Port ([int]$env:MYSQL_PORT) -WarningAction SilentlyContinue -ErrorAction SilentlyContinue
        $mysqlPortOpen = [bool]$tcp.TcpTestSucceeded
    } catch {}

    return [ordered]@{
        JavaOK       = $hasJava
        JavaMajor    = $javaMajor
        MavenOK      = $hasMvn
        NodeOK       = ($hasNode -and $nodeMajor -ge 18)
        NodeMajor    = $nodeMajor
        NpmOK        = $hasNpm
        MysqlClient  = $hasMysql
        MysqlPortOK  = $mysqlPortOpen
        WingetOK     = (Test-Command "winget")
        BackendDir   = (Test-Path (Join-Path (Get-PortableRoot) "backend\pom.xml"))
        FrontendDir  = (Test-Path (Join-Path (Get-PortableRoot) "frontend\package.json"))
    }
}

function Write-EnvReport($R) {
    Write-Host ""
    Write-Host "======== TT 环境检查 ========" -ForegroundColor Cyan
    Write-Host ("JDK 17+      : {0} (检测到 major={1})" -f ($(if ($R.JavaOK) { "OK" } else { "MISSING" }), $R.JavaMajor))
    Write-Host ("Maven        : {0}" -f ($(if ($R.MavenOK) { "OK" } else { "MISSING" })))
    Write-Host ("Node.js 18+  : {0} (检测到 major={1})" -f ($(if ($R.NodeOK) { "OK" } else { "MISSING" }), $R.NodeMajor))
    Write-Host ("npm          : {0}" -f ($(if ($R.NpmOK) { "OK" } else { "MISSING" })))
    Write-Host ("mysql 客户端 : {0}" -f ($(if ($R.MysqlClient) { "OK" } else { "MISSING" })))
    Write-Host ("MySQL 端口   : {0} ({1}:{2})" -f ($(if ($R.MysqlPortOK) { "OK" } else { "CLOSED" }), $env:MYSQL_HOST, $env:MYSQL_PORT))
    Write-Host ("winget       : {0}" -f ($(if ($R.WingetOK) { "OK" } else { "MISSING" })))
    Write-Host ("backend 源码 : {0}" -f ($(if ($R.BackendDir) { "OK" } else { "MISSING" })))
    Write-Host ("frontend 源码: {0}" -f ($(if ($R.FrontendDir) { "OK" } else { "MISSING" })))
    Write-Host "=============================" -ForegroundColor Cyan
    Write-Host ""
}

function Expand-ZipSafe([string]$Zip, [string]$Dest) {
    if (Test-Path $Dest) { Remove-Item -Recurse -Force $Dest }
    New-Item -ItemType Directory -Force -Path $Dest | Out-Null
    Expand-Archive -Path $Zip -DestinationPath $Dest -Force
}

function Move-SingleChildUp([string]$Dir) {
    $children = Get-ChildItem $Dir
    if ($children.Count -eq 1 -and $children[0].PSIsContainer) {
        $tmp = Join-Path $Dir "_tmp_extract"
        Move-Item $children[0].FullName $tmp
        Get-ChildItem $tmp | Move-Item -Destination $Dir -Force
        Remove-Item $tmp -Recurse -Force
    }
}

function Download-File([string]$Url, [string]$OutFile) {
    Write-Host "下载: $Url" -ForegroundColor Yellow
    New-Item -ItemType Directory -Force -Path (Split-Path $OutFile) | Out-Null
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest -Uri $Url -OutFile $OutFile -UseBasicParsing
}

function Install-PortableJdk {
    $tools = Get-ToolsDir
    $jdkRoot = Join-Path $tools "jdk"
    if ((Test-Path (Join-Path $jdkRoot "bin\java.exe"))) {
        Write-Host "便携 JDK 已存在: $jdkRoot"
        return
    }
    $url = "https://api.adoptium.net/v3/binary/latest/17/ga/windows/x64/jdk/hotspot/normal/eclipse?project=jdk"
    $zip = Join-Path $tools "jdk17.zip"
    Download-File $url $zip
    $extract = Join-Path $tools "jdk-extract"
    Expand-ZipSafe $zip $extract
    Move-SingleChildUp $extract
    if (Test-Path $jdkRoot) { Remove-Item -Recurse -Force $jdkRoot }
    Rename-Item $extract "jdk"
    Remove-Item $zip -Force -ErrorAction SilentlyContinue
    Write-Host "便携 JDK 已就绪: $(Join-Path $tools 'jdk')" -ForegroundColor Green
}

function Install-PortableMaven {
    $tools = Get-ToolsDir
    $mvnRoot = Join-Path $tools "maven"
    if ((Test-Path (Join-Path $mvnRoot "bin\mvn.cmd"))) {
        Write-Host "便携 Maven 已存在: $mvnRoot"
        return
    }
    $url = "https://dlcdn.apache.org/maven/maven-3/3.9.9/binaries/apache-maven-3.9.9-bin.zip"
    $zip = Join-Path $tools "maven.zip"
    try {
        Download-File $url $zip
    } catch {
        $url = "https://archive.apache.org/dist/maven/maven-3/3.9.6/binaries/apache-maven-3.9.6-bin.zip"
        Download-File $url $zip
    }
    $extract = Join-Path $tools "maven-extract"
    Expand-ZipSafe $zip $extract
    Move-SingleChildUp $extract
    if (Test-Path $mvnRoot) { Remove-Item -Recurse -Force $mvnRoot }
    Rename-Item $extract "maven"
    Remove-Item $zip -Force -ErrorAction SilentlyContinue
    Write-Host "便携 Maven 已就绪: $mvnRoot" -ForegroundColor Green
}

function Install-PortableNode {
    $tools = Get-ToolsDir
    $nodeRoot = Join-Path $tools "node"
    if ((Test-Path (Join-Path $nodeRoot "node.exe"))) {
        Write-Host "便携 Node 已存在: $nodeRoot"
        return
    }
    $url = "https://nodejs.org/dist/v20.18.1/node-v20.18.1-win-x64.zip"
    $zip = Join-Path $tools "node.zip"
    Download-File $url $zip
    $extract = Join-Path $tools "node-extract"
    Expand-ZipSafe $zip $extract
    Move-SingleChildUp $extract
    if (Test-Path $nodeRoot) { Remove-Item -Recurse -Force $nodeRoot }
    Rename-Item $extract "node"
    Remove-Item $zip -Force -ErrorAction SilentlyContinue
    Write-Host "便携 Node 已就绪: $nodeRoot" -ForegroundColor Green
}

function Try-WingetInstall([string]$Id, [string]$Name) {
    if (-not (Test-Command "winget")) { return $false }
    Write-Host "尝试 winget 安装 $Name ($Id) ..." -ForegroundColor Yellow
    try {
        winget install --id $Id -e --accept-package-agreements --accept-source-agreements --silent
        return $true
    } catch {
        Write-Host "winget 安装 $Name 失败: $($_.Exception.Message)" -ForegroundColor DarkYellow
        return $false
    }
}
