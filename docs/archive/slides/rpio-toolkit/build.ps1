param(
    [string]$OutputDirectory = (Join-Path $PSScriptRoot '../../../../output/presentations'),
    [string]$FileName = 'rpio-toolkit-composable'
)

$ErrorActionPreference = 'Stop'
$outputPath = [IO.Path]::GetFullPath($OutputDirectory)
New-Item -ItemType Directory -Path $outputPath -Force | Out-Null
$slidePath = Join-Path $outputPath ($FileName + '.pptx')
$previewPath = Join-Path $outputPath ($FileName + '.png')
$partsPath = Join-Path $outputPath ($FileName + '-parts')
New-Item -ItemType Directory -Path $partsPath -Force | Out-Null
$assets = Join-Path $PSScriptRoot 'assets'
$scale = 0.75 # Slide layout is specified in pixels; PowerPoint uses points.

function Color([string]$Hex) {
    $value = $Hex.TrimStart('#')
    return [Convert]::ToInt32($value.Substring(0, 2), 16) +
        256 * [Convert]::ToInt32($value.Substring(2, 2), 16) +
        65536 * [Convert]::ToInt32($value.Substring(4, 2), 16)
}

function Add-Text($Slide, [string]$Name, [string]$Text, [double]$X, [double]$Y,
    [double]$Width, [double]$Height, [double]$Size, [string]$Color = '#12334D',
    [bool]$Bold = $false, [bool]$Center = $false) {
    $shape = $Slide.Shapes.AddTextbox(1, $X * $scale, $Y * $scale,
        $Width * $scale, $Height * $scale)
    $shape.Name = $Name
    $frame = $shape.TextFrame
    $frame.MarginLeft = 0
    $frame.MarginRight = 0
    $frame.MarginTop = 0
    $frame.MarginBottom = 0
    $frame.WordWrap = -1
    $frame.AutoSize = 0
    $frame.TextRange.Text = $Text
    $frame.TextRange.Font.Name = 'Aptos'
    $frame.TextRange.Font.Size = $Size * $scale
    $frame.TextRange.Font.Color.RGB = Color $Color
    $frame.TextRange.Font.Bold = $(if ($Bold) { -1 } else { 0 })
    $frame.TextRange.ParagraphFormat.Alignment = $(if ($Center) { 2 } else { 1 })
    $frame.TextRange.LanguageID = 1033
}

function Add-Picture($Slide, [string]$Name, [string]$File, [double]$X,
    [double]$Y, [double]$Width, [double]$Height) {
    $picture = $Slide.Shapes.AddPicture((Join-Path $assets $File), 0, -1,
        $X * $scale, $Y * $scale, $Width * $scale, $Height * $scale)
    $picture.Name = $Name
}

function Add-Workflow-Part($Slide, [string]$Name, [double]$Left, [double]$Right) {
    # Crop the picture in PowerPoint, preserving the original pixels and the
    # complete source image behind each editable crop. No artwork is redrawn.
    $sourceWidth = 2172.0
    $fullWidth = 1168 * $scale
    $fullHeight = 388 * $scale
    $picture = $Slide.Shapes.AddPicture((Join-Path $assets 'workflow.png'), 0, -1,
        56 * $scale, 151 * $scale, $fullWidth, $fullHeight)
    $picture.Name = $Name
    $crop = $picture.PictureFormat.Crop
    $crop.PictureWidth = $fullWidth
    $crop.PictureHeight = $fullHeight
    $crop.ShapeWidth = ($Right - $Left) / $sourceWidth * $fullWidth
    $crop.ShapeHeight = $fullHeight
    $crop.ShapeLeft = (56 + $Left / $sourceWidth * 1168) * $scale
    $crop.ShapeTop = 151 * $scale
    $crop.PictureOffsetX = ($sourceWidth / 2 - ($Left + $Right) / 2) / $sourceWidth * $fullWidth
    $crop.PictureOffsetY = 0
    $picture.AlternativeText = 'Independent cropped piece of the original workflow illustration. Use Picture Format > Crop to adjust it.'
    # Export reusable pictures as well as keeping every crop editable in the slide.
    $partFile = Join-Path $partsPath ($Name + '.png')
    # Scale relative to the slide so loose exports retain the source resolution.
    $picture.Export($partFile, 2, 2380, 1339, 1)
}

$app = New-Object -ComObject PowerPoint.Application
$existingPresentations = $app.Presentations.Count
$deck = $null
try {
    $deck = $app.Presentations.Add(0)
    $deck.PageSetup.SlideWidth = 1280 * $scale
    $deck.PageSetup.SlideHeight = 720 * $scale
    $slide = $deck.Slides.Add(1, 12)
    $slide.FollowMasterBackground = 0
    $slide.Background.Fill.Solid()
    $slide.Background.Fill.ForeColor.RGB = Color '#FFFFFF'

    Add-Text $slide 'Title' 'robosapiensIO toolkit' 64 36 1000 62 48 '#12334D' $true
    Add-Text $slide 'Subtitle' 'From RoboChart models to distributed deployment' 66 106 1060 45 27 '#4A6172'
    Add-Picture $slide 'Project mascot' 'robosapiens.png' 1164 32 60 92
    $workflowParts = @(
        @{ Name = '01-concept'; Left = 0; Right = 445 },
        @{ Name = '02-concept-to-design'; Left = 445; Right = 560 },
        @{ Name = '03-design'; Left = 560; Right = 970 },
        @{ Name = '04-design-to-realization'; Left = 970; Right = 1070 },
        @{ Name = '05-realization'; Left = 1070; Right = 1470 },
        @{ Name = '06-realization-to-deployment'; Left = 1470; Right = 1560 },
        @{ Name = '07-deployment'; Left = 1560; Right = 2172 }
    )
    foreach ($part in $workflowParts) {
        Add-Workflow-Part $slide $part.Name $part.Left $part.Right
    }

    $stages = @(
        @{ X = 64; W = 240; Title = 'Concept'; Detail = 'RoboChart models'; Note = 'MAPLE-K behaviour' },
        @{ X = 341; W = 240; Title = 'Design'; Detail = 'AADL architecture'; Note = 'Software and hardware' },
        @{ X = 618; W = 240; Title = 'Realization'; Detail = 'Generated code'; Note = "Component skeletons`nand deployment packages" },
        @{ X = 930; W = 260; Title = 'Deployment'; Detail = 'Distributed execution'; Note = "Components across`ncomputing nodes" }
    )
    foreach ($stage in $stages) {
        Add-Text $slide ($stage.Title + ' heading') $stage.Title $stage.X 488 $stage.W 36 28 '#087F8C' $true $true
        Add-Text $slide ($stage.Title + ' detail') $stage.Detail $stage.X 528 $stage.W 32 24 '#12334D' $true $true
        Add-Text $slide ($stage.Title + ' description') $stage.Note $stage.X 566 $stage.W 52 21 '#4A6172' $false $true
    }

    Add-Text $slide 'Key message' 'Support for trustworthy self-adaptive systems on RAP' 64 631 1152 36 27 '#12334D' $true $true
    Add-Picture $slide 'European Union flag' 'eu-flag.png' 64 678 49 32
    Add-Text $slide 'Funding' "HORIZON EUROPE  |  Grant agreement 101138307`nRoboSAPIENS" 128 677 660 36 14 '#4A6172'
    Add-Text $slide 'Project website' 'www.robosapiens-eu.tech' 966 686 260 24 17 '#4A6172'

    $notes = @'
Source: user-provided slide screenshot, AIR_Screenshot_2026-11-16_11-18-05.png.
The content retains the original concept-to-design-to-code workflow, component
skeleton generation, deployment package generation, distributed deployment,
and use of the RoboSAPIENS Adaptive Platform (RAP).
The process illustration was generated for this slide; it is conceptual,
not a screenshot of RoboChart, AADL, or the toolkit. It is preserved as seven
independent picture crops: four stages and three links. All slide text remains
editable. Use the Selection Pane to select each named picture. Use Picture
Format > Crop, recolour, or replace picture to adjust a part. The artwork
inside each crop is raster, rather than editable vector paths.
The project mascot is from rpio/assets/robosapiens_icon.png in the supplied
local RPIO reference project. The EU flag is extracted unchanged from the
provided screenshot. Funding text and website are retained from that source.
'@
    $slide.NotesPage.Shapes.Placeholders.Item(2).TextFrame.TextRange.Text = $notes
    $deck.SaveAs($slidePath, 24)
    $slide.Export($previewPath, 'PNG', 1920, 1080)
    $zipPath = Join-Path $outputPath ($FileName + '-parts.zip')
    Compress-Archive -Path (Join-Path $partsPath '*.png') -DestinationPath $zipPath -Force
    Write-Output $slidePath
    Write-Output $previewPath
    Write-Output $zipPath
} finally {
    if ($null -ne $deck) { $deck.Close() }
    if ($existingPresentations -eq 0) { $app.Quit() }
}
