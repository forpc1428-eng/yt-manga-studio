<#
.SYNOPSIS
  One-command cloud video launcher for yt-manga-studio (GitHub Actions -> Google Drive, zero laptop needed!).
.EXAMPLE
  manga -Shorts 10
  manga -Longs 5
  manga -Shorts 20 -Longs 5
  manga -Shorts 1 -Topic "Boxing Footwork Basics"
  manga -Shorts 2 -DryRun
  manga -Status
#>
param(
  [int]$Shorts = 0,
  [int]$Longs = 0,
  [ValidateSet("short_30s", "short_60s")]
  [string]$ShortMode = "short_30s",
  [string]$Topic = "",
  [switch]$DryRun,
  [switch]$Status,
  [string]$Repo = "forpc1428-eng/yt-manga-studio"
)

$ErrorActionPreference = "Stop"

if ($Status) {
  Write-Host "`n=== Latest Cloud Runs ($Repo) ===" -ForegroundColor Cyan
  gh run list --repo $Repo --limit 6
  Write-Host "`nControl Center : https://forpc1428-eng.github.io/yt-manga-studio/" -ForegroundColor Green
  Write-Host "Drive Folder   : https://drive.google.com/drive/folders/1KlcUTiiJKmHbphPaX1CXDpV5l6ly3lLI" -ForegroundColor Green
  return
}

if ($Shorts -le 0 -and $Longs -le 0) {
  Write-Host "`nUsage:" -ForegroundColor Yellow
  Write-Host "  manga -Shorts 10"
  Write-Host "  manga -Longs 5"
  Write-Host "  manga -Shorts 20 -Longs 5"
  Write-Host "  manga -Shorts 1 -Topic `"Your Custom Topic`""
  Write-Host "  manga -Shorts 2 -DryRun"
  Write-Host "  manga -Status"
  return
}

$argsList = @(
  "workflow", "run", "custom-cloud-batch.yml",
  "--repo", $Repo,
  "-f", "shorts=$Shorts",
  "-f", "longs=$Longs",
  "-f", "short_mode=$ShortMode",
  "-f", "test_mode=$($DryRun.IsPresent.ToString().ToLower())"
)
if ($Topic.Trim()) {
  $argsList += @("-f", "topic=$($Topic.Trim())")
}

Write-Host "`nLaunching in GitHub Cloud (Shorts: $Shorts | 4-min 2K Longs: $Longs)..." -ForegroundColor Cyan
& gh @argsList
if ($LASTEXITCODE -ne 0) {
  Write-Host "Failed to launch workflow. Make sure 'gh auth status' is signed in." -ForegroundColor Red
  exit $LASTEXITCODE
}

Start-Sleep -Seconds 3
$latest = gh run list --repo $Repo --workflow custom-cloud-batch.yml --limit 1 --json databaseId,status,url | ConvertFrom-Json
if ($latest -and $latest.Count -gt 0) {
  Write-Host "`nSTARTED IN CLOUD! Safe to close laptop & sleep." -ForegroundColor Green
  Write-Host "Live Run       : $($latest[0].url)" -ForegroundColor White
} else {
  Write-Host "`nSTARTED IN CLOUD! Safe to close laptop & sleep." -ForegroundColor Green
}
Write-Host "Control Center : https://forpc1428-eng.github.io/yt-manga-studio/" -ForegroundColor White
Write-Host "Drive Output   : https://drive.google.com/drive/folders/1KlcUTiiJKmHbphPaX1CXDpV5l6ly3lLI" -ForegroundColor White
