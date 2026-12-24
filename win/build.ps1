# Puts the Windows version together in build\win, then makes the installer build\PDF-Library-Windows.exe.
# Needs the .NET SDK and Inno Setup. Python and the PDF tools are fetched from their makers and checked.
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot)
$out = "build\win"
if (Test-Path $out) { Remove-Item -Recurse -Force $out }
New-Item -ItemType Directory -Force $out, "build\get" | Out-Null

function Get-File($url, $sha, $to) {
  if (-not (Test-Path $to)) { Invoke-WebRequest $url -OutFile $to -UseBasicParsing }
  $have = (Get-FileHash $to -Algorithm SHA256).Hash
  if ($sha -and $have -ne $sha) { throw "$to is not what was expected: $have" }
  Write-Host "$to $have"
}
Get-File "https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip" "4ACBED6DD1C744B0376E3B1CF57CE906F9DC9E95E68824584C8099A63025A3C3" "build\get\python.zip"
Get-File "https://github.com/oschwartz10612/poppler-windows/releases/download/v26.09.0-0/Release-26.09.0-0.zip" "7A6F256A0DDF7536182246A5733331BF4677CBCC34F4663774947AD34556C8D0" "build\get\poppler.zip"

dotnet build win\PDFLibrary.csproj -c Release -o build\net --nologo -v minimal
if ($LASTEXITCODE) { throw "the program could not be built" }
Copy-Item build\net\* $out -Recurse -Exclude *.pdb, *.xml

Expand-Archive build\get\python.zip "$out\python"
Remove-Item "$out\python\*._pth"                # so that it finds the program's own files
Expand-Archive build\get\poppler.zip build\get\poppler -Force
$bin = Get-ChildItem build\get\poppler -Recurse -Filter pdftotext.exe | Select-Object -First 1
New-Item -ItemType Directory "$out\poppler" | Out-Null
Copy-Item "$($bin.DirectoryName)\*.dll" "$out\poppler"
foreach ($t in "pdftotext", "pdftohtml", "pdftoppm", "pdfinfo") { Copy-Item "$($bin.DirectoryName)\$t.exe" "$out\poppler" }

New-Item -ItemType Directory "$out\app\words" | Out-Null
Copy-Item *.py "$out\app"
Copy-Item static "$out\app" -Recurse
Copy-Item words\* "$out\app\words"
Copy-Item LICENSE, win\LICENSES.txt $out

$iscc = (Get-Command iscc -ErrorAction SilentlyContinue).Source
if (-not $iscc) { $iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" }
& $iscc /Qp win\setup.iss
if ($LASTEXITCODE) { throw "the installer could not be made" }
Get-Item build\PDF-Library-Windows.exe | ForEach-Object { "installer: {0:N0} MB" -f ($_.Length / 1MB) }
