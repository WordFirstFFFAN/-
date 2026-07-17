# Start a local SearXNG instance for deepseek_web_chat.py.
#
# Usage (from any directory):
#   powershell -ExecutionPolicy Bypass -File source/scripts/searxng/start_searxng.ps1
#
# Requires Docker Desktop to be running. The container exposes the JSON search
# API on http://127.0.0.1:8888/search?q=...&format=json which the chat script
# calls. Outbound proxy env is forwarded so bing/google engines can reach the
# internet through Clash (port 7897 here; change PROXY if Verge differs).

param(
    [int]$Port = 8888,
    [string]$Proxy = "http://127.0.0.1:7897",
    [string]$Name = "searxng-deepseek"
)

$ErrorActionPreference = "Stop"
$SettingsDir = $PSScriptRoot

Write-Host "Settings dir : $SettingsDir"
Write-Host "Host port    : $Port"
Write-Host "Outbound proxy: $Proxy"

# Remove a previous container with the same name, if any.
$existing = docker ps -aq --filter "name=^/$Name$"
if ($existing) {
    Write-Host "Removing existing container $Name ..."
    docker rm -f $Name | Out-Null
}

# SearXNG reads /etc/searxng/settings.yml inside the container.
docker run -d `
    --name $Name `
    -p "${Port}:8080" `
    -v "${SettingsDir}:/etc/searxng:rw" `
    -e "SEARXNG_BASE_URL=http://localhost:$Port/" `
    -e "HTTP_PROXY=$Proxy" `
    -e "HTTPS_PROXY=$Proxy" `
    -e "ALL_PROXY=$Proxy" `
    -e "NO_PROXY=127.0.0.1,localhost" `
    docker.io/searxng/searxng:latest

Write-Host ""
Write-Host "SearXNG starting. Give it ~10s, then test:"
Write-Host "  curl `"http://127.0.0.1:$Port/search?q=test&format=json`""
Write-Host ""
Write-Host "Point the chat script at it with:"
Write-Host "  --search-backend searxng --searxng-url http://127.0.0.1:$Port"
