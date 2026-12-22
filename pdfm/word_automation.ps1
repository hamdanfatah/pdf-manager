# Microsoft Word automation for PDF Manager (called by pdfm/office.py, never by the user).
#
# Reads ONE JSON request on stdin (so a document password never appears on a command line):
#   {"mode": "topdf" | "todocx", "input": "...", "output": "...", "text_out": "..." | null,
#    "password": "..." | null, "pdfa": false, "markup": false, "bookmarks": true}
# Writes JSON lines on stdout: started -> opened -> saved | error.
#
# Safety:
#   * macros never run (AutomationSecurity = msoAutomationSecurityForceDisable);
#   * Word's own options are not changed (they would persist in the user's profile);
#   * Quit is only called on the Word instance this script created: if Word attached to an
#     instance the user already had open, only our document is closed.
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false

function Emit($obj) {
    [Console]::Out.WriteLine(($obj | ConvertTo-Json -Compress -Depth 4))
    [Console]::Out.Flush()
}

function Automation-Pids {
    @(Get-CimInstance Win32_Process -Filter "Name='WINWORD.EXE'" -ErrorAction SilentlyContinue |
      Where-Object { $_.CommandLine -match "-Embedding" } | ForEach-Object { [int]$_.ProcessId })
}

$req = [Console]::In.ReadToEnd() | ConvertFrom-Json
$word = $null
$doc = $null
$own = $false
$code = 0
try {
    $before = Automation-Pids
    $word = New-Object -ComObject Word.Application
    $mine = @(Automation-Pids | Where-Object { $before -notcontains $_ })
    $own = $mine.Count -gt 0
    Emit @{ event = "started"; pids = $mine; version = [string]$word.Version; own = $own }
    $word.Visible = $false
    $word.DisplayAlerts = 0                 # wdAlertsNone
    $word.AutomationSecurity = 3            # msoAutomationSecurityForceDisable

    # A password is always passed: without one Word would show its own password prompt for a
    # protected document. Word ignores it for unprotected files.
    $pw = if ($req.password) { [string]$req.password } else { "pdfm-tanpa-password-" + [guid]::NewGuid().ToString() }
    # Documents.Open(FileName, ConfirmConversions, ReadOnly, AddToRecentFiles, PasswordDocument,
    #                PasswordTemplate, Revert, WritePasswordDocument, WritePasswordTemplate)
    $doc = $word.Documents.Open([string]$req.input, $false, $true, $false, $pw, "", $false, "", "")
    Emit @{ event = "opened"; pages = [int]$doc.ComputeStatistics(2); words = [int]$doc.ComputeStatistics(0) }

    if ($req.text_out) {
        [IO.File]::WriteAllText([string]$req.text_out, [string]$doc.Content.Text, (New-Object System.Text.UTF8Encoding $false))
    }
    if ($req.mode -eq "topdf") {
        $item = if ($req.markup) { 7 } else { 0 }          # wdExportDocumentWithMarkup | wdExportDocumentContent
        $bm = if ($req.bookmarks) { 1 } else { 0 }         # wdExportCreateHeadingBookmarks | none
        # ExportAsFixedFormat(OutputFileName, ExportFormat=PDF, OpenAfterExport, OptimizeFor=print,
        #   Range=all, From, To, Item, IncludeDocProps, KeepIRM, CreateBookmarks, DocStructureTags,
        #   BitmapMissingFonts, UseISO19005_1)
        $doc.ExportAsFixedFormat([string]$req.output, 17, $false, 0, 0, 1, 1, $item, $true, $true, $bm, $true,
                                 $true, [bool]$req.pdfa)
    } elseif ($req.mode -eq "todocx") {
        $doc.SaveAs2([string]$req.output, 16)               # wdFormatXMLDocument
    } else {
        throw "mode tidak dikenal: $($req.mode)"
    }
    Emit @{ event = "saved" }
} catch {
    $e = $_.Exception
    while ($e.InnerException) { $e = $e.InnerException }
    Emit @{ event = "error"; message = [string]$e.Message; hresult = [int]$e.HResult }
    $code = 1
} finally {
    if ($doc) { try { $doc.Close([ref]0) } catch {} ; try { [void][Runtime.InteropServices.Marshal]::ReleaseComObject($doc) } catch {} }
    if ($word) {
        if ($own) { try { $word.Quit([ref]0) } catch {} }
        try { [void][Runtime.InteropServices.Marshal]::ReleaseComObject($word) } catch {}
    }
}
exit $code
