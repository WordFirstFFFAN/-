param(
    [string]$ApiKey = $env:POLICY_LLM_API_KEY,
    [string]$PythonExe = "python",
    [string]$PromptPath = $env:POLICY_PROMPT_PATH,
    [string]$OutputDir = $env:POLICY_OUTPUT_DIR,
    [string]$TsOutput = $env:POLICY_TS_OUTPUT,
    [string]$BaseUrl = $env:POLICY_LLM_BASE_URL,
    [string]$Model = $env:POLICY_LLM_MODEL,
    [int]$LlmTimeout = 180,
    [int]$LinkTimeout = 12,
    [int]$Retries = 1
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$WorkflowScript = Join-Path $RepoRoot "source\scripts\policy_content_workflow.py"
$LogDir = Join-Path $RepoRoot "source\generated\policy_workflow"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$LogPath = Join-Path $LogDir "scheduled_policy_workflow.log"

function Write-RunnerLog {
    param([string]$Message)
    $line = "{0} {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $Message
    Add-Content -LiteralPath $LogPath -Value $line -Encoding UTF8
    Write-Host $line
}

if (-not $ApiKey) {
    Write-RunnerLog "ERROR Missing API key. Set POLICY_LLM_API_KEY for the scheduled task account."
    throw "Missing API key. Set POLICY_LLM_API_KEY for the scheduled task account."
}

$env:POLICY_LLM_API_KEY = $ApiKey
$env:POLICY_FORCE_BATCHED_LLM = "1"

$argsList = @($WorkflowScript)
if ($PromptPath) { $argsList += @("--prompt", $PromptPath) }
if ($OutputDir) { $argsList += @("--output-dir", $OutputDir) }
if ($TsOutput) { $argsList += @("--ts-output", $TsOutput) }
if ($BaseUrl) { $argsList += @("--base-url", $BaseUrl) }
if ($Model) { $argsList += @("--model", $Model) }
$argsList += @("--llm-timeout", [string]$LlmTimeout, "--link-timeout", [string]$LinkTimeout, "--retries", [string]$Retries)

Push-Location $RepoRoot
try {
    Write-RunnerLog "START scheduled policy workflow"
    & $PythonExe @argsList 2>&1 | ForEach-Object { Write-RunnerLog ([string]$_) }
    if ($LASTEXITCODE -ne 0) {
        throw "policy_content_workflow.py exited with code $LASTEXITCODE"
    }
    Write-RunnerLog "DONE scheduled policy workflow"
} finally {
    Pop-Location
}
