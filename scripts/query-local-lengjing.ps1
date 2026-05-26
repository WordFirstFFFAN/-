param(
    [string]$Query = "SELECT COUNT(*) AS rows_count FROM lengjing.resset_lecocompinduinfo;"
)

$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..")).Path
$Mysql = Join-Path $ProjectRoot ".localdb\mariadb-10.11.16-winx64\bin\mysql.exe"
if (-not (Test-Path -LiteralPath $Mysql)) {
    throw "找不到本机数据库客户端: $Mysql"
}

& $Mysql --protocol=tcp --host=127.0.0.1 --port=3307 --user=root --default-character-set=utf8mb4 -e $Query
