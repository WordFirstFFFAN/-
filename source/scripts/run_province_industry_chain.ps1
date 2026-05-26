param(
    [string]$Prov = $env:INDUSTRY_CHAIN_PROV,
    [string]$PythonExe = "python",
    [string]$OutputDir = $env:INDUSTRY_CHAIN_OUTPUT_DIR,
    [switch]$ActiveOnly
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$ScriptPath = Join-Path $RepoRoot "source\scripts\province_industry_chain_query.py"
if (-not $OutputDir) {
    $OutputDir = Join-Path $RepoRoot "source\generated\industry_chain"
}
New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null
$Timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$OutPath = Join-Path $OutputDir "industry_chain_$Timestamp.json"

$argsList = @($ScriptPath, "--output-dir", $OutputDir, "--out", $OutPath)
if ($Prov) { $argsList += @("--prov", $Prov) }
if ($ActiveOnly) { $argsList += "--active-only" }

Push-Location $RepoRoot
try {
    & $PythonExe @argsList
    if ($LASTEXITCODE -ne 0) {
        throw "province_industry_chain_query.py exited with code $LASTEXITCODE"
    }
} finally {
    Pop-Location
}
