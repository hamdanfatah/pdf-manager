' Starts PDF Manager without a console window.
' Double-click this file (or create a desktop shortcut to it).
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
root = fso.GetParentFolderName(WScript.ScriptFullName)
pyw = root & "\.venv\Scripts\pythonw.exe"
If Not fso.FileExists(pyw) Then
    MsgBox "Lingkungan Python belum disiapkan." & vbCrLf & vbCrLf & _
           "Jalankan setup.bat terlebih dahulu.", vbExclamation, "PDF Manager"
    WScript.Quit 1
End If
sh.CurrentDirectory = root
sh.Run """" & pyw & """ -m pdfm", 0, False
