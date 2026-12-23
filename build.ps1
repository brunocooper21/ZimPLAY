param([string]$Makensis)
$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    if (!$Makensis) {
        $tool = Get-Command makensis.exe -ErrorAction SilentlyContinue
        if ($tool) { $Makensis = $tool.Source }
        else { $Makensis = Join-Path ${env:ProgramFiles(x86)} 'NSIS\makensis.exe' }
    }
    if (!(Test-Path -LiteralPath $Makensis -PathType Leaf)) {
        throw 'Instale o NSIS e use -Makensis para informar o caminho de makensis.exe.'
    }
    $framework = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319'
    $csc = Join-Path $framework 'csc.exe'
    if (!(Test-Path -LiteralPath $csc -PathType Leaf)) { throw 'Compilador C# do .NET Framework não localizado.' }
    $refs = @('System.dll','System.Core.dll','System.Drawing.dll','System.Windows.Forms.dll','System.Web.Extensions.dll') |
        ForEach-Object { '/reference:' + (Join-Path $framework $_) }
    & $csc /nologo /codepage:65001 /optimize+ /platform:x64 /target:winexe /win32icon:InternetOffline.ico /out:SiteParaZIM.exe @refs App.cs
    if ($LASTEXITCODE -ne 0) { throw "Compilação falhou: $LASTEXITCODE" }
    & $Makensis /V3 instalador.nsi
    if ($LASTEXITCODE -ne 0) { throw "Empacotamento falhou: $LASTEXITCODE" }
} finally {
    Pop-Location
}
