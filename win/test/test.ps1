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

New-Item -ItemType Directory "$seen\pdfs" | Out-Null; Copy-Item "$work\pdfs\*" "$seen\pdfs"
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
function Photo($name) {
  $b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds; $i = New-Object System.Drawing.Bitmap $b.Width, $b.Height
  $g = [System.Drawing.Graphics]::FromImage($i); $g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size); $i.Save("$seen\$name.png"); $g.Dispose(); $i.Dispose()
}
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
# a stranger's very first start: is the folder question there?
$env:PDFLIB_DATA = "$work\first"; Remove-Item Env:PDFLIB_PICK, Env:PDFLIB_SCRIPT
$p = Start-Process "$app\PDF Library.exe" -PassThru; Start-Sleep 9; Photo "7-first-start"; $p.Kill(); Start-Sleep 2
"left running after being ended: " + (@(Get-Process python -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "$app*" }).Count)
# the same library again without a script, as a person sees it; then closed like a person does
$env:PDFLIB_DATA = "$work\data"
$p = Start-Process "$app\PDF Library.exe" -PassThru -ArgumentList "`"$work\pdfs\$king`""; Start-Sleep 12; Photo "8-window"
$q = Start-Process "$app\PDF Library.exe" -PassThru -ArgumentList "`"$work\pdfs\Cultural Memory and the Archive - Example - 2015.pdf`""; "a second start leaves by itself: " + $q.WaitForExit(8000); Start-Sleep 5; Photo "9-second-file"
[void]$p.CloseMainWindow(); "closed with the x: " + $p.WaitForExit(15000)
$env:PDFLIB_PICK = "$work\pdfs"; $env:PDFLIB_SCRIPT = "$t\page.js"
if ((Get-Content "$seen\answer.json" -Raw -ErrorAction SilentlyContinue) -match '"failed"') { "THE PAGE TEST FAILED"; exit 1 }
if ($parts -or -not (Test-Path "$seen\answer.json")) { exit 1 }

# 40 PDFs: several are read at the same time
& "$app\python\python.exe" -B "$t\many.py" "$work\many"
$env:PDFLIB_DATA = "$work\manydata"; $env:PDFLIB_PICK = "$work\many"; $env:PDFLIB_SCRIPT = "$t\many.js"; Remove-Item "$seen\answer.json"
$p = Start-Process "$app\PDF Library.exe" -PassThru; if (-not $p.WaitForExit(150000)) { $p.Kill() }
Get-Content "$seen\answer.json" -Encoding UTF8
if ((Get-Content "$seen\answer.json" -Raw) -match '"failed"') { "THE TEST WITH 40 PDFS FAILED"; exit 1 }
$env:PDFLIB_DATA = "$work\data"; $env:PDFLIB_PICK = "$work\pdfs"; $env:PDFLIB_SCRIPT = "$t\page.js"; Set-Content "$seen\answer.json" "{}"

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
