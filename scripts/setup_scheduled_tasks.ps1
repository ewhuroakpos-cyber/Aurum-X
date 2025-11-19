# Create scheduled tasks for gold price updates and portfolio valuations
$ErrorActionPreference = "Stop"

# Configuration
$projectPath = "c:\Projects\Aurum X"
$scriptPath = Join-Path $projectPath "scripts\update_prices_and_portfolios.ps1"

# Task names
$priceTaskName = "AurumX_Update_Gold_Price"
$portfolioTaskName = "AurumX_Update_Portfolios"

Write-Host "Setting up scheduled tasks for AurumX price updates..."

# Create the price update task (runs every hour)
$action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$scriptPath`""
$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Hours 1)
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -DontStopOnIdleEnd -RestartInterval (New-TimeSpan -Minutes 1) -RestartCount 3

# Register the tasks
Write-Host "Creating scheduled task: $priceTaskName"
Register-ScheduledTask -TaskName $priceTaskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force

Write-Host "Tasks created successfully!"
Write-Host @"

Scheduled Tasks Created:
1. $priceTaskName
   - Runs every hour
   - Updates gold price and portfolio valuations
   - Logs stored in $projectPath\data\scheduler_logs

To view logs:
- Check $projectPath\data\scheduler_logs\*.log files

To manage tasks:
1. Open Task Scheduler (taskschd.msc)
2. Navigate to Task Scheduler Library
3. Find tasks starting with 'AurumX_'

To run manually:
- Right-click task and select 'Run'
- Or run the script directly: $scriptPath
"@