#requires -Version 5.1
<#
.SYNOPSIS
  用你自己的签名密钥给「夜航·世界书」Android APK 签名并校验。
.DESCRIPTION
  - 本脚本只使用你已有的密钥库，不创建密钥库，不把口令写入磁盘。
  - 口令以隐藏输入读取，再经环境变量交给 apksigner，不出现在命令行参数与历史记录里。
  - 默认输入：android\build\aligned.apk；默认输出：dist\夜航世界书-Android-<versionName>-signed.apk（versionName 取自 AndroidManifest.xml）。
.EXAMPLE
  powershell -ExecutionPolicy Bypass -File android\scripts\sign_android_apk.ps1 -Keystore D:\keys\nightvoyage.jks -Alias nightvoyage
.EXAMPLE
  powershell -ExecutionPolicy Bypass -File android\scripts\sign_android_apk.ps1 -Keystore D:\keys\nightvoyage.jks -Alias nightvoyage -DryRun
#>
[CmdletBinding()]
param(
  [string]$Keystore = "",
  [string]$Alias = "nightvoyage",
  [string]$InputApk = "",
  [string]$OutFile = "",
  [string]$SdkRoot = "",
  [string]$BuildToolsVersion = "35.0.0",
  [string]$JdkHome = "",
  [switch]$Force,
  [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$androidRoot = Split-Path -Parent $scriptDir
$projectRoot = Split-Path -Parent $androidRoot
if (-not $InputApk) { $InputApk = Join-Path $androidRoot "build\aligned.apk" }
if (-not $OutFile) {
  $manifestPath = Join-Path $androidRoot "app\src\main\AndroidManifest.xml"
  $appVersion = "1.0.4"
  if (Test-Path -LiteralPath $manifestPath) {
    $line = Get-Content -LiteralPath $manifestPath -Encoding UTF8 | Select-String -Pattern 'android:versionName="([^"]+)"' | Select-Object -First 1
    if ($line -and $line.Matches.Count -gt 0) { $appVersion = $line.Matches[0].Groups[1].Value }
  }
  $OutFile = Join-Path $projectRoot ("dist\夜航世界书-Android-$appVersion-signed.apk")
}
if (-not $SdkRoot) {
  if ($env:ANDROID_SDK_ROOT) { $SdkRoot = $env:ANDROID_SDK_ROOT }
  elseif ($env:ANDROID_HOME) { $SdkRoot = $env:ANDROID_HOME } elseif (Test-Path -LiteralPath "E:\android-tools\sdk") { $SdkRoot = "E:\android-tools\sdk" }
}
if (-not $SdkRoot) { Write-Host "[错误] 找不到 Android SDK：请设置 ANDROID_SDK_ROOT / ANDROID_HOME，或传 -SdkRoot <SDK目录>" -ForegroundColor Red; exit 2 }
$btDir = Join-Path $SdkRoot ("build-tools\" + $BuildToolsVersion)
$apksigner = Join-Path $btDir "apksigner.bat"
$zipalign = Join-Path $btDir "zipalign.exe"

if (-not $JdkHome) {
  if ($env:JAVA_HOME -and (Test-Path -LiteralPath (Join-Path $env:JAVA_HOME "bin\java.exe"))) { $JdkHome = $env:JAVA_HOME } elseif (Test-Path -LiteralPath "E:\android-tools\jdk17\jdk-17.0.21.1+2\bin\java.exe") { $JdkHome = "E:\android-tools\jdk17\jdk-17.0.21.1+2" }
}
$java = if ($JdkHome) { Join-Path $JdkHome "bin\java.exe" } else { "" }

if (-not $Keystore -and -not $DryRun) {
  Write-Host ""
  Write-Host "请把密钥库文件拖进这个窗口（或输入完整路径），然后按回车：" -ForegroundColor Cyan
  $entered = Read-Host
  if ($entered) { $Keystore = $entered.Trim().Trim('"').Trim("'").Trim() }
}

$problems = @()
if (-not (Test-Path -LiteralPath $InputApk)) { $problems += "输入 APK 不存在：$InputApk" }
if (-not (Test-Path -LiteralPath $apksigner)) { $problems += "找不到 apksigner：$apksigner" }
if (-not (Test-Path -LiteralPath $zipalign)) { $problems += "找不到 zipalign：$zipalign" }
if (-not $java -or -not (Test-Path -LiteralPath $java)) { $problems += "找不到 JDK：请设置 JAVA_HOME 或传 -JdkHome <JDK目录>" }
if (-not $DryRun -and -not $Keystore) { $problems += "还没有提供密钥库路径。" } elseif (-not $DryRun -and -not (Test-Path -LiteralPath $Keystore)) { $problems += "密钥库不存在：$Keystore" }
if ($problems.Count -gt 0) {
  $problems | ForEach-Object { Write-Host ("[错误] " + $_) -ForegroundColor Red }
  exit 2
}

Write-Host "输入 APK ：$InputApk"
Write-Host "密钥库   ：$Keystore"
Write-Host "别名     ：$Alias"
Write-Host "输出 APK ：$OutFile"
Write-Host "JDK      ：$JdkHome"
if ($DryRun) {
  Write-Host "[DryRun] 环境检查通过；未读取密钥、未签名、未写文件。" -ForegroundColor Green
  exit 0
}
if ((Test-Path -LiteralPath $OutFile) -and -not $Force) {
  Write-Host "[错误] 输出文件已存在：$OutFile（确认覆盖请加 -Force）" -ForegroundColor Red
  exit 3
}

function Read-SecretText([string]$Prompt) {
  $sec = Read-Host -AsSecureString -Prompt $Prompt
  $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)
  try { return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr) }
  finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
}

$storePass = Read-SecretText "密钥库口令（$([IO.Path]::GetFileName($Keystore))）"
if (-not $storePass) { Write-Host "[错误] 口令不能为空。" -ForegroundColor Red; exit 4 }
$keyPass = Read-SecretText "密钥口令（alias: $Alias，直接回车 = 与密钥库口令相同）"
if (-not $keyPass) { $keyPass = $storePass }

$outDir = Split-Path -Parent $OutFile
if ($outDir -and -not (Test-Path -LiteralPath $outDir)) { New-Item -ItemType Directory -Path $outDir -Force | Out-Null }
$tmpAligned = Join-Path $androidRoot "build\aligned-for-sign.apk"
$oldJavaHome = $env:JAVA_HOME
$oldPath = $env:Path
$env:JAVA_HOME = $JdkHome
$env:Path = (Join-Path $JdkHome "bin") + ";" + $env:Path
$env:KS_PASS = $storePass
$env:KEY_PASS = $keyPass
try {
  Write-Host "[1/3] zipalign ..."
  & $zipalign -f -p 4 $InputApk $tmpAligned
  if ($LASTEXITCODE -ne 0) { throw "zipalign 失败（exit $LASTEXITCODE）" }
  Write-Host "[2/3] apksigner sign ..."
  & $apksigner sign --ks $Keystore --ks-key-alias $Alias --ks-pass env:KS_PASS --key-pass env:KEY_PASS --out $OutFile $tmpAligned
  if ($LASTEXITCODE -ne 0) { throw "apksigner sign 失败（exit $LASTEXITCODE）" }
  Write-Host "[3/3] apksigner verify ..."
  $verifyOut = & $apksigner verify --verbose --print-certs $OutFile 2>&1
  if ($LASTEXITCODE -ne 0) { $verifyOut | ForEach-Object { Write-Host $_ }; throw "apksigner verify 失败（exit $LASTEXITCODE）" }
  $verifyOut | ForEach-Object { Write-Host $_ }
  $size = (Get-Item -LiteralPath $OutFile).Length
  Write-Host ""
  Write-Host "签名完成：$OutFile（$size 字节）" -ForegroundColor Green
  Write-Host "校验通过。把该文件传到手机即可安装；升级发布请递增 versionCode 并使用同一密钥库。"
} catch {
  Write-Host ("[错误] " + $_.Exception.Message) -ForegroundColor Red
  exit 1
} finally {
  Remove-Item Env:KS_PASS -ErrorAction SilentlyContinue
  Remove-Item Env:KEY_PASS -ErrorAction SilentlyContinue
  $env:JAVA_HOME = $oldJavaHome
  $env:Path = $oldPath
  Remove-Item -LiteralPath $tmpAligned -ErrorAction SilentlyContinue
  $storePass = $null
  $keyPass = $null
}
