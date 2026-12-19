$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "`n=== YT Manga Studio - One-Click Setup ===" -ForegroundColor Cyan

if (-not (Get-Command gh -ErrorAction SilentlyContinue)) {
    throw "GitHub CLI (gh) not found. Install from https://cli.github.com/"
}

# Verify gh login with workflow scope
$auth = (gh auth status 2>&1 | Out-String)
if ($LASTEXITCODE -ne 0) {
    gh auth login --web --git-protocol https --scopes "repo,workflow"
} elseif ($auth -notmatch "workflow") {
    gh auth refresh -h github.com -s workflow
}

# Create user's own public repo if not initialized yet
if (-not (Test-Path ".git")) { git init -b main | Out-Null }
git add .
if (git status --porcelain) {
    git commit -m "feat: initialize yt-manga-studio" | Out-Null
}

$hasOrigin = $false
try { $null = git remote get-url origin 2>$null; if ($LASTEXITCODE -eq 0) { $hasOrigin = $true } } catch {}

if (-not $hasOrigin) {
    $name = Read-Host "Enter your GitHub repo name [yt-manga-studio]"
    if ([string]::IsNullOrWhiteSpace($name)) { $name = "yt-manga-studio" }
    gh repo create $name --public --source=. --remote=origin --push
} else {
    git push -u origin main
}

# Optional Gemini key secret
$gkey = Read-Host "Optional: Paste your GEMINI_API_KEY (press Enter to skip)"
if (-not [string]::IsNullOrWhiteSpace($gkey)) {
    $gkey | gh secret set GEMINI_KEYS
    Write-Host "Saved GEMINI_KEYS secret." -ForegroundColor Green
}

# Optional YouTube OAuth connect
$doYt = Read-Host "Connect YouTube now? (y/N)"
if ($doYt -eq "y" -or $doYt -eq "Y") {
    python cloud/connect_youtube.py
}

Write-Host "`nNext step: Enable GitHub Pages (Settings -> Pages -> main /docs) to open your Control Center from any phone or browser." -ForegroundColor Green
Write-Host "Trigger a safe dry-run test anytime: gh workflow run daily-shorts.yml -f test_mode=true`n" -ForegroundColor Cyan
