param([string]$DocumentName = '*.docx')
$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path -Parent $PSScriptRoot
$renderFolder = Join-Path $taskRoot 'tmp/final_documents_render'
New-Item -ItemType Directory -Path $renderFolder -Force | Out-Null
$renderLog = Join-Path $renderFolder 'render.log'
'Starting final document page rendering' | Set-Content -LiteralPath $renderLog
$pageWord = $null
try {
    $pageWord = New-Object -ComObject Word.Application
    $pageWord.Visible = $false
    $pageWord.DisplayAlerts = 0
    $taskDocuments = Get-ChildItem -LiteralPath (Join-Path $taskRoot 'output/final_20261210') -Filter $DocumentName
    foreach ($taskFile in $taskDocuments) {
        $pageDocument = $null
        try {
            $pageDocument = $pageWord.Documents.Open($taskFile.FullName, $false, $true, $false)
            $pageDocument.ActiveWindow.View.Type = 3
            $pageDocument.Repaginate()
            $pageCount = $pageDocument.ComputeStatistics(2)
            $pageFolder = Join-Path $renderFolder $taskFile.BaseName
            New-Item -ItemType Directory -Path $pageFolder -Force | Out-Null
            "$($taskFile.Name): $pageCount pages" | Add-Content -LiteralPath $renderLog
            for ($pageIndex = 1; $pageIndex -le $pageCount; $pageIndex++) {
                $pageBits = $pageDocument.ActiveWindow.Panes.Item(1).Pages.Item($pageIndex).EnhMetaFileBits
                $pagePath = Join-Path $pageFolder "page_$pageIndex.emf"
                [System.IO.File]::WriteAllBytes($pagePath, [byte[]]$pageBits)
            }
        }
        finally { if ($null -ne $pageDocument) { $pageDocument.Close(0) } }
    }
    'Completed all document pages' | Add-Content -LiteralPath $renderLog
}
finally {
    if ($null -ne $pageWord -and $pageWord.Documents.Count -eq 0) { $pageWord.Quit() }
}
