param(
    [string]$ApiKey = $env:POLICY_LLM_API_KEY,
    [string]$HostName = "127.0.0.1",
    [int]$Port = 8765
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")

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

Import-DotEnv (Join-Path $RepoRoot ".env")
Import-DotEnv (Join-Path $RepoRoot "source\.env")
if (-not $ApiKey) {
    $ApiKey = $env:POLICY_LLM_API_KEY
}

if ($ApiKey) {
    $env:POLICY_LLM_API_KEY = $ApiKey
    $env:DEEPSEEK_API_KEY = $ApiKey
} else {
    Write-Host "POLICY_LLM_API_KEY is not set. The service will start, but live generation endpoints require an API key."
}
$env:POLICY_FORCE_BATCHED_LLM = "1"
if (-not $env:POLICY_ADMIN_ORIGIN) {
    $env:POLICY_ADMIN_ORIGIN = "http://127.0.0.1:5173,http://localhost:5173"
}
if (-not $env:SAMPLE_DB_PASSWORD -and -not $env:LENGJING_DB_PASSWORD) {
    $env:SAMPLE_DB_PASSWORD = "root"
}

Write-Host "Starting policy content workflow service..."
Write-Host "Health: http://$HostName`:$Port/health"
Write-Host "Admin:  http://$HostName`:$Port/admin"
Write-Host "Stream: http://$HostName`:$Port/api/macro-background/stream"

python (Join-Path $RepoRoot "source\scripts\policy_content_server.py") --host $HostName --port $Port
