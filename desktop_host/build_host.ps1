param(
    [string]$Python = "",
    [string]$Csc = "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
)
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$repo = Split-Path -Parent $here
if (-not $Python) {
    $candidates = @("$repo\.venv\Scripts\python.exe", "$repo\..\spatial-memory\.venv311\Scripts\python.exe")
    $Python = $candidates | Where-Object { Test-Path $_ } | Select-Object -First 1
}
if (-not $Python -or -not (Test-Path $Python)) { throw "Python not found; pass -Python <path-to-python.exe>" }
if (-not (Test-Path $Csc)) { throw "csc.exe not found at $Csc" }
$lib = (& $Python -c "import webview, pathlib; print(pathlib.Path(webview.__file__).parent / 'lib')" | Select-Object -Last 1).Trim()
if (-not (Test-Path "$lib\Microsoft.Web.WebView2.WinForms.dll")) { throw "WebView2 SDK not found under $lib (pip install pywebview)" }
Push-Location $here
try {
    New-Item -ItemType Directory -Force -Path "bin" | Out-Null
    & $Csc -nologo -target:winexe -platform:x64 -out:"bin\NightVoyageWindow.exe" -r:System.Windows.Forms.dll -r:System.Drawing.dll -r:"$lib\Microsoft.Web.WebView2.Core.dll" -r:"$lib\Microsoft.Web.WebView2.WinForms.dll" NightVoyageWindow.cs
    if ($LASTEXITCODE -ne 0) { throw "csc failed with exit code $LASTEXITCODE" }
    Copy-Item "$lib\Microsoft.Web.WebView2.Core.dll" "bin\" -Force
    Copy-Item "$lib\Microsoft.Web.WebView2.WinForms.dll" "bin\" -Force
    Copy-Item "$lib\runtimes\win-x64\native\WebView2Loader.dll" "bin\" -Force
    Write-Output "Built $here\bin\NightVoyageWindow.exe"
} finally {
    Pop-Location
}
