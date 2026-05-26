param(
    [string]$OutputDir = "release",
    [string]$PackageName = "VideoCut",
    [string]$FfmpegBinDir = "",
    [switch]$IncludeAi
)

$ErrorActionPreference = "Stop"

$repoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$backendDir = Join-Path $repoRoot "backend"
$frontendDir = Join-Path $repoRoot "frontend"
$releaseRoot = Join-Path $repoRoot $OutputDir
$packageRoot = Join-Path $releaseRoot $PackageName
$distDir = Join-Path $packageRoot "frontend_dist"
$configDir = Join-Path $packageRoot "config"
$toolBinDir = Join-Path $packageRoot "tools\ffmpeg\bin"
$zipPath = Join-Path $releaseRoot "$PackageName.zip"

Get-Process -Name $PackageName -ErrorAction SilentlyContinue | Stop-Process -Force

Write-Host "Building frontend..."
Push-Location $frontendDir
npm run build
Pop-Location

Write-Host "Building backend executable..."
Push-Location $backendDir
$env:UV_CACHE_DIR = Join-Path $repoRoot ".uv-cache"
$env:TMP = Join-Path $repoRoot ".tmp"
$env:TEMP = Join-Path $repoRoot ".tmp"
if ($IncludeAi) {
    uv sync --python 3.13 --extra ai
} else {
    uv sync --python 3.13
}
uv run pyinstaller `
    --noconfirm `
    --clean `
    --onefile `
    --name $PackageName `
    --paths "." `
    "app\desktop.py"
Pop-Location

if (Test-Path $packageRoot) {
    Remove-Item -LiteralPath $packageRoot -Recurse -Force
}
New-Item -ItemType Directory -Force -Path $packageRoot, $distDir, $configDir, $toolBinDir | Out-Null

Copy-Item -LiteralPath (Join-Path $backendDir "dist\$PackageName.exe") -Destination $packageRoot
Copy-Item -Path (Join-Path $frontendDir "dist\*") -Destination $distDir -Recurse
Copy-Item -LiteralPath (Join-Path $repoRoot "config\app.toml") -Destination $configDir

$packageConfigPath = Join-Path $configDir "app.toml"
$updatedConfig = (Get-Content $packageConfigPath) `
    -replace 'ffmpeg_path = "ffmpeg"', 'ffmpeg_path = "tools/ffmpeg/bin/ffmpeg.exe"' `
    -replace 'ffprobe_path = "ffprobe"', 'ffprobe_path = "tools/ffmpeg/bin/ffprobe.exe"'
[System.IO.File]::WriteAllLines(
    $packageConfigPath,
    $updatedConfig,
    [System.Text.UTF8Encoding]::new($false)
)

if (-not $FfmpegBinDir) {
    $ffmpegCommand = Get-Command ffmpeg -ErrorAction SilentlyContinue
    $ffprobeCommand = Get-Command ffprobe -ErrorAction SilentlyContinue
    if ($ffmpegCommand -and $ffprobeCommand) {
        Copy-Item -LiteralPath $ffmpegCommand.Source -Destination (Join-Path $toolBinDir "ffmpeg.exe")
        Copy-Item -LiteralPath $ffprobeCommand.Source -Destination (Join-Path $toolBinDir "ffprobe.exe")
    } else {
        Write-Warning "ffmpeg/ffprobe not found on PATH. Copy them into $toolBinDir before shipping."
    }
} else {
    Copy-Item -LiteralPath (Join-Path $FfmpegBinDir "ffmpeg.exe") -Destination $toolBinDir
    Copy-Item -LiteralPath (Join-Path $FfmpegBinDir "ffprobe.exe") -Destination $toolBinDir
}

if (Test-Path $zipPath) {
    Remove-Item -LiteralPath $zipPath -Force
}
Compress-Archive -Path (Join-Path $packageRoot "*") -DestinationPath $zipPath

Write-Host "Package created:"
Write-Host $zipPath
