param(
    [Parameter(Mandatory=$true)][string]$InputDirectory,
    [Parameter(Mandatory=$true)][string]$OutputDirectory,
    [Parameter(Mandatory=$true)][string]$PlanPath
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing

function Read-Pixels32([System.Drawing.Bitmap]$Bitmap) {
    $region = [System.Drawing.Rectangle]::new(0, 0, $Bitmap.Width, $Bitmap.Height)
    $locked = $Bitmap.LockBits($region, [System.Drawing.Imaging.ImageLockMode]::ReadOnly,
        [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    try {
        $pixels = [byte[]]::new($Bitmap.Width * $Bitmap.Height * 4)
        for ($y = 0; $y -lt $Bitmap.Height; $y++) {
            $row = [IntPtr]::Add($locked.Scan0, $y * $locked.Stride)
            [System.Runtime.InteropServices.Marshal]::Copy($row, $pixels, $y * $Bitmap.Width * 4, $Bitmap.Width * 4)
        }
        return ,$pixels
    } finally { $Bitmap.UnlockBits($locked) }
}

function Buffer-Hash([byte[]]$Bytes) {
    return [Convert]::ToHexString([System.Security.Cryptography.SHA256]::HashData($Bytes)).ToLowerInvariant()
}

$inputRoot = (Get-Item -LiteralPath $InputDirectory -ErrorAction Stop).FullName
$outputRoot = [System.IO.Path]::GetFullPath($OutputDirectory)
if (Test-Path -LiteralPath $outputRoot) { throw 'Use a new output directory' }
New-Item -ItemType Directory -Path $outputRoot | Out-Null
$plan = Get-Content -LiteralPath $PlanPath -Raw -Encoding utf8 | ConvertFrom-Json
$reports = @()
foreach ($entry in $plan.images) {
    $sourcePath = [System.IO.Path]::GetFullPath((Join-Path $inputRoot $entry.source))
    $destination = [System.IO.Path]::GetFullPath((Join-Path $outputRoot $entry.output))
    if (-not $sourcePath.StartsWith($inputRoot + '\', [StringComparison]::OrdinalIgnoreCase)) { throw 'Source outside input directory' }
    if (-not $destination.StartsWith($outputRoot + '\', [StringComparison]::OrdinalIgnoreCase)) { throw 'Output outside destination directory' }
    $sourceHash = (Get-FileHash -LiteralPath $sourcePath -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($sourceHash -ne $entry.source_sha256) { throw ('Unexpected original image: ' + $entry.source) }
    $source = [System.Drawing.Bitmap]::new($sourcePath)
    try {
        if ($source.Width -ne $entry.width -or $source.Height -ne $entry.height) { throw 'Unexpected image dimensions' }
        if (@($entry.rectangles).Count -eq 0) {
            Copy-Item -LiteralPath $sourcePath -Destination $destination -ErrorAction Stop
            $reports += [pscustomobject]@{
                source=$entry.source;output=$entry.output;source_sha256=$sourceHash;
                output_sha256=$sourceHash;width=$source.Width;height=$source.Height;
                action='reviewed_no_identifying_fields_visible';rectangles=@();
                pixel_preservation='byte_identical';generative_editing_used=$false
            }
            continue
        }
        $before = Read-Pixels32 $source
        $expected = [byte[]]$before.Clone()
        foreach ($box in $entry.rectangles) {
            $x=[int]$box[0];$y=[int]$box[1];$width=[int]$box[2];$height=[int]$box[3]
            if ($x -lt 0 -or $y -lt 0 -or $width -le 0 -or $height -le 0 -or
                $x+$width -gt $source.Width -or $y+$height -gt $source.Height) { throw 'Invalid rectangle' }
            $blackRow = [byte[]]::new($width * 4)
            for ($i=3; $i -lt $blackRow.Length; $i+=4) { $blackRow[$i]=255 }
            for ($row=$y; $row -lt $y+$height; $row++) {
                [Buffer]::BlockCopy($blackRow,0,$expected,($row*$source.Width+$x)*4,$blackRow.Length)
            }
        }
        # Fresh bitmap: source EXIF, text chunks and embedded thumbnails are not copied.
        $output = [System.Drawing.Bitmap]::new($source.Width,$source.Height,
            [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
        try {
            $region=[System.Drawing.Rectangle]::new(0,0,$output.Width,$output.Height)
            $locked=$output.LockBits($region,[System.Drawing.Imaging.ImageLockMode]::WriteOnly,
                [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
            try {
                for ($row=0; $row -lt $output.Height; $row++) {
                    $address=[IntPtr]::Add($locked.Scan0,$row*$locked.Stride)
                    [System.Runtime.InteropServices.Marshal]::Copy($expected,$row*$output.Width*4,$address,$output.Width*4)
                }
            } finally { $output.UnlockBits($locked) }
            $output.Save($destination,[System.Drawing.Imaging.ImageFormat]::Png)
        } finally { $output.Dispose() }
        $saved=[System.Drawing.Bitmap]::new($destination)
        try { $after=Read-Pixels32 $saved } finally { $saved.Dispose() }
        if ((Buffer-Hash $after) -ne (Buffer-Hash $expected)) { throw 'Saved PNG differs from the intended opaque mask' }
        $beforeOutside=[byte[]]$before.Clone();$afterOutside=[byte[]]$after.Clone()
        foreach ($box in $entry.rectangles) {
            $x=[int]$box[0];$y=[int]$box[1];$width=[int]$box[2];$height=[int]$box[3]
            for ($row=$y; $row -lt $y+$height; $row++) {
                $offset=($row*$source.Width+$x)*4
                [Array]::Clear($beforeOutside,$offset,$width*4)
                [Array]::Clear($afterOutside,$offset,$width*4)
            }
        }
        if ((Buffer-Hash $beforeOutside) -ne (Buffer-Hash $afterOutside)) { throw 'Pixels outside the redaction changed' }
        $reports += [pscustomobject]@{
            source=$entry.source;output=$entry.output;source_sha256=$sourceHash;
            output_sha256=(Get-FileHash -LiteralPath $destination -Algorithm SHA256).Hash.ToLowerInvariant();
            width=$source.Width;height=$source.Height;action='opaque_identity_field_redaction';
            rectangles=$entry.rectangles;rectangle_format='x,y,width,height';
            hidden_fields=@('computer_name','full_computer_name','computer_description','workgroup');
            outside_rectangle_pixels_identical=$true;opaque_black_masks_verified=$true;
            original_image_metadata_copied=$false;generative_editing_used=$false
        }
    } finally { $source.Dispose() }
}
$report = [pscustomobject]@{method='Deterministic BGRA pixel replacement and lossless PNG; original metadata omitted';images=$reports}
$report | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath (Join-Path $outputRoot 'REDACTION-REPORT.json') -Encoding utf8
$report | ConvertTo-Json -Depth 10
