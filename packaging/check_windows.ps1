# Uses the built program like a person would: opens a folder of images, analyses
# all of them in one assay, and looks for the expected result of the last one.
param(
    [Parameter(Mandatory)] [string] $Program,
    [Parameter(Mandatory)] [string] $Images,
    [Parameter(Mandatory)] [string] $Assay,
    [Parameter(Mandatory)] [int] $Rows,
    [Parameter(Mandatory)] [string] $Result
)
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
$automation = [System.Windows.Automation.AutomationElement]
$everything = [System.Windows.Automation.Condition]::TrueCondition
$descendants = [System.Windows.Automation.TreeScope]::Descendants

# The program must not need an installed Python.
$path = $env:PATH
$env:PATH = "$env:SystemRoot\System32;$env:SystemRoot"
try { $process = Start-Process -FilePath $Program -ArgumentList "`"$Images`"" -PassThru }
finally { $env:PATH = $path }

function Find-Element([string] $Name, [int] $Seconds = 60) {
    $deadline = (Get-Date).AddSeconds($Seconds)
    while ((Get-Date) -lt $deadline) {
        if ($process.HasExited) { throw "The program ended with code $($process.ExitCode)." }
        $process.Refresh()
        if ($process.MainWindowHandle -ne 0) {
            try {
                $window = $automation::FromHandle($process.MainWindowHandle)
                foreach ($element in $window.FindAll($descendants, $everything)) {
                    if ($element.Current.Name -eq $Name) { return $element }
                }
            }
            catch {
                # The window changed while it was being read: read it again.
                $cause = $_.Exception.GetBaseException()
                if ($cause -isnot [System.Windows.Automation.ElementNotAvailableException]) { throw }
            }
        }
        Start-Sleep -Milliseconds 100
    }
    throw "Not found in the window: $Name"
}

function Invoke-Button([string] $Name) {
    $button = Find-Element $Name
    $pattern = $null
    foreach ($kind in [System.Windows.Automation.InvokePattern]::Pattern,
                      [System.Windows.Automation.TogglePattern]::Pattern,
                      [System.Windows.Automation.SelectionItemPattern]::Pattern) {
        if ($button.TryGetCurrentPattern($kind, [ref] $pattern)) { break }
    }
    if ($pattern -is [System.Windows.Automation.InvokePattern]) { $pattern.Invoke() }
    elseif ($pattern -is [System.Windows.Automation.TogglePattern]) { $pattern.Toggle() }
    elseif ($pattern) { $pattern.Select() }
    else { throw "Cannot press: $Name" }
}

try {
    Invoke-Button $Assay
    Invoke-Button "Analyse all"
    $unit = if ($Rows -eq 1) { "row" } else { "rows" }
    $null = Find-Element "$Assay report: $Rows $unit" 180
    $null = Find-Element $Result 30
    "$Assay`: $Rows images analysed, last result $Result"
}
finally {
    if (-not $process.HasExited) { Stop-Process -Id $process.Id }
}
