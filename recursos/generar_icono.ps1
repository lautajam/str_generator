# Genera icono.ico (y icono.png) junto a este script. Uso: powershell -File generar_icono.ps1
Add-Type -AssemblyName System.Drawing
$salida = $PSScriptRoot

function Nuevo-Redondeado($x, $y, $w, $h, $r) {
    $p = New-Object System.Drawing.Drawing2D.GraphicsPath
    $d = $r * 2
    $p.AddArc($x, $y, $d, $d, 180, 90)
    $p.AddArc($x + $w - $d, $y, $d, $d, 270, 90)
    $p.AddArc($x + $w - $d, $y + $h - $d, $d, $d, 0, 90)
    $p.AddArc($x, $y + $h - $d, $d, $d, 90, 90)
    $p.CloseFigure()
    return $p
}

# Dibuja el icono sobre un lienzo de 256x256 escalado a $tam.
function Dibujar($tam) {
    $bmp = New-Object System.Drawing.Bitmap $tam, $tam, ([System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode = 'AntiAlias'
    $g.Clear([System.Drawing.Color]::Transparent)
    $g.ScaleTransform($tam / 256.0, $tam / 256.0)

    $azul1 = [System.Drawing.ColorTranslator]::FromHtml('#4f9bff')
    $azul2 = [System.Drawing.ColorTranslator]::FromHtml('#1d4ed8')
    $grad = New-Object System.Drawing.Drawing2D.LinearGradientBrush ([System.Drawing.Point]::new(0, 0)), ([System.Drawing.Point]::new(256, 256)), $azul1, $azul2
    $g.FillPath($grad, (Nuevo-Redondeado 8 8 240 240 52))

    # Onda de audio (arriba)
    $blanco = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::White)
    $alturas = 36, 64, 100, 124, 100, 64, 36
    for ($i = 0; $i -lt $alturas.Count; $i++) {
        $h = $alturas[$i]
        $g.FillPath($blanco, (Nuevo-Redondeado (35 + $i * 28) (92 - $h / 2) 18 $h 9))
    }

    # Dos lineas de subtitulo (abajo)
    $suave = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(205, 255, 255, 255))
    $g.FillPath($blanco, (Nuevo-Redondeado 48 170 160 22 11))
    $g.FillPath($suave, (Nuevo-Redondeado 80 202 96 22 11))

    $g.Dispose()
    return $bmp
}

$tamanos = 16, 24, 32, 48, 64, 128, 256
$pngs = foreach ($t in $tamanos) {
    $ms = New-Object System.IO.MemoryStream
    (Dibujar $t).Save($ms, [System.Drawing.Imaging.ImageFormat]::Png)
    , $ms.ToArray()
}
(Dibujar 256).Save((Join-Path $salida 'icono.png'), [System.Drawing.Imaging.ImageFormat]::Png)

# Contenedor ICO con PNG dentro (compatible con Windows Vista o posterior)
$fs = [System.IO.File]::Create((Join-Path $salida 'icono.ico'))
$w = New-Object System.IO.BinaryWriter $fs
$w.Write([uint16]0); $w.Write([uint16]1); $w.Write([uint16]$tamanos.Count)
$offset = 6 + 16 * $tamanos.Count
for ($i = 0; $i -lt $tamanos.Count; $i++) {
    $lado = if ($tamanos[$i] -ge 256) { 0 } else { $tamanos[$i] }
    $w.Write([byte]$lado); $w.Write([byte]$lado)
    $w.Write([byte]0); $w.Write([byte]0)
    $w.Write([uint16]1); $w.Write([uint16]32)
    $w.Write([uint32]$pngs[$i].Length); $w.Write([uint32]$offset)
    $offset += $pngs[$i].Length
}
foreach ($dato in $pngs) { $w.Write([byte[]]$dato) }
$w.Close()
"icono.ico: {0} bytes, {1} tamanos" -f (Get-Item (Join-Path $salida 'icono.ico')).Length, $tamanos.Count
