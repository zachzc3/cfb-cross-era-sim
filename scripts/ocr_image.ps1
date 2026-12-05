param([string]$Path, [string]$Out)
# Windows' built-in OCR (Windows.Media.Ocr); writes one line per recognized text line with its bounding box
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($op, [Type]$t) { $task = $asTask.MakeGenericMethod($t).Invoke($null, @($op)); $task.Wait() | Out-Null; $task.Result }
$file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($Path)) ([Windows.Storage.StorageFile])
$stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$dec = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bmp = Await ($dec.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$eng = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if ($bmp.PixelHeight -gt [Windows.Media.Ocr.OcrEngine]::MaxImageDimension -or $bmp.PixelWidth -gt [Windows.Media.Ocr.OcrEngine]::MaxImageDimension) { Write-Output "TOO BIG $($bmp.PixelWidth)x$($bmp.PixelHeight) max $([Windows.Media.Ocr.OcrEngine]::MaxImageDimension)" }
$res = Await ($eng.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
$lines = foreach ($l in $res.Lines) { foreach ($w in $l.Words) { $r = $w.BoundingRect; "$([int]$r.Y)`t$([int]$r.X)`t$([int]$r.Height)`t$($w.Text)" } }
$lines | Out-File -FilePath $Out -Encoding utf8
"$($res.Lines.Count) lines; image $($bmp.PixelWidth)x$($bmp.PixelHeight)"
