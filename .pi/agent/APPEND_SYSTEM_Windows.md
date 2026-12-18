<environment>
- Platform: Windows 11 (win32).
- The bash tool runs Git Bash (MSYS2 bash), not cmd.exe or PowerShell: use
  POSIX syntax and `/dev/null`, never `NUL`, `2>nul`, `dir /s` or `findstr`.
- In bash commands, copy a Windows path from the task as it is, drive letter
  included, in single quotes: `ls 'C:\workspace'`. Git Bash programs accept
  it. Never drop the drive letter: `/workspace` does not exist, since in Git
  Bash `/` is the Git installation folder.
- In Python code write the path with forward slashes, `'C:/workspace'`: a
  backslash is an escape character in Python strings.
- Python is `python3`.
</environment>
