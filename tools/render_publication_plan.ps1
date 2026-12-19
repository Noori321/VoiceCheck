$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$inputFile = Join-Path $projectRoot 'output/research_plan/VoiceCheck_Publication_Research_Plan.docx'
$outputDirectory = Join-Path $projectRoot 'tmp/publication_plan_render'
New-Item -ItemType Directory -Path $outputDirectory -Force | Out-Null
$logFile = Join-Path $outputDirectory 'render.log'
'Creating Word document-rendering instance' | Set-Content -LiteralPath $logFile
$renderApp = $null
$renderDoc = $null
$initialDocuments = -1
try {
    $renderApp = New-Object -ComObject Word.Application
    'Word instance created' | Add-Content -LiteralPath $logFile
    $initialDocuments = $renderApp.Documents.Count
    $renderDoc = $renderApp.Documents.Open($inputFile, $false, $true, $false)
    'Read-only document opened' | Add-Content -LiteralPath $logFile
    $pdfOutput = Join-Path $outputDirectory 'VoiceCheck_Publication_Research_Plan.pdf'
    $renderDoc.ExportAsFixedFormat($pdfOutput, 17)
    'PDF exported' | Add-Content -LiteralPath $logFile
    Write-Output $pdfOutput
}
finally {
    if ($null -ne $renderDoc) { $renderDoc.Close(0) }
    if ($null -ne $renderApp -and $initialDocuments -eq 0 -and $renderApp.Documents.Count -eq 0) { $renderApp.Quit() }
}
