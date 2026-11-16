param(
    [string]$OutputDirectory = (Join-Path $PSScriptRoot '../../../../output/presentations')
)

$ErrorActionPreference = 'Stop'
$outputPath = [IO.Path]::GetFullPath($OutputDirectory)
New-Item -ItemType Directory -Path $outputPath -Force | Out-Null
$slidePath = Join-Path $outputPath 'rpio-toolkit.pptx'
$previewPath = Join-Path $outputPath 'rpio-toolkit.png'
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
    Add-Picture $slide 'Illustrative engineering workflow' 'workflow.png' 56 151 1168 388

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
not a screenshot of RoboChart, AADL, or the toolkit.
The project mascot is from rpio/assets/robosapiens_icon.png in the supplied
local RPIO reference project. The EU flag is extracted unchanged from the
provided screenshot. Funding text and website are retained from that source.
'@
    $slide.NotesPage.Shapes.Placeholders.Item(2).TextFrame.TextRange.Text = $notes
    $deck.SaveAs($slidePath, 24)
    $slide.Export($previewPath, 'PNG', 1920, 1080)
    Write-Output $slidePath
    Write-Output $previewPath
} finally {
    if ($null -ne $deck) { $deck.Close() }
    if ($existingPresentations -eq 0) { $app.Quit() }
}
