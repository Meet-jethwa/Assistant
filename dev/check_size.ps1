$stream = [System.IO.File]::OpenRead("test.png")
$reader = New-Object System.IO.BinaryReader($stream)
$header = $reader.ReadBytes(16)
$widthBytes = $reader.ReadBytes(4)
$heightBytes = $reader.ReadBytes(4)
$reader.Close()
$stream.Close()

[Array]::Reverse($widthBytes)
[Array]::Reverse($heightBytes)
$width = [System.BitConverter]::ToUInt32($widthBytes, 0)
$height = [System.BitConverter]::ToUInt32($heightBytes, 0)

Write-Host "EXACT_DIMENSIONS: ($width, $height)"
