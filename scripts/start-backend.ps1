param(
    [string]$ApiKey = $env:POLICY_LLM_API_KEY,
    [string]$HostName = "127.0.0.1",
    [int]$Port = 8765
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Resolve-Path (Join-Path $PSScriptRoot "..")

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

Push-Location $ProjectRoot
try {
    Import-DotEnv (Join-Path $ProjectRoot ".env")
    Import-DotEnv (Join-Path $ProjectRoot "source\.env")
    if (-not $ApiKey) { $ApiKey = $env:POLICY_LLM_API_KEY }
    if ($ApiKey) {
        $env:POLICY_LLM_API_KEY = $ApiKey
        $env:DEEPSEEK_API_KEY = $ApiKey
    }
    npm --prefix source run dev:backend -- -ApiKey $ApiKey -HostName $HostName -Port $Port
} finally {
    Pop-Location
}
