param(
    [switch]$Clean,
    [string]$AppVersion = "1.0.0",
    [switch]$SkipFfmpeg
)

$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $projectRoot

$appName = "YouTube Playlist Downloader"
$specFile = "$projectRoot\$appName.spec"
$versionFilePath = "$projectRoot\build\version_info.txt"
$iconPath = "$projectRoot\assets\app.ico"
$distFfmpegBin = "$projectRoot\dist\ffmpeg\bin"
$ffmpegZip = "$projectRoot\build\ffmpeg-release-essentials.zip"
$ffmpegExtractRoot = "$projectRoot\build\ffmpeg-extracted"

function Update-VersionFile {
    param(
        [string]$Version,
        [string]$Path
    )

    if (-not (Test-Path $Path)) {
        throw "Version info file not found: $Path"
    }

    $parts = $Version.Split('.')
    if ($parts.Count -lt 3) {
        throw "AppVersion must be semantic style, e.g. 1.0.0 or 1.0.0.0"
    }

    while ($parts.Count -lt 4) {
        $parts += "0"
    }

    $normalized = ($parts[0..3] -join '.')
    $tuple = ($parts[0..3] -join ', ')

    $content = Get-Content -Raw $Path
    $content = $content -replace "filevers=\([^\)]*\)", "filevers=($tuple)"
    $content = $content -replace "prodvers=\([^\)]*\)", "prodvers=($tuple)"
    $content = $content -replace "StringStruct\('FileVersion', '[^']*'\)", "StringStruct('FileVersion', '$normalized')"
    $content = $content -replace "StringStruct\('ProductVersion', '[^']*'\)", "StringStruct('ProductVersion', '$normalized')"
    Set-Content -Path $Path -Value $content -Encoding UTF8
}

function Stage-FFmpeg {
    param(
        [string]$DownloadZip,
        [string]$ExtractRoot,
        [string]$DestinationBin
    )

    $ffmpegUrl = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"
    Write-Host "Downloading FFmpeg essentials..."
    Invoke-WebRequest -Uri $ffmpegUrl -OutFile $DownloadZip

    if (Test-Path $ExtractRoot) {
        Remove-Item -Recurse -Force $ExtractRoot -ErrorAction SilentlyContinue
    }
    New-Item -ItemType Directory -Path $ExtractRoot -Force | Out-Null

    Write-Host "Extracting FFmpeg..."
    Expand-Archive -Path $DownloadZip -DestinationPath $ExtractRoot -Force

    $ffmpegExe = Get-ChildItem -Path $ExtractRoot -Recurse -File -Filter "ffmpeg.exe" | Select-Object -First 1
    $ffprobeExe = Get-ChildItem -Path $ExtractRoot -Recurse -File -Filter "ffprobe.exe" | Select-Object -First 1

    if (-not $ffmpegExe -or -not $ffprobeExe) {
        throw "Unable to locate ffmpeg.exe/ffprobe.exe after extraction."
    }

    New-Item -ItemType Directory -Path $DestinationBin -Force | Out-Null
    Copy-Item $ffmpegExe.FullName "$DestinationBin\ffmpeg.exe" -Force
    Copy-Item $ffprobeExe.FullName "$DestinationBin\ffprobe.exe" -Force

    Write-Host "FFmpeg staged at: $DestinationBin"
}

if ($Clean) {
    Write-Host "Cleaning previous build artifacts..."
    Remove-Item -Recurse -Force "$projectRoot\dist" -ErrorAction SilentlyContinue
    Remove-Item -Force $specFile -ErrorAction SilentlyContinue
    Remove-Item -Recurse -Force $ffmpegExtractRoot -ErrorAction SilentlyContinue
    Remove-Item -Force $ffmpegZip -ErrorAction SilentlyContinue
}

if (-not (Test-Path "$projectRoot\build")) {
    New-Item -ItemType Directory -Path "$projectRoot\build" -Force | Out-Null
}

Write-Host "Installing runtime dependencies..."
python -m pip install -r requirements.txt

Write-Host "Installing build dependencies..."
python -m pip install -r requirements-build.txt

Write-Host "Updating executable metadata version to: $AppVersion"
Update-VersionFile -Version $AppVersion -Path $versionFilePath

Write-Host "Building Windows executable with PyInstaller..."

$pyInstallerArgs = @(
    "-m", "PyInstaller",
    "--noconfirm",
    "--clean",
    "--windowed",
    "--onefile",
    "--name", $appName,
    "--version-file", $versionFilePath,
    "app.py"
)

if (Test-Path $iconPath) {
    Write-Host "Using icon: $iconPath"
    $pyInstallerArgs += @("--icon", $iconPath)
} else {
    Write-Host "No icon found at $iconPath (optional)."
}

python @pyInstallerArgs

if (-not $SkipFfmpeg) {
    Stage-FFmpeg -DownloadZip $ffmpegZip -ExtractRoot $ffmpegExtractRoot -DestinationBin $distFfmpegBin
} else {
    Write-Host "Skipping FFmpeg staging because -SkipFfmpeg was provided."
}

Write-Host "Done. Executable created at: $projectRoot\dist\YouTube Playlist Downloader.exe"
if (-not $SkipFfmpeg) {
    Write-Host "Bundled FFmpeg binaries at: $distFfmpegBin"
}
