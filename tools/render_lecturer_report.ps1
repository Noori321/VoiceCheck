$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path -Parent $PSScriptRoot
$renderFolder = Join-Path $taskRoot 'tmp/lecturer_report_render'
New-Item -ItemType Directory -Path $renderFolder -Force | Out-Null
$taskLog = Join-Path $renderFolder 'render.log'
$reportInput = Join-Path $taskRoot 'output/lecturer_report/VoiceCheck_Project_Report_Mesbahuddin_Noori.docx'
$reportPdf = Join-Path $renderFolder 'report.pdf'
'Starting document API renderer' | Set-Content -LiteralPath $taskLog
$reportWord = $null
$reportDocument = $null
try {
    $reportWord = New-Object -ComObject Word.Application
    $reportWord.Visible = $false
    $reportWord.DisplayAlerts = 0
    'Word API ready' | Add-Content -LiteralPath $taskLog
    $reportDocument = $reportWord.Documents.Open($reportInput, $false, $true, $false)
    'Opened report' | Add-Content -LiteralPath $taskLog
    $reportDocument.Repaginate()
    $pageTotal = $reportDocument.ComputeStatistics(2)
    "Pages: $pageTotal" | Add-Content -LiteralPath $taskLog
    $reportDocument.ExportAsFixedFormat($reportPdf, 17)
    'PDF exported' | Add-Content -LiteralPath $taskLog
    Write-Output $reportPdf
}
finally {
    if ($null -ne $reportDocument) { $reportDocument.Close(0) }
    # A dedicated API-created instance; never close documents in another instance.
    if ($null -ne $reportWord -and $reportWord.Documents.Count -eq 0) { $reportWord.Quit() }
}
