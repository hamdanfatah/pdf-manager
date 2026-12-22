<#
.SYNOPSIS
  Download and verify the external engines used by PDF Manager (portable, no system install).

.DESCRIPTION
  Every file is pinned to an exact release URL and SHA-256 hash; a mismatch aborts
  the script and nothing is installed. Engines are unpacked into ..\engines:

    qpdf 12.4.3          Apache-2.0   structure check, repair            (required)
    Tesseract 5.5.3      Apache-2.0   OCR + OCR verification gates       (required)
      tessdata_best/fast eng + ind + osd models                          (required)
    jbig2enc 0.32        Apache-2.0   lossless JBIG2 for black/white     (required)
    Ghostscript 10.08.1  AGPL-3.0     optional extra in "Maksimal" mode  (-WithGhostscript)

  Requires 7-Zip (to unpack the NSIS installers of Tesseract/Ghostscript without
  running them):  winget install 7zip.7zip

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\fetch_engines.ps1
  powershell -ExecutionPolicy Bypass -File scripts\fetch_engines.ps1 -WithGhostscript
#>
param(
    [switch]$WithGhostscript,
    [string]$Dest = (Join-Path (Split-Path $PSScriptRoot -Parent) "engines")
)
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$Pins = @{
    qpdf      = @{ Url = "https://github.com/qpdf/qpdf/releases/download/v12.4.3/qpdf-12.4.3-msvc64.zip"
                   Sha = "ca71e0cf021ba87613d791ac4c5ce735c10b6e21aee3ed1dae40a87f48cb7e30" }
    tesseract = @{ Url = "https://github.com/tesseract-ocr/tesseract/releases/download/5.5.3/tesseract-ocr-w64-setup-5.5.3.20260724.exe"
                   Sha = "bee9e3434bd94fd65387d9be28cd467a41f61b1275383b55b0f59a1331270ae4" }
    jbig2     = @{ Url = "https://github.com/agl/jbig2enc/releases/download/0.32/jbig2enc-0.32-Windows-X64-MSVC.zip"
                   Sha = "64c3d913b84c849148b965531732af1d7875e0e1448d98f106d7f8aa992c05e0" }
    gs        = @{ Url = "https://github.com/ArtifexSoftware/ghostpdl-downloads/releases/download/gs10081/gs10081w64.exe"
                   Sha = "e661bfbbbbbd3935a5b6f26dd5e5856e3b1434288178a1132be1cdd5fc28adb8" }
}
$Models = @(
    @{ Dir = "tessdata_best"; Name = "eng"; Url = "https://github.com/tesseract-ocr/tessdata_best/raw/main/eng.traineddata"; Sha = "8280aed0782fe27257a68ea10fe7ef324ca0f8d85bd2fd145d1c2b560bcb66ba" },
    @{ Dir = "tessdata_best"; Name = "ind"; Url = "https://github.com/tesseract-ocr/tessdata_best/raw/main/ind.traineddata"; Sha = "1f6596041ffb4cd5094e5f98764db43cfde04edb8f02b988f90ebc1353ac73b8" },
    @{ Dir = "tessdata_fast"; Name = "eng"; Url = "https://github.com/tesseract-ocr/tessdata_fast/raw/main/eng.traineddata"; Sha = "7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2" },
    @{ Dir = "tessdata_fast"; Name = "ind"; Url = "https://github.com/tesseract-ocr/tessdata_fast/raw/main/ind.traineddata"; Sha = "69786901da87ab8766c1ea7fbb10b28f2110c14da3f6c8f2735df131fba95d88" }
)
$OsdPin = @{ Url = "https://github.com/tesseract-ocr/tessdata/raw/main/osd.traineddata"; Sha = "e19f2ae860792fdf372cf48d8ce70ae5da3c4052962fe22e9de1f680c374bb0e" }

function Get-Pinned([string]$Url, [string]$Sha, [string]$Out) {
    if (Test-Path $Out) {
        if ((Get-FileHash $Out -Algorithm SHA256).Hash.ToLower() -eq $Sha) { return }
        Remove-Item $Out -Force
    }
    Write-Host "  unduh $Url"
    Invoke-WebRequest -Uri $Url -OutFile $Out -UseBasicParsing
    $got = (Get-FileHash $Out -Algorithm SHA256).Hash.ToLower()
    if ($got -ne $Sha) {
        Remove-Item $Out -Force
        throw "HASH TIDAK COCOK untuk $Url`n  diharapkan $Sha`n  didapat    $got`nUnduhan dibatalkan."
    }
    Write-Host "  SHA-256 cocok"
}

function Find-7Zip {
    foreach ($p in @("$env:ProgramFiles\7-Zip\7z.exe", "${env:ProgramFiles(x86)}\7-Zip\7z.exe")) {
        if ($p -and (Test-Path $p)) { return $p }
    }
    $c = Get-Command 7z.exe -ErrorAction SilentlyContinue
    if ($c) { return $c.Source }
    throw "7-Zip tidak ditemukan. Pasang dulu: winget install 7zip.7zip"
}

function Reset-Dir([string]$Path) {
    if (Test-Path $Path) { Remove-Item $Path -Recurse -Force }
    New-Item -ItemType Directory -Path $Path -Force | Out-Null
}

$Work = Join-Path $env:TEMP ("pdfm-engines-" + [guid]::NewGuid().ToString("N").Substring(0, 8))
New-Item -ItemType Directory -Path $Work -Force | Out-Null
New-Item -ItemType Directory -Path $Dest -Force | Out-Null
$SevenZip = Find-7Zip
try {
    # ---------------- qpdf ----------------
    Write-Host "[1/4] qpdf 12.4.3"
    $zip = Join-Path $Work "qpdf.zip"
    Get-Pinned $Pins.qpdf.Url $Pins.qpdf.Sha $zip
    $x = Join-Path $Work "x_qpdf"
    Expand-Archive $zip -DestinationPath $x -Force
    $root = Get-ChildItem $x -Directory | Select-Object -First 1
    Reset-Dir (Join-Path $Dest "qpdf")
    Copy-Item (Join-Path $root.FullName "bin") (Join-Path $Dest "qpdf\bin") -Recurse
    if (Test-Path (Join-Path $root.FullName "share")) {
        Copy-Item (Join-Path $root.FullName "share") (Join-Path $Dest "qpdf\share") -Recurse
    }

    # ---------------- Tesseract ----------------
    Write-Host "[2/4] Tesseract 5.5.3 + model bahasa"
    $exe = Join-Path $Work "tesseract-setup.exe"
    Get-Pinned $Pins.tesseract.Url $Pins.tesseract.Sha $exe
    $x = Join-Path $Work "x_tess"
    & $SevenZip x $exe "-o$x" -y | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "7-Zip gagal membongkar installer Tesseract" }
    $t = Join-Path $Dest "tesseract"
    Reset-Dir $t
    Copy-Item (Join-Path $x "tesseract.exe") $t
    Copy-Item (Join-Path $x "*.dll") $t
    Copy-Item (Join-Path $x "doc\LICENSE") $t      # Apache-2.0, shipped with the installer
    foreach ($m in @("tessdata_best", "tessdata_fast")) {
        $d = Join-Path $t $m
        New-Item -ItemType Directory -Path $d -Force | Out-Null
        Copy-Item (Join-Path $x "tessdata\configs") $d -Recurse
        Copy-Item (Join-Path $x "tessdata\tessconfigs") $d -Recurse
        Copy-Item (Join-Path $x "tessdata\pdf.ttf") $d
    }
    foreach ($m in $Models) {
        Get-Pinned $m.Url $m.Sha (Join-Path $t "$($m.Dir)\$($m.Name).traineddata")
    }
    $osdFile = Join-Path $Work "osd.traineddata"
    Get-Pinned $OsdPin.Url $OsdPin.Sha $osdFile
    Copy-Item $osdFile (Join-Path $t "tessdata_best\osd.traineddata")
    Copy-Item $osdFile (Join-Path $t "tessdata_fast\osd.traineddata")

    # ---------------- jbig2enc ----------------
    Write-Host "[3/4] jbig2enc 0.32"
    $zip = Join-Path $Work "jbig2.zip"
    Get-Pinned $Pins.jbig2.Url $Pins.jbig2.Sha $zip
    $x = Join-Path $Work "x_jbig2"
    Expand-Archive $zip -DestinationPath $x -Force
    $j = Join-Path $Dest "jbig2enc"
    Reset-Dir $j
    Copy-Item (Get-ChildItem $x -Recurse -Filter jbig2.exe | Select-Object -First 1).FullName $j
    $lic = Get-ChildItem $x -Recurse -Filter COPYING | Select-Object -First 1
    if ($lic) { Copy-Item $lic.FullName $j }
    # jbig2.exe needs the MSVC runtime (msvcp140/vcruntime140, toolset 14.51). A clean Windows has
    # none, and the runtime must be at least as new as the toolset: reuse qpdf's copy (14.52).
    Copy-Item (Join-Path $Dest "qpdf\bin\*140*.dll") $j

    # ---------------- Ghostscript (optional) ----------------
    if ($WithGhostscript) {
        Write-Host "[4/4] Ghostscript 10.08.1 (opsional, AGPL-3.0)"
        $exe = Join-Path $Work "gs.exe"
        Get-Pinned $Pins.gs.Url $Pins.gs.Sha $exe
        $x = Join-Path $Work "x_gs"
        & $SevenZip x $exe "-o$x" -y | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "7-Zip gagal membongkar installer Ghostscript" }
        $g = Join-Path $Dest "ghostscript"
        Reset-Dir $g
        foreach ($sub in @("bin", "lib", "Resource", "iccprofiles")) { Copy-Item (Join-Path $x $sub) (Join-Path $g $sub) -Recurse }
        Copy-Item (Join-Path $x "doc\COPYING") $g
        # Ghostscript needs the MSVC runtime; reuse the copy shipped with qpdf instead of installing vcredist
        Copy-Item (Join-Path $Dest "qpdf\bin\*140*.dll") (Join-Path $g "bin")
    } else {
        Write-Host "[4/4] Ghostscript dilewati (tambahkan -WithGhostscript bila diinginkan)"
    }

    # ---------------- smoke test ----------------
    # Some engines print their version on stderr; under "Stop" PowerShell 5.1 turns that into an
    # error, so the smoke test runs each one through cmd and checks the exit code instead.
    Write-Host "Uji cepat:"
    $checks = @(
        @{ Exe = (Join-Path $Dest "qpdf\bin\qpdf.exe"); Arg = "--version" },
        @{ Exe = (Join-Path $Dest "tesseract\tesseract.exe"); Arg = "--version" },
        @{ Exe = (Join-Path $Dest "jbig2enc\jbig2.exe"); Arg = "--version" }
    )
    if ($WithGhostscript) {
        $checks += @{ Exe = (Join-Path $Dest "ghostscript\bin\gswin64c.exe"); Arg = "--version" }
    }
    $failed = @()
    foreach ($c in $checks) {
        $out = cmd /c "`"$($c.Exe)`" $($c.Arg) 2>&1"
        if ($LASTEXITCODE -ne 0) { $failed += $c.Exe; Write-Host "  GAGAL: $($c.Exe)" }
        else { Write-Host ("  " + ($out | Select-Object -First 1)) }
    }
    if ($failed.Count -gt 0) { throw "Uji cepat gagal untuk: $($failed -join ', ')" }
    Write-Host "Selesai. Engine terpasang di $Dest"
}
finally {
    Remove-Item $Work -Recurse -Force -ErrorAction SilentlyContinue
}
