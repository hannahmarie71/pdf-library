# Tries the finished Windows version on this computer. Pictures and answers go to build\seen.
$ErrorActionPreference = "Stop"
Set-Location (Split-Path (Split-Path $PSScriptRoot))
$seen = "$PWD\build\seen"; $work = "$PWD\build\try"; $app = "$PWD\build\win"
foreach ($d in $seen, $work) { if (Test-Path $d) { Remove-Item -Recurse -Force $d } }
New-Item -ItemType Directory $seen, "$work\pdfs", "$work\data" | Out-Null
$edge = "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe"
function Edge($what, $page) { Start-Process $edge -ArgumentList "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--user-data-dir=`"$work\edge`"", $what, "`"file:///$($page.Replace('\','/'))`"" -Wait }
$t = "$PWD\win\test"; Copy-Item "$t\*.html" $work
Edge "--print-to-pdf=`"$work\a.pdf`"" "$work\memory.html"
Edge "--print-to-pdf=`"$work\b.pdf`"" "$work\hebrew.html"
Edge "--window-size=1120,1500 --screenshot=`"$work\scan.png`"" "$work\scan.html"
Edge "--print-to-pdf=`"$work\c.pdf`"" "$work\picture.html"
$king = "The King in Isaiah " + [char]0x05DE + [char]0x05DC + [char]0x05DA + " - M" + [char]0xFC + "ller - 2013.pdf"
Move-Item "$work\a.pdf" "$work\pdfs\Cultural Memory and the Archive - Example - 2015.pdf"
Move-Item "$work\b.pdf" "$work\pdfs\$king"
Move-Item "$work\c.pdf" "$work\pdfs\A Letter from the Harbour - Keeper - 1920.pdf"

$env:PYTHONUTF8 = "1"; $env:PDFLIB_TOOLS = "$app\poppler"; $env:PDFLIB_READSCAN = "$app\PDF Library.exe"
& "$app\python\python.exe" -B "$t\check.py" "$app\app" "$work\pdfs"; $parts = $LASTEXITCODE

$env:PDFLIB_DATA = "$work\data"; $env:PDFLIB_PICK = "$work\pdfs"; $env:PDFLIB_SCRIPT = "$t\page.js"; $env:PDFLIB_OUT = $seen
$p = Start-Process "$app\PDF Library.exe" -PassThru -RedirectStandardError "$seen\errors.txt"
if (-not $p.WaitForExit(200000)) { "the app did not close by itself"; $p.Kill() } else { "app closed with $($p.ExitCode)" }
if (Test-Path "$seen\answer.json") { Get-Content "$seen\answer.json" -Encoding UTF8 } else { "NO ANSWER"; Get-Content "$seen\errors.txt" }
Start-Sleep 2
"left running: " + (@(Get-Process python -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "$app*" }).Count)
Get-ChildItem "$work\data" -Recurse -File | Where-Object { $_.FullName -notlike "*\browser\*" } | ForEach-Object { "{0,9} {1}" -f $_.Length, $_.FullName.Substring($work.Length) }
Get-Content "$work\data\config.json"
if ($parts -or -not (Test-Path "$seen\answer.json")) { exit 1 }

# the installer: put in, start, take out again; the notes stay
$here = "$env:LOCALAPPDATA\Programs\PDF Library"
Start-Process "build\PDF-Library-Windows.exe" -ArgumentList "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART" -Wait
"installed: " + (Test-Path "$here\PDF Library.exe") + ", in the Start menu: " + (Test-Path "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\PDF Library\PDF Library.lnk")
Remove-Item "$seen\answer.json"; $env:PDFLIB_SCRIPT = "$t\again.js"
$p = Start-Process "$here\PDF Library.exe" -PassThru -ArgumentList "`"$work\pdfs\$king`""
if (-not $p.WaitForExit(90000)) { $p.Kill() }
Get-Content "$seen\answer.json" -Encoding UTF8
Start-Process "$here\unins000.exe" -ArgumentList "/VERYSILENT", "/SUPPRESSMSGBOXES" -Wait; Start-Sleep 3
"removed: " + (-not (Test-Path "$here\PDF Library.exe")) + ", notes kept: " + (Test-Path "$work\data\notes.db")
exit 0
