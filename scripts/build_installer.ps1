<#
.SYNOPSIS
  Build the PDF Manager installer: dist\PDF-Manager-<versi>-setup.exe

.DESCRIPTION
  Every download is pinned to a SHA-256 hash; a mismatch stops the build.

    1. Python 3.14.11 embeddable package (python.org)            -> build\app\python
    2. Python packages from installer\requirements-lock.txt       -> build\app\python\Lib\site-packages
       pip runs with --require-hashes: every wheel must match the hash PyPI published.
    3. App code (pdfm, ui) and the engines qpdf, Tesseract, jbig2enc from engines\.
       Ghostscript (AGPL-3.0) is NOT included.
    4. THIRD-PARTY-NOTICES.txt and BUILD-INFO.txt
    5. Checks: every DLL import is shipped or part of Windows (installer\check_bundle.py),
       and the bundled Python imports every module the app needs.
    6. NSIS 3.13 compiles installer\pdfmanager.nsi

  Why an embeddable Python rather than PyInstaller: see docs\DECISIONS.md (D10).

  Requires setup.bat to have run once (engines\ and .venv with requirements-dev.txt).

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\build_installer.ps1
#>
param(
    [switch]$SkipInstaller      # stop after step 5 (bundle in build\app, no setup.exe)
)
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$Root = Split-Path $PSScriptRoot -Parent
$HostPy = Join-Path $Root ".venv\Scripts\python.exe"
$Build = Join-Path $Root "build"
$Cache = Join-Path $Build "cache"
$App = Join-Path $Build "app"
$Dist = Join-Path $Root "dist"

$Pins = @{
    python = @{ Url = "https://www.python.org/ftp/python/3.14.11/python-3.14.11-embed-amd64.zip"
                Sha = "52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964"   # python.org release API
                Version = "3.14.11"; Dll = "python314.dll"; Pth = "python314._pth"; Zip = "python314.zip" }
    # SourceForge publishes only MD5 and Scoop only SHA-1; the SHA-256 below was taken from the file
    # whose MD5 (SourceForge 530e3623c077cba879ed2ae6e13be362) and SHA-1 (Scoop Extras
    # db14f8af2ea346b786c6ae19343f61aaf5e09b8e) both matched.
    nsis   = @{ Url = "https://downloads.sourceforge.net/project/nsis/NSIS%203/3.13/nsis-3.13.zip"
                Sha = "ba63dffc4410ee89193e1cb5a41989991bd77c61068da17e3156d136b7b0b3d8"; Dir = "nsis-3.13" }
}

function Get-Pinned([string]$Url, [string]$Sha, [string]$Out) {
    if (Test-Path $Out) {
        if ((Get-FileHash $Out -Algorithm SHA256).Hash.ToLower() -eq $Sha) { return }
        Remove-Item $Out -Force
    }
    Write-Host "  unduh $Url"
    # curl.exe ships with Windows 10 1803+. Invoke-WebRequest gets SourceForge's HTML landing page
    # instead of the file (seen in testing: the hash check caught it).
    & "$env:SystemRoot\System32\curl.exe" --silent --show-error --fail --location --proto "=https" --output $Out $Url
    if ($LASTEXITCODE -ne 0) { throw "Unduhan gagal (curl $LASTEXITCODE): $Url" }
    $got = (Get-FileHash $Out -Algorithm SHA256).Hash.ToLower()
    if ($got -ne $Sha) {
        Remove-Item $Out -Force
        throw "HASH TIDAK COCOK untuk $Url`n  diharapkan $Sha`n  didapat    $got"
    }
    Write-Host "  SHA-256 cocok"
}

# Native tools write warnings to stderr; Windows PowerShell 5.1 would turn those into
# terminating errors. Run them with stderr folded into the output and judge by exit code only.
function Invoke-Native([string]$Exe, [string[]]$Arguments) {
    $old = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        & $Exe @Arguments 2>&1 | ForEach-Object { Write-Host "    $_" }
        $code = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $old
    }
    if ($code -ne 0) { throw "$(Split-Path $Exe -Leaf) gagal (kode $code)" }
}

function Reset-Dir([string]$Path) {
    if (Test-Path $Path) { Remove-Item $Path -Recurse -Force }
    New-Item -ItemType Directory -Path $Path -Force | Out-Null
}

$Ver = (Select-String -Path (Join-Path $Root "pdfm\__init__.py") -Pattern '__version__ = "([^"]+)"').Matches[0].Groups[1].Value
Write-Host "PDF Manager $Ver - build installer"

if (-not (Test-Path $HostPy)) { throw "Jalankan setup.bat dulu (.venv belum ada)." }
foreach ($f in @("qpdf\bin\qpdf.exe", "tesseract\tesseract.exe", "tesseract\LICENSE", "jbig2enc\jbig2.exe", "jbig2enc\COPYING",
                 "tesseract\tessdata_best\ind.traineddata", "tesseract\tessdata_fast\osd.traineddata")) {
    if (-not (Test-Path (Join-Path $Root "engines\$f"))) {
        throw "engines\$f tidak ada. Jalankan setup.bat (atau scripts\fetch_engines.ps1) dulu."
    }
}
New-Item -ItemType Directory -Path $Cache -Force | Out-Null
Reset-Dir $App

# ---------------------------------------------------------------- 1. Python
Write-Host "[1/6] Python $($Pins.python.Version) embeddable"
$pyZip = Join-Path $Cache "python-$($Pins.python.Version)-embed-amd64.zip"
Get-Pinned $Pins.python.Url $Pins.python.Sha $pyZip
$PyDir = Join-Path $App "python"
Expand-Archive $pyZip -DestinationPath $PyDir -Force
# Search path of the bundled interpreter: stdlib zip, its own folder, site-packages, and the
# install folder (where pdfm lives). PYTHONPATH and the user's site-packages are ignored.
[IO.File]::WriteAllLines((Join-Path $PyDir $Pins.python.Pth),
    [string[]]@($Pins.python.Zip, ".", "Lib\site-packages", "..", "import site"))

# ---------------------------------------------------------------- 2. packages
Write-Host "[2/6] Paket Python (hash dikunci di installer\requirements-lock.txt)"
$lock = Join-Path $Root "installer\requirements-lock.txt"
$noBinary = (Select-String -Path $lock -Pattern '^# no-binary: (.+)$').Matches[0].Groups[1].Value.Trim()
$Site = Join-Path $PyDir "Lib\site-packages"
Invoke-Native $HostPy @("-m", "pip", "install", "--disable-pip-version-check", "--no-warn-script-location",
    "--require-hashes", "--only-binary=:all:", "--no-binary=$noBinary", "--target", $Site, "-r", $lock)
# console-script launchers point at the build machine's Python: useless in the bundle
Remove-Item (Join-Path $Site "bin") -Recurse -Force -ErrorAction SilentlyContinue

# ---------------------------------------------------------------- 3. app + engines
Write-Host "[3/6] Kode aplikasi dan engine (tanpa Ghostscript)"
Copy-Item (Join-Path $Root "pdfm") $App -Recurse
Copy-Item (Join-Path $Root "ui") $App -Recurse
Get-ChildItem $App -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force
$Eng = Join-Path $App "engines"
New-Item -ItemType Directory -Path (Join-Path $Eng "qpdf") -Force | Out-Null
Copy-Item (Join-Path $Root "engines\qpdf\bin") (Join-Path $Eng "qpdf\bin") -Recurse   # share\doc (manual) left out
Copy-Item (Join-Path $Root "engines\tesseract") $Eng -Recurse
Copy-Item (Join-Path $Root "engines\jbig2enc") $Eng -Recurse
$copyright = & (Join-Path $Eng "qpdf\bin\qpdf.exe") --copyright
[IO.File]::WriteAllLines((Join-Path $Eng "qpdf\COPYRIGHT.txt"), [string[]]$copyright)

# ---------------------------------------------------------------- 4. notices
Write-Host "[4/6] Lisensi dan info build"
Invoke-Native $HostPy @((Join-Path $Root "installer\notices.py"), $App, $Pins.python.Version)
$lockSha = (Get-FileHash $lock -Algorithm SHA256).Hash.ToLower()
[IO.File]::WriteAllLines((Join-Path $App "BUILD-INFO.txt"), [string[]]@(
    "PDF Manager $Ver",
    "Dibangun     : $(Get-Date -Format 'yyyy-MM-dd HH:mm zzz')",
    "Python       : $($Pins.python.Version) embeddable, SHA-256 $($Pins.python.Sha)",
    "Paket Python : installer\requirements-lock.txt, SHA-256 $lockSha",
    "Engine       : qpdf 12.4.3, Tesseract 5.5.3 (tessdata_best + tessdata_fast: ind, eng, osd), jbig2enc 0.32",
    "Ghostscript  : tidak disertakan"))

# ---------------------------------------------------------------- 5. checks
Write-Host "[5/6] Pemeriksaan bundle"
Invoke-Native $HostPy @((Join-Path $Root "installer\check_bundle.py"), $App)
$BundledPy = Join-Path $PyDir "python.exe"
$smoke = "import sys, clr, webview, ocrmypdf, pikepdf, pypdfium2, cv2, numpy, PIL, rapidfuzz, fontTools.subset, docx, msoffcrypto, pdfminer; " +
         "import pdfm, pdfm.gui, pdfm.ops, pdfm.compress, pdfm.worker, pdfm.render, pdfm.edit, pdfm.office, pdfm.pdf2docx, pdfm.printing; from pdfm import engines; " +
         "assert pdfm.__file__.startswith(sys.prefix.rsplit('\\', 1)[0]), pdfm.__file__; " +
         "print('python', sys.version.split()[0], '|', pdfm.__file__); " +
         "print('engine', {n: engines.have(n) for n in ('qpdf', 'tesseract', 'jbig2', 'ghostscript')}); " +
         "assert all(engines.have(n) for n in ('qpdf', 'tesseract', 'jbig2')) and not engines.have('ghostscript')"
Invoke-Native $BundledPy @("-X", "utf8", "-c", $smoke)
Get-ChildItem $App -Recurse -Directory -Filter "__pycache__" | Where-Object { $_.FullName -like "$App\pdfm*" } | Remove-Item -Recurse -Force
Invoke-Native $BundledPy @("-m", "compileall", "-q", (Join-Path $App "pdfm"))
$appMB = [math]::Round(((Get-ChildItem $App -Recurse -File | Measure-Object Length -Sum).Sum / 1MB), 1)
Write-Host "  bundle: $appMB MB di $App"
if ($SkipInstaller) { return }

# ---------------------------------------------------------------- 6. installer
Write-Host "[6/6] Installer (NSIS 3.13)"
$nsisZip = Join-Path $Cache "nsis-3.13.zip"
Get-Pinned $Pins.nsis.Url $Pins.nsis.Sha $nsisZip
$Nsis = Join-Path $Cache $Pins.nsis.Dir
if (-not (Test-Path (Join-Path $Nsis "makensis.exe"))) { Expand-Archive $nsisZip -DestinationPath $Cache -Force }
New-Item -ItemType Directory -Path $Dist -Force | Out-Null
$Out = Join-Path $Dist "PDF-Manager-$Ver-setup.exe"
Invoke-Native (Join-Path $Nsis "makensis.exe") @("/V2", "/INPUTCHARSET", "UTF8", "/DVERSION=$Ver", "/DAPPDIR=$App",
    "/DOUTFILE=$Out", "/DPYDLL=$($Pins.python.Dll)", (Join-Path $Root "installer\pdfmanager.nsi"))
$sha = (Get-FileHash $Out -Algorithm SHA256).Hash.ToLower()
[IO.File]::WriteAllLines((Join-Path $Dist "SHA256SUMS.txt"), [string[]]@("$sha  $(Split-Path $Out -Leaf)"))
Copy-Item (Join-Path $Root "installer\CARA-MEMASANG.txt") $Dist -Force    # guide for the people who install it
$setupMB = [math]::Round((Get-Item $Out).Length / 1MB, 1)
Write-Host ""
Write-Host "Selesai: $Out ($setupMB MB, terpasang $appMB MB)"
Write-Host "SHA-256: $sha"
