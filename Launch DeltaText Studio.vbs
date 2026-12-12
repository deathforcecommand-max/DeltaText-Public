Option Explicit
Dim files, shell, folder, program, arguments, argument
Set files = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")
folder = files.GetParentFolderName(WScript.ScriptFullName)
program = folder & "\dist\DeltaText Studio.exe"
arguments = ""
If Not files.FileExists(program) Then
    program = folder & "\.venv\Scripts\pythonw.exe"
    arguments = " " & Chr(34) & folder & "\studio_launcher.py" & Chr(34)
End If
For Each argument In WScript.Arguments
    arguments = arguments & " " & Chr(34) & argument & Chr(34)
Next
If Not files.FileExists(program) Then
    MsgBox "DeltaText Studio is not installed in this folder yet. Open docs\studio-guide.md for setup instructions, or use the packaged DeltaText Studio.exe.", vbInformation, "DeltaText Studio"
Else
    shell.CurrentDirectory = folder
    shell.Run Chr(34) & program & Chr(34) & arguments, 1, False
End If
