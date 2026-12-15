$ErrorActionPreference = 'Stop'

$runtimeRoot = Join-Path $PSScriptRoot 'runtime'
$chromeDir = Join-Path $runtimeRoot 'chrome-win64'
$driverDir = Join-Path $runtimeRoot 'chromedriver-win64'
$manifestUrl = 'https://googlechromelabs.github.io/chrome-for-testing/last-known-good-versions-with-downloads.json'

Write-Host 'Fetching the current stable Chrome for Testing version...'
$manifest = Invoke-RestMethod -Uri $manifestUrl
$stable = $manifest.channels.Stable
$chromeAsset = $stable.downloads.chrome | Where-Object { $_.platform -eq 'win64' } | Select-Object -First 1
$driverAsset = $stable.downloads.chromedriver | Where-Object { $_.platform -eq 'win64' } | Select-Object -First 1
if (-not $chromeAsset -or -not $driverAsset) {
    throw "No win64 Chrome and ChromeDriver downloads found for stable version $($stable.version)."
}

New-Item -ItemType Directory -Force -Path $runtimeRoot | Out-Null
$chromeZip = Join-Path $env:TEMP 'cnet-chrome-win64.zip'
$driverZip = Join-Path $env:TEMP 'cnet-chromedriver-win64.zip'
try {
    Write-Host "Downloading Chrome for Testing $($stable.version)..."
    Invoke-WebRequest -Uri $chromeAsset.url -OutFile $chromeZip
    Write-Host 'Downloading matching ChromeDriver...'
    Invoke-WebRequest -Uri $driverAsset.url -OutFile $driverZip

    if (Test-Path $chromeDir) { Remove-Item $chromeDir -Recurse -Force }
    if (Test-Path $driverDir) { Remove-Item $driverDir -Recurse -Force }
    $chromeExtract = Join-Path $runtimeRoot 'chrome-extract'
    $driverExtract = Join-Path $runtimeRoot 'driver-extract'
    if (Test-Path $chromeExtract) { Remove-Item $chromeExtract -Recurse -Force }
    if (Test-Path $driverExtract) { Remove-Item $driverExtract -Recurse -Force }
    Expand-Archive -Path $chromeZip -DestinationPath $chromeExtract -Force
    Expand-Archive -Path $driverZip -DestinationPath $driverExtract -Force
    Move-Item (Join-Path $chromeExtract 'chrome-win64') $chromeDir
    Move-Item (Join-Path $driverExtract 'chromedriver-win64') $driverDir
    Remove-Item $chromeExtract, $driverExtract -Recurse -Force

    if (-not (Test-Path (Join-Path $chromeDir 'chrome.exe')) -or
        -not (Test-Path (Join-Path $driverDir 'chromedriver.exe'))) {
        throw 'The downloaded Chrome or ChromeDriver archive did not contain the expected executable.'
    }
    Write-Host "Bundled matching Chrome and ChromeDriver $($stable.version)."
}
finally {
    Remove-Item $chromeZip, $driverZip -Force -ErrorAction SilentlyContinue
}
