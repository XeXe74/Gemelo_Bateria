# Abre un .docx con Word, actualiza el índice y los campos, lo guarda y lo exporta a PDF.
# Uso: powershell -File herramientas/word_pdf.ps1 -Docx "documentos/CONOPS Gemelo digital de la batería Mario Tuset.docx"
# Con -SinPdf solo actualiza el índice y los campos del Word, sin exportar el PDF.
param([Parameter(Mandatory = $true)][string]$Docx, [switch]$SinPdf)

$ruta = (Resolve-Path $Docx).Path
$pdf = [System.IO.Path]::ChangeExtension($ruta, ".pdf")
$word = New-Object -ComObject Word.Application
$word.Visible = $false
try {
    $doc = $word.Documents.Open($ruta)
    foreach ($toc in $doc.TablesOfContents) { $toc.Update() }
    $doc.Fields.Update() | Out-Null
    $doc.Save()
    if (-not $SinPdf) {
        # PDF (17) con las propiedades del documento (título y autor), marcadores por apartado (1) y etiquetas
        # de estructura para la accesibilidad
        $doc.ExportAsFixedFormat($pdf, 17, $false, 0, 0, 1, 1, 0, $true, $true, 1, $true, $true, $false)
        Write-Output "PDF: $pdf"
    }
    $doc.Close()
    Write-Output "Word actualizado: $ruta"
}
finally {
    $word.Quit()
}
