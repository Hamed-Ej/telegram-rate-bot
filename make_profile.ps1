# Draws a 512x512 terminal-themed profile picture for the rate bot.
Add-Type -AssemblyName System.Drawing

$size = 512
$out = Join-Path $PSScriptRoot 'profile.png'

$bmp = New-Object System.Drawing.Bitmap($size, $size)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
$g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAlias

function Color($hex) { [System.Drawing.ColorTranslator]::FromHtml($hex) }

# desktop background
$bgBrush = New-Object System.Drawing.Drawing2D.LinearGradientBrush(
    (New-Object System.Drawing.Rectangle(0, 0, $size, $size)),
    (Color '#101820'), (Color '#05080c'), 90)
$g.FillRectangle($bgBrush, 0, 0, $size, $size)

# terminal window (rounded)
$x = 40; $y = 64; $w = 432; $h = 384; $r = 18
$path = New-Object System.Drawing.Drawing2D.GraphicsPath
$path.AddArc($x, $y, (2 * $r), (2 * $r), 180, 90)
$path.AddArc(($x + $w - 2 * $r), $y, (2 * $r), (2 * $r), 270, 90)
$path.AddArc(($x + $w - 2 * $r), ($y + $h - 2 * $r), (2 * $r), (2 * $r), 0, 90)
$path.AddArc($x, ($y + $h - 2 * $r), (2 * $r), (2 * $r), 90, 90)
$path.CloseFigure()
$g.FillPath((New-Object System.Drawing.SolidBrush((Color '#0d1117'))), $path)
$g.DrawPath((New-Object System.Drawing.Pen((Color '#30363d'), 3)), $path)

# title bar
$titlePath = New-Object System.Drawing.Drawing2D.GraphicsPath
$titlePath.AddArc($x, $y, (2 * $r), (2 * $r), 180, 90)
$titlePath.AddArc(($x + $w - 2 * $r), $y, (2 * $r), (2 * $r), 270, 90)
$titlePath.AddLine(($x + $w), ($y + 44), $x, ($y + 44))
$titlePath.CloseFigure()
$g.FillPath((New-Object System.Drawing.SolidBrush((Color '#161b22'))), $titlePath)
$g.DrawLine((New-Object System.Drawing.Pen((Color '#30363d'), 2)), $x, ($y + 44), ($x + $w), ($y + 44))

# window buttons
$dotColors = @('#ff5f56', '#ffbd2e', '#27c93f')
for ($i = 0; $i -lt 3; $i++) {
    $dot = New-Object System.Drawing.SolidBrush((Color $dotColors[$i]))
    $g.FillEllipse($dot, ($x + 24 + $i * 28 - 7), ($y + 22 - 7), 14, 14)
}

# terminal text
$fontPrompt = New-Object System.Drawing.Font('Consolas', 26, [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
$fontLine = New-Object System.Drawing.Font('Consolas', 22, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Pixel)
$green = New-Object System.Drawing.SolidBrush((Color '#3fb950'))
$mint = New-Object System.Drawing.SolidBrush((Color '#39d353'))
$gray = New-Object System.Drawing.SolidBrush((Color '#8b949e'))
$white = New-Object System.Drawing.SolidBrush((Color '#e6edf3'))

$tx = $x + 32
$ty = $y + 82
$g.DrawString('$ rate --watch', $fontPrompt, $green, $tx, $ty)
$ty += 54
$g.DrawString('USD    289,500 T   +0.49%', $fontLine, $white, $tx, $ty)
$ty += 34
$g.DrawString('USDT   299,011 T   -0.42%', $fontLine, $mint, $tx, $ty)
$ty += 34
$g.DrawString('[d] since last: +0 / +411', $fontLine, $gray, $tx, $ty)
$ty += 56
$g.DrawString('$', $fontPrompt, $green, $tx, $ty)
$g.FillRectangle($green, ($tx + 17), ($ty + 6), 15, 26)

# faint scanlines for a CRT feel
$scan = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(10, 255, 255, 255), 1)
for ($ly = $y; $ly -lt ($y + $h); $ly += 4) {
    $g.DrawLine($scan, $x, $ly, ($x + $w), $ly)
}

$bmp.Save($out, [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose()
$bmp.Dispose()
Write-Output "saved $out"
