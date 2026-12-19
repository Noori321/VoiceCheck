$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$documentPath = Join-Path $projectRoot 'output/literature_review/VoiceCheck_Literature_Review_and_Research_Gap.docx'
$renderDirectory = Join-Path $projectRoot 'tmp/literature_render'
New-Item -ItemType Directory -Path $renderDirectory -Force | Out-Null
$pdfPath = Join-Path $renderDirectory 'VoiceCheck_Literature_Review_and_Research_Gap.pdf'
$wordApplication = $null
$reviewDocument = $null
try {
    $wordApplication = New-Object -ComObject Word.Application
    $wordApplication.Visible = $false
    $wordApplication.DisplayAlerts = 0
    $wordApplication.AutomationSecurity = 3
    $reviewDocument = $wordApplication.Documents.Open($documentPath, $false, $true, $false)
    $reviewDocument.Repaginate()
    $reviewDocument.ExportAsFixedFormat($pdfPath, 17)
    Write-Output "Rendered PDF: $pdfPath"
    Write-Output "Pages: $($reviewDocument.ComputeStatistics(2))"
}
finally {
    if ($null -ne $reviewDocument) { $reviewDocument.Close(0) }
    if ($null -ne $wordApplication) { $wordApplication.Quit() }
}
