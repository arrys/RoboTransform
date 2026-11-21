param(
    [string]$OutputDirectory = (Join-Path $PSScriptRoot '../../../../output/presentations'),
    [string]$FileName = 'rpio-toolkit-detailed'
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

function Add-Vector($Slide, [string]$Name, [string]$File, [double]$X,
    [double]$Y, [double]$Width, [double]$Height) {
    $source = Join-Path (Join-Path $assets 'vector') $File
    $svg = [xml](Get-Content -LiteralPath $source -Raw)
    $bounds = $svg.DocumentElement.GetAttribute('viewBox') -split '\s+'
    $fit = [Math]::Min($Width / [double]$bounds[2], $Height / [double]$bounds[3])
    $fittedWidth = [double]$bounds[2] * $fit
    $fittedHeight = [double]$bounds[3] * $fit
    $picture = $Slide.Shapes.AddPicture($source, 0, -1,
        ($X + ($Width - $fittedWidth) / 2) * $scale,
        ($Y + ($Height - $fittedHeight) / 2) * $scale,
        $fittedWidth * $scale, $fittedHeight * $scale)
    $picture.Name = $Name
    $picture.Shadow.Visible = 0
    $picture.AlternativeText = 'Independent transparent SVG component without shadows or inter-part links.'
    Copy-Item -LiteralPath $source -Destination (Join-Path $partsPath $File) -Force
    return $picture
}

function Add-Link($Slide, [string]$Name, $From, [int]$FromSite,
    $To, [int]$ToSite, [int]$Kind = 1, [bool]$Arrow = $true) {
    $link = $Slide.Shapes.AddConnector($Kind, 0, 0, 10, 10)
    $link.Name = $Name
    $link.Line.ForeColor.RGB = Color '#2AA8AA'
    $link.Line.Weight = 2.5 * $scale
    $link.Line.EndArrowheadStyle = $(if ($Arrow) { 2 } else { 1 })
    $link.Shadow.Visible = 0
    $link.ConnectorFormat.BeginConnect($From, $FromSite)
    $link.ConnectorFormat.EndConnect($To, $ToSite)
    $link.ZOrder(1)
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
    $concept = Add-Vector $slide 'Concept - behaviour SVG' '01-behaviour.svg' 82 212 210 255
    $design = Add-Vector $slide 'Design - architecture SVG' '02-architecture.svg' 359 212 210 255
    $code = Add-Vector $slide 'Realization - code SVG' '03-code.svg' 636 212 210 255
    $package = Add-Vector $slide 'Realization - package SVG' '04-package.svg' 744 391 91 82
    $laptop = Add-Vector $slide 'Deployment - laptop SVG' '05-laptop.svg' 953 207 116 84
    $edge = Add-Vector $slide 'Deployment - edge computer SVG' '06-edge-computer.svg' 951 305 104 73
    $board = Add-Vector $slide 'Deployment - board SVG' '07-board.svg' 947 409 115 73
    $robot = Add-Vector $slide 'Deployment - robot SVG' '08-robot.svg' 1083 277 143 133

    # The SVGs contain no inter-part links. These are attached native PowerPoint
    # connectors, so the endpoints follow their pictures when they are moved.
    Add-Link $slide 'Concept to design' $concept 4 $design 2
    Add-Link $slide 'Design to code' $design 4 $code 2
    Add-Link $slide 'Code to deployment' $code 4 $edge 2 2
    Add-Link $slide 'Laptop connection' $edge 1 $laptop 3 2 $false
    Add-Link $slide 'Board connection' $edge 3 $board 1 2 $false
    Add-Link $slide 'Robot connection' $edge 4 $robot 2 2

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
The process illustration is conceptual, not a screenshot of RoboChart, AADL,
or the toolkit. Its eight separate SVG components have transparent backgrounds
and no shadows or inter-part links. Native PowerPoint connectors join the
components and follow them when moved. The short links inside the behaviour
and architecture diagrams belong to those diagrams. All slide text is editable.
Use the Selection Pane to select components or connectors. The original
generated raster illustration is retained in the repository as a reference;
the workflow components used on this slide contain only vector paths. Their
detailed reference sheet was created with the built-in image-editing tool,
following artwork-prompt.txt, and traced using trace-assets.py. Object aspect
ratios are preserved. The original simplified redraw is superseded.
The project mascot is from rpio/assets/robosapiens_icon.png in the supplied
local RPIO reference project. The EU flag is extracted unchanged from the
provided screenshot. Funding text and website are retained from that source.
'@
    $slide.NotesPage.Shapes.Placeholders.Item(2).TextFrame.TextRange.Text = $notes
    $deck.SaveAs($slidePath, 24)
    $slide.Export($previewPath, 'PNG', 1920, 1080)
    $zipPath = Join-Path $outputPath ($FileName + '-parts.zip')
    Compress-Archive -Path (Join-Path $partsPath '*.svg') -DestinationPath $zipPath -Force
    Write-Output $slidePath
    Write-Output $previewPath
    Write-Output $zipPath
} finally {
    if ($null -ne $deck) { $deck.Close() }
    if ($existingPresentations -eq 0) { $app.Quit() }
}
