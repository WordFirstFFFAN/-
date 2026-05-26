param(
    [Parameter(Mandatory = $false)]
    [string]$SqlPath = "D:\person\Documents\xwechat_files\wxid_ybekn0uez8t722_6628\msg\file\2026-05\lengjing_2026-05-15.sql",
    [string]$Database = "lengjing",
    [int]$Port = 3306,
    [string]$RootPassword = "root123456",
    [string]$RuntimeDir = "",
    [string]$MysqlZipUrl = "https://cdn.mysql.com/Downloads/MySQL-8.0/mysql-8.0.46-winx64.zip"
)

$ErrorActionPreference = "Stop"

if (-not $RuntimeDir) {
    $ProjectRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..")).Path
    $RuntimeDir = Join-Path $ProjectRoot ".local-mysql"
}

function Write-Step {
    param([string]$Message)
    Write-Host "[$(Get-Date -Format 'HH:mm:ss')] $Message"
}

function Invoke-Download {
    param([string]$Url, [string]$OutFile)
    Write-Step "下载 MySQL ZIP: $Url"
    try {
        Invoke-WebRequest -Uri $Url -OutFile $OutFile -UseBasicParsing
    } catch {
        if ($Url -match '8\.0\.46') {
            $fallback = "https://cdn.mysql.com/archives/mysql-8.0/mysql-8.0.44-winx64.zip"
            Write-Step "主下载失败，尝试备用版本: $fallback"
            Invoke-WebRequest -Uri $fallback -OutFile $OutFile -UseBasicParsing
        } else {
            throw
        }
    }
}

function Wait-MySqlReady {
    param([string]$MysqlAdminExe, [int]$Port, [string]$Password)
    for ($i = 1; $i -le 90; $i++) {
        & $MysqlAdminExe --protocol=tcp -h127.0.0.1 "-P$Port" -uroot "-p$Password" ping 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) { return }
        Start-Sleep -Seconds 2
    }
    throw "MySQL 启动超时，请查看 $RuntimeDir\mysql.err"
}

if (-not (Test-Path -LiteralPath $SqlPath)) {
    throw "SQL 文件不存在: $SqlPath"
}

New-Item -ItemType Directory -Force -Path $RuntimeDir | Out-Null
$zipPath = Join-Path $RuntimeDir "mysql-winx64.zip"
$mysqlHome = Get-ChildItem -LiteralPath $RuntimeDir -Directory -Filter "mysql-*-winx64" -ErrorAction SilentlyContinue | Select-Object -First 1

if (-not $mysqlHome) {
    if (-not (Test-Path -LiteralPath $zipPath)) {
        Invoke-Download -Url $MysqlZipUrl -OutFile $zipPath
    }
    Write-Step "解压 MySQL 到 $RuntimeDir"
    Expand-Archive -LiteralPath $zipPath -DestinationPath $RuntimeDir -Force
    $mysqlHome = Get-ChildItem -LiteralPath $RuntimeDir -Directory -Filter "mysql-*-winx64" | Select-Object -First 1
}

if (-not $mysqlHome) { throw "未找到 MySQL 解压目录" }

$mysqld = Join-Path $mysqlHome.FullName "bin\mysqld.exe"
$mysql = Join-Path $mysqlHome.FullName "bin\mysql.exe"
$mysqladmin = Join-Path $mysqlHome.FullName "bin\mysqladmin.exe"
$dataDir = Join-Path $RuntimeDir "data"
$pidFile = Join-Path $RuntimeDir "mysql.pid"
$errLog = Join-Path $RuntimeDir "mysql.err"

if (-not (Test-Path -LiteralPath $dataDir)) {
    Write-Step "初始化本机 MySQL 数据目录"
    & $mysqld --initialize-insecure --basedir="$($mysqlHome.FullName)" --datadir="$dataDir" --console
    if ($LASTEXITCODE -ne 0) { throw "MySQL 初始化失败" }
}

$existing = Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue
$startedProcess = $null
if (-not $existing) {
    Write-Step "启动本机 MySQL，端口 $Port"
    $args = @(
        "--basedir=$($mysqlHome.FullName)",
        "--datadir=$dataDir",
        "--port=$Port",
        "--bind-address=127.0.0.1",
        "--character-set-server=utf8mb4",
        "--collation-server=utf8mb4_unicode_ci",
        "--pid-file=$pidFile",
        "--log-error=$errLog"
    )
    $startedProcess = Start-Process -FilePath $mysqld -ArgumentList $args -PassThru -WindowStyle Hidden
    Start-Sleep -Seconds 2
} else {
    Write-Step "端口 $Port 已有监听，尝试连接既有本机 MySQL"
}

# Fresh --initialize-insecure root has no password. If password already set, this command may fail harmlessly.
& $mysqladmin --protocol=tcp -h127.0.0.1 "-P$Port" -uroot password $RootPassword 2>$null | Out-Null
Wait-MySqlReady -MysqlAdminExe $mysqladmin -Port $Port -Password $RootPassword

Write-Step "创建/选择数据库 $Database"
& $mysql --protocol=tcp -h127.0.0.1 "-P$Port" -uroot "-p$RootPassword" --default-character-set=utf8mb4 -e "CREATE DATABASE IF NOT EXISTS $Database DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
if ($LASTEXITCODE -ne 0) { throw "创建数据库失败" }

Write-Step "导入 SQL 文件，文件较大请等待"
$importLog = Join-Path $RuntimeDir "import.log"
$importErr = Join-Path $RuntimeDir "import.err.log"
$cmd = '"' + $mysql + '" --protocol=tcp -h127.0.0.1 -P' + $Port + ' -uroot -p' + $RootPassword + ' --default-character-set=utf8mb4 --max_allowed_packet=1G ' + $Database + ' < "' + $SqlPath + '" > "' + $importLog + '" 2> "' + $importErr + '"'
cmd.exe /c $cmd
if ($LASTEXITCODE -ne 0) {
    Write-Host "导入错误日志: $importErr"
    Get-Content -LiteralPath $importErr -Tail 80 -ErrorAction SilentlyContinue
    throw "SQL 导入失败"
}

Write-Step "验证导入结果"
& $mysql --protocol=tcp -h127.0.0.1 "-P$Port" -uroot "-p$RootPassword" --default-character-set=utf8mb4 -N -e "SELECT table_schema, COUNT(*) AS tables FROM information_schema.tables WHERE table_schema='${Database}' GROUP BY table_schema; SELECT COUNT(*) FROM $Database.resset_lecocompinduinfo;"
if ($LASTEXITCODE -ne 0) { throw "验证失败" }

Write-Step "部署完成"
Write-Host "连接信息: host=127.0.0.1 port=$Port database=$Database user=root password=$RootPassword"
Write-Host "MySQL 目录: $($mysqlHome.FullName)"
Write-Host "数据目录: $dataDir"



