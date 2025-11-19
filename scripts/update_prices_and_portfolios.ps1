$ErrorActionPreference = "Stop"

# Script configuration
$projectPath = "c:\Projects\Aurum X"
$pythonPath = "python"  # Assuming python is in PATH
$logPath = Join-Path $projectPath "data\scheduler_logs"

# Create required directories if they don't exist
$dataPath = Join-Path $projectPath "data"
if (!(Test-Path $dataPath)) {
    New-Item -ItemType Directory -Path $dataPath -Force | Out-Null
}

if (!(Test-Path $logPath)) {
    New-Item -ItemType Directory -Path $logPath -Force | Out-Null
}

# Helper function to run a command and log output
function Invoke-CommandWithLogging {
    param(
        [string]$Command,
        [string]$LogName
    )
    
    $timestamp = Get-Date -Format "yyyy-MM-dd_HH-mm"
    $logFile = Join-Path $logPath "$LogName`_$timestamp.log"
    
    try {
        # Change to project directory
        Set-Location $projectPath
        
        # Run command and capture output
        $output = & $pythonPath "manage.py" $Command 2>&1
        
        # Log output
        $output | Out-File $logFile -Append
        
        # Also write to console for manual runs
        Write-Host $output
        
        return $true
    }
    catch {
        $_.Exception.Message | Out-File $logFile -Append
        Write-Error $_.Exception.Message
        return $false
    }
}

# Run update tasks
$goldPriceSuccess = Invoke-CommandWithLogging -Command "update_gold_price" -LogName "gold_price"
if ($goldPriceSuccess) {
    Start-Sleep -Seconds 5  # Wait for price to be saved
    Invoke-CommandWithLogging -Command "update_portfolio_valuations" -LogName "portfolio_update"
}