; PDF Manager installer (NSIS 3). Built by scripts\build_installer.ps1, which passes:
;   /DVERSION=1.1.0  /DAPPDIR=<staged bundle>  /DOUTFILE=<setup.exe>  /DPYDLL=python314.dll
;
; Per-user install: no administrator rights, no UAC prompt. Files go to
; %LOCALAPPDATA%\Programs\PDF Manager; settings and history stay in %LOCALAPPDATA%\PDF Manager
; and survive uninstall and upgrade.

Unicode true
ManifestDPIAware true
RequestExecutionLevel user
SetCompressor /SOLID lzma
SetCompressorDictSize 64

!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "x64.nsh"
!include "WinVer.nsh"
!include "FileFunc.nsh"

!macro Require NAME
  !ifndef ${NAME}
    !error "${NAME} is not defined: build with scripts\build_installer.ps1"
  !endif
!macroend
!insertmacro Require VERSION
!insertmacro Require APPDIR
!insertmacro Require OUTFILE
!insertmacro Require PYDLL

!define APP "PDF Manager"
!define REGKEY "Software\PDFManager"
!define UNINST_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\PDFManager"
!define WEBVIEW2_GUID "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
; Marker that a folder holds a PDF Manager install; nothing is deleted without it.
!define MARKER "pdfm\__init__.py"

Name "${APP} ${VERSION}"
OutFile "${OUTFILE}"
InstallDir "$LOCALAPPDATA\Programs\${APP}"
InstallDirRegKey HKCU "${REGKEY}" "InstallDir"
BrandingText "${APP} ${VERSION}"
ShowInstDetails nevershow
ShowUninstDetails nevershow

; ---------------------------------------------------------------- pages
!define MUI_ICON "${APPDIR}\ui\pdfmanager.ico"
!define MUI_UNICON "${APPDIR}\ui\pdfmanager.ico"
!define MUI_ABORTWARNING

!define MUI_WELCOMEPAGE_TEXT "Program ini akan memasang ${APP} ${VERSION}: membaca, mengedit, dan mencetak PDF; konversi PDF ke Word dan Word ke PDF; kompresi, gabung, pisah, OCR, PDF/A, dan alat PDF lainnya. Semua proses berjalan di komputer ini; file tidak dikirim ke internet.$\r$\n$\r$\nTidak perlu hak administrator. Ukuran setelah terpasang sekitar 470 MB.$\r$\n$\r$\nKlik Berikutnya untuk melanjutkan."
!insertmacro MUI_PAGE_WELCOME

!define MUI_PAGE_CUSTOMFUNCTION_LEAVE DirLeave
!insertmacro MUI_PAGE_DIRECTORY

!insertmacro MUI_PAGE_INSTFILES

!define MUI_FINISHPAGE_RUN "$INSTDIR\python\pythonw.exe"
!define MUI_FINISHPAGE_RUN_PARAMETERS "-m pdfm"
!define MUI_FINISHPAGE_RUN_TEXT "Buka ${APP} sekarang"
!define MUI_FINISHPAGE_SHOWREADME ""
!define MUI_FINISHPAGE_SHOWREADME_TEXT "Buat shortcut di Desktop"
!define MUI_FINISHPAGE_SHOWREADME_FUNCTION CreateDesktopShortcut
!insertmacro MUI_PAGE_FINISH

!define MUI_UNCONFIRMPAGE_TEXT_TOP "${APP} akan dihapus dari folder di bawah ini. Pengaturan dan riwayat di %LOCALAPPDATA%\${APP} tidak dihapus; file PDF Anda tidak tersentuh."
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

!insertmacro MUI_LANGUAGE "Indonesian"

VIProductVersion "${VERSION}.0"
VIAddVersionKey /LANG=${LANG_INDONESIAN} "ProductName" "${APP}"
VIAddVersionKey /LANG=${LANG_INDONESIAN} "FileDescription" "${APP} Setup"
VIAddVersionKey /LANG=${LANG_INDONESIAN} "FileVersion" "${VERSION}"
VIAddVersionKey /LANG=${LANG_INDONESIAN} "ProductVersion" "${VERSION}"
VIAddVersionKey /LANG=${LANG_INDONESIAN} "LegalCopyright" "Lihat THIRD-PARTY-NOTICES.txt"

; ---------------------------------------------------------------- helpers
; Always install into a folder of our own, even if the user picks e.g. "D:\Apps".
; The uninstaller deletes whole subfolders, so it must never share a folder with other files.
!macro NormalizeInstDir
  ${GetFileName} "$INSTDIR" $0
  ${If} $0 != "${APP}"
    StrCpy $INSTDIR "$INSTDIR\${APP}"
  ${EndIf}
!macroend

; A running PDF Manager keeps python3xx.dll mapped, so opening it for writing fails.
!macro EnsureNotRunning un
  Function ${un}EnsureNotRunning
    IfFileExists "$INSTDIR\python\${PYDLL}" 0 done
    retry:
      ClearErrors
      FileOpen $0 "$INSTDIR\python\${PYDLL}" a
      IfErrors 0 free
      MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "${APP} masih terbuka (atau masih memproses file).$\r$\n$\r$\nTutup aplikasinya, lalu klik Retry." /SD IDCANCEL IDRETRY retry
      Abort
    free:
      FileClose $0
    done:
  FunctionEnd
!macroend
!insertmacro EnsureNotRunning ""
!insertmacro EnsureNotRunning "un."

!macro RemoveAppFiles
  RMDir /r "$INSTDIR\python"
  RMDir /r "$INSTDIR\pdfm"
  RMDir /r "$INSTDIR\ui"
  RMDir /r "$INSTDIR\engines"
  Delete "$INSTDIR\THIRD-PARTY-NOTICES.txt"
  Delete "$INSTDIR\BUILD-INFO.txt"
!macroend

Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP "${APP} membutuhkan Windows 64-bit." /SD IDOK
    Abort
  ${EndIf}
  ${IfNot} ${AtLeastWin10}
    MessageBox MB_ICONSTOP "${APP} membutuhkan Windows 10 atau 11." /SD IDOK
    Abort
  ${EndIf}
  ; The window is drawn by Microsoft Edge WebView2 (part of Windows 11, usually present on 10).
  ReadRegStr $0 HKLM "SOFTWARE\Microsoft\EdgeUpdate\Clients\${WEBVIEW2_GUID}" "pv"
  ${If} $0 == ""
  ${OrIf} $0 == "0.0.0.0"
    ReadRegStr $0 HKCU "Software\Microsoft\EdgeUpdate\Clients\${WEBVIEW2_GUID}" "pv"
  ${EndIf}
  ${If} $0 == ""
  ${OrIf} $0 == "0.0.0.0"
    ${If} ${Cmd} `MessageBox MB_YESNO|MB_ICONEXCLAMATION "Microsoft Edge WebView2 Runtime belum terpasang. ${APP} membutuhkannya untuk menampilkan jendela.$\r$\n$\r$\nBuka halaman unduhan resmi Microsoft sekarang? Pemasangan ${APP} tetap dilanjutkan." /SD IDNO IDYES`
      ExecShell "open" "https://go.microsoft.com/fwlink/p/?LinkId=2124703"
    ${EndIf}
  ${EndIf}
FunctionEnd

Function DirLeave
  !insertmacro NormalizeInstDir
FunctionEnd

Function CreateDesktopShortcut
  CreateShortcut "$DESKTOP\${APP}.lnk" "$INSTDIR\python\pythonw.exe" "-m pdfm" "$INSTDIR\ui\pdfmanager.ico" 0 SW_SHOWNORMAL "" "Kompres, gabung, pisah, dan OCR PDF"
FunctionEnd

; ---------------------------------------------------------------- install
Section "PDF Manager" SecMain
  SectionIn RO
  SetShellVarContext current
  !insertmacro NormalizeInstDir
  Call EnsureNotRunning

  ; Upgrade: remove the previous version's program files first, so no stale module survives.
  ${If} ${FileExists} "$INSTDIR\${MARKER}"
    !insertmacro RemoveAppFiles
  ${EndIf}

  SetOutPath "$INSTDIR"
  File /r "${APPDIR}\*.*"
  WriteUninstaller "$INSTDIR\uninstall.exe"

  CreateShortcut "$SMPROGRAMS\${APP}.lnk" "$INSTDIR\python\pythonw.exe" "-m pdfm" "$INSTDIR\ui\pdfmanager.ico" 0 SW_SHOWNORMAL "" "Kompres, gabung, pisah, dan OCR PDF"

  WriteRegStr HKCU "${REGKEY}" "InstallDir" "$INSTDIR"
  WriteRegStr HKCU "${REGKEY}" "Version" "${VERSION}"
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayName" "${APP}"
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayIcon" "$INSTDIR\ui\pdfmanager.ico"
  WriteRegStr HKCU "${UNINST_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINST_KEY}" "UninstallString" '"$INSTDIR\uninstall.exe"'
  WriteRegStr HKCU "${UNINST_KEY}" "QuietUninstallString" '"$INSTDIR\uninstall.exe" /S'
  WriteRegDWORD HKCU "${UNINST_KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINST_KEY}" "NoRepair" 1
  ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
  IntFmt $0 "0x%08X" $0
  WriteRegDWORD HKCU "${UNINST_KEY}" "EstimatedSize" "$0"
SectionEnd

; ---------------------------------------------------------------- uninstall
Section "Uninstall"
  SetShellVarContext current
  Call un.EnsureNotRunning
  ${If} ${FileExists} "$INSTDIR\${MARKER}"
    !insertmacro RemoveAppFiles
  ${EndIf}
  Delete "$INSTDIR\uninstall.exe"
  RMDir "$INSTDIR"          ; only if empty: anything the user put there stays

  Delete "$SMPROGRAMS\${APP}.lnk"
  Delete "$DESKTOP\${APP}.lnk"
  DeleteRegKey HKCU "${UNINST_KEY}"
  DeleteRegKey HKCU "${REGKEY}"
SectionEnd
