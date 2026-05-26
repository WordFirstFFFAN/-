param(
    [string]$ApiKey = $env:POLICY_LLM_API_KEY,
    [string]$HostName = "127.0.0.1",
    [int]$BackendPort = 8765,
    [int]$FrontendPort = 5173
)

$ErrorActionPreference = "Stop"
$SourceRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$ProjectRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")

function Import-DotEnv {
    param([string]$Path)
    if (-not (Test-Path -LiteralPath $Path)) { return }
    Get-Content -LiteralPath $Path -Encoding UTF8 | ForEach-Object {
        $line = $_.Trim()
        if (-not $line -or $line.StartsWith("#") -or -not $line.Contains("=")) { return }
        $name, $value = $line.Split("=", 2)
        $name = $name.Trim()
        $value = $value.Trim().Trim('"').Trim("'")
        if ($name) { [Environment]::SetEnvironmentVariable($name, $value, "Process") }
    }
}

Import-DotEnv (Join-Path $ProjectRoot ".env")
Import-DotEnv (Join-Path $SourceRoot ".env")
if (-not $ApiKey) {
    $ApiKey = $env:POLICY_LLM_API_KEY
}

$env:POLICY_CONTENT_HOST = $HostName
$env:POLICY_CONTENT_PORT = [string]$BackendPort
$env:POLICY_ADMIN_ORIGIN = "http://127.0.0.1:$FrontendPort,http://localhost:$FrontendPort"
$env:VITE_POLICY_CONTENT_BASE_URL = "http://$HostName`:$BackendPort"
$env:VITE_POLICY_CONTENT_ENDPOINT = "http://$HostName`:$BackendPort/api/macro-background"

if ($ApiKey) {
    $env:POLICY_LLM_API_KEY = $ApiKey
}

Write-Host "Starting standalone talent demand report package..."
Write-Host "Frontend: http://127.0.0.1:$FrontendPort/"
Write-Host "Backend:  http://$HostName`:$BackendPort/health"
Write-Host "Admin:    http://127.0.0.1:$FrontendPort/admin/script-dashboard"
if (-not $ApiKey) {
    Write-Host "POLICY_LLM_API_KEY is not set. Cached content can load; live generation will require an API key."
}

$backendArgs = @(
    "-NoProfile",
    "-ExecutionPolicy",
    "Bypass",
    "-File",
    (Join-Path $PSScriptRoot "start_policy_content_server.ps1"),
    "-HostName",
    $HostName,
    "-Port",
    [string]$BackendPort
)
if ($ApiKey) {
    $backendArgs += @("-ApiKey", $ApiKey)
}

$backend = Start-Process -FilePath "powershell" -ArgumentList $backendArgs -PassThru -WindowStyle Hidden

try {
    Push-Location $SourceRoot
    npm run dev:frontend -- --host 0.0.0.0 --port $FrontendPort
} finally {
    Pop-Location
    if ($backend -and -not $backend.HasExited) {
        Stop-Process -Id $backend.Id -Force
    }
}
