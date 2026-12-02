# Abre el manual con Word, actualiza el índice y los números de página, y lo exporta a PDF.
# Uso (desde la raíz del repositorio): powershell -File docs/manual/exportar_pdf.ps1
$ErrorActionPreference = 'Stop'
$docx = Join-Path $PSScriptRoot 'Manual-Ventas-y-Compras-GestionaSV.docx'
$pdf = [System.IO.Path]::ChangeExtension($docx, '.pdf')

$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Open($docx)
    foreach ($toc in $doc.TablesOfContents) { $toc.Update() }
    $doc.Fields.Update() | Out-Null
    foreach ($toc in $doc.TablesOfContents) { $toc.UpdatePageNumbers() }
    $doc.Save()
    $doc.ExportAsFixedFormat($pdf, 17, $false, 0, 0, 1, 1, 0, $true, $true, 1)
    $doc.Close($false)
    Write-Output "PDF: $pdf"
}
finally {
    $word.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
}
