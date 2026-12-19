$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path -Parent $PSScriptRoot
$renderFolder = Join-Path $taskRoot 'tmp/lecturer_page_images'
New-Item -ItemType Directory -Path $renderFolder -Force | Out-Null
$taskLog = Join-Path $renderFolder 'render.log'
$reportInput = Join-Path $taskRoot 'output/lecturer_report/VoiceCheck_Project_Report_Mesbahuddin_Noori.docx'
'Starting page renderer' | Set-Content -LiteralPath $taskLog
$pageWord = $null
$pageDocument = $null
try {
    $pageWord = New-Object -ComObject Word.Application
    $pageWord.Visible = $false
    $pageWord.DisplayAlerts = 0
    $pageDocument = $pageWord.Documents.Open($reportInput, $false, $true, $false)
    $pageDocument.ActiveWindow.View.Type = 3
    $pageDocument.Repaginate()
    $count = $pageDocument.ComputeStatistics(2)
    "Pages: $count" | Add-Content -LiteralPath $taskLog
    for ($pageIndex = 1; $pageIndex -le $count; $pageIndex++) {
        $pageBits = $pageDocument.ActiveWindow.Panes.Item(1).Pages.Item($pageIndex).EnhMetaFileBits
        $pagePath = Join-Path $renderFolder "page_$pageIndex.emf"
        [System.IO.File]::WriteAllBytes($pagePath, [byte[]]$pageBits)
        "Saved $pagePath" | Add-Content -LiteralPath $taskLog
    }
}
finally {
    if ($null -ne $pageDocument) { $pageDocument.Close(0) }
    if ($null -ne $pageWord -and $pageWord.Documents.Count -eq 0) { $pageWord.Quit() }
}
