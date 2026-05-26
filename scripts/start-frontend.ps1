param(
    [int]$Port = 5173
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Resolve-Path (Join-Path $PSScriptRoot "..")

Push-Location $ProjectRoot
try {
    npm --prefix source run dev:frontend -- --host 127.0.0.1 --port $Port
} finally {
    Pop-Location
}
