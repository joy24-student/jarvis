# ======================================================================
#  JARVIS MARK XXXIX - Automated Windows Installer Engine
# ======================================================================
#  1. Checks Python installation (downloads Python 3.12 if missing)
#  2. Installs pip and all dependencies from requirements.txt
#  3. Configures Playwright browser binaries
#  4. Creates Desktop & Start Menu shortcuts
#  5. Launches JARVIS initialisation setup popup
# ======================================================================

$ErrorActionPreference = "Stop"

function Write-Header ($text) {
    Write-Host "`n[JARVIS Installer] $text" -ForegroundColor Cyan
}

function Write-Success ($text) {
    Write-Host "[OK] $text" -ForegroundColor Green
}

function Write-Warn ($text) {
    Write-Host "[WARN] $text" -ForegroundColor Yellow
}

function Write-Err ($text) {
    Write-Host "[ERROR] $text" -ForegroundColor Red
}

$InstallDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
Set-Location $InstallDir

Write-Header "Checking System Architecture & Python Installation..."

# Step 1: Detect Python
$PythonExe = $null

try {
    $pythonVer = & python --version 2>&1
    if ($pythonVer -like "*Python 3.*") {
        $PythonExe = "python"
        Write-Success "Found system Python: $pythonVer"
    }
} catch {
    Write-Warn "Python is not found in system PATH."
}

if (-not $PythonExe) {
    try {
        $pyLauncher = & py -3 --version 2>&1
        if ($pyLauncher -like "*Python 3.*") {
            $PythonExe = "py -3"
            Write-Success "Found Python Launcher: $pyLauncher"
        }
    } catch {}
}

# If Python is completely missing, download & install Python 3.12 silently
if (-not $PythonExe) {
    Write-Warn "Python 3 is NOT installed on this machine."
    Write-Header "Downloading Python 3.12.2 (64-bit) from official Python repository..."
    
    $pythonUrl = "https://www.python.org/ftp/python/3.12.2/python-3.12.2-amd64.exe"
    $installerPath = Join-Path $env:TEMP "python-3.12.2-amd64.exe"
    
    try {
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        Invoke-WebRequest -Uri $pythonUrl -OutFile $installerPath -UseBasicParsing
        Write-Success "Downloaded Python 3.12 installer to: $installerPath"
    } catch {
        Write-Err "Failed to download Python 3.12 automatically: $_"
        exit 1
    }

    Write-Header "Installing Python 3.12.2 silently (adding to PATH)..."
    $installArgs = "/quiet InstallAllUsers=1 PrependPath=1 Include_pip=1 Include_test=0"
    $process = Start-Process -FilePath $installerPath -ArgumentList $installArgs -Wait -PassThru

    if ($process.ExitCode -eq 0) {
        Write-Success "Python 3.12 installed successfully!"
        # Refresh environment PATH for current PowerShell process
        $env:Path = [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path","User")
        $PythonExe = "python"
    } else {
        Write-Err "Python installation exited with code: $($process.ExitCode)"
        exit 1
    }
}

# Step 2: Install/Upgrade pip and requirements.txt
Write-Header "Installing Application Dependencies from requirements.txt..."

$reqPath = Join-Path $InstallDir "requirements.txt"
if (Test-Path $reqPath) {
    Write-Host "Running pip install..." -ForegroundColor Gray
    & $PythonExe -m pip install --upgrade pip 2>&1 | Out-Null
    & $PythonExe -m pip install -r $reqPath
    if ($LASTEXITCODE -eq 0) {
        Write-Success "All requirements installed successfully!"
    } else {
        Write-Warn "Some dependencies had warnings, continuing setup..."
    }
} else {
    Write-Warn "requirements.txt not found in install directory."
}

# Step 3: Install Playwright Browsers
Write-Header "Installing Playwright Browser Binaries..."
try {
    & $PythonExe -m playwright install chromium
    Write-Success "Playwright Chromium installed!"
} catch {
    Write-Warn "Playwright browser install notice: $_"
}

# Step 4: Create Desktop & Start Menu Shortcuts
Write-Header "Creating Desktop & Start Menu Shortcuts..."
try {
    $WshShell = New-Object -ComObject WScript.Shell
    
    # Desktop Shortcut
    $DesktopPath = [System.Environment]::GetFolderPath([System.Environment+SpecialFolder]::Desktop)
    $ShortcutPath = Join-Path $DesktopPath "JARVIS AI Assistant.lnk"
    $Shortcut = $WshShell.CreateShortcut($ShortcutPath)
    $Shortcut.TargetPath = "$InstallDir\install.bat"
    $Shortcut.WorkingDirectory = $InstallDir
    $Shortcut.IconLocation = "$InstallDir\config\jarvis_icon.ico"
    $Shortcut.Description = "J.A.R.V.I.S. Autonomous AI Assistant - MARK XXXIX"
    $Shortcut.Save()
    Write-Success "Desktop shortcut created: $ShortcutPath"

    # Start Menu Shortcut
    $StartMenuPath = [System.Environment]::GetFolderPath([System.Environment+SpecialFolder]::StartMenu)
    $StartShortcutPath = Join-Path $StartMenuPath "JARVIS AI Assistant.lnk"
    $StartShortcut = $WshShell.CreateShortcut($StartShortcutPath)
    $StartShortcut.TargetPath = "$InstallDir\install.bat"
    $StartShortcut.WorkingDirectory = $InstallDir
    $StartShortcut.IconLocation = "$InstallDir\config\jarvis_icon.ico"
    $StartShortcut.Description = "J.A.R.V.I.S. Autonomous AI Assistant - MARK XXXIX"
    $StartShortcut.Save()
    Write-Success "Start Menu shortcut created: $StartShortcutPath"
} catch {
    Write-Warn "Could not create desktop shortcut: $_"
}

# Step 5: Launch JARVIS Application
Write-Header "Launching JARVIS System Setup..."
Start-Process -FilePath $PythonExe -ArgumentList "main.py" -WorkingDirectory $InstallDir
Write-Success "JARVIS MARK XXXIX is online and ready!"
