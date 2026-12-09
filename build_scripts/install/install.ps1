Param(
    # A plain switch, not -Confirm:$false, so "powershell.exe -File" callers can set it.
    [switch]$NoConfirm = $false,
    [switch]$Local = $false,
    [switch]$NoShortcuts = $false,
    [string]$ExePathOutFile = ""
)

$ErrorActionPreference = "Stop"

Write-Host "--- PiKaraoke Happy Windows Installer ---" -ForegroundColor Cyan

function Resolve-PikaraokeExe {
    # uv's bin dir first, so an unrelated pip install earlier on PATH does not win.
    $uvBinDir = ""
    try { $uvBinDir = (uv tool dir --bin 2>$null | Out-String).Trim() } catch { }
    $candidates = @(
        $(if ($uvBinDir) { Join-Path $uvBinDir "pikaraoke.exe" }),
        (Get-Command pikaraoke -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source),
        (Join-Path $env:LOCALAPPDATA "uv\bin\pikaraoke.exe"),
        (Join-Path $HOME ".local\bin\pikaraoke.exe") # uv also uses this on some setups
    )
    foreach ($p in $candidates) { if ($p -and (Test-Path $p)) { return $p } }
    return ""
}

# 1. Check for Winget
if (!(Get-Command winget -ErrorAction SilentlyContinue)) {
    Write-Error "Winget not found. Please ensure you are on a modern version of Windows 10 or 11."
    exit 1
}

# Determine packages to install
$installList = @("pikaraoke (via uv)")
$skipDeno = $false
if (Get-Command node -ErrorAction SilentlyContinue) {
    Write-Host "Node.js detected. Skipping Deno installation."
    $skipDeno = $true
}

if (!(Get-Command ffmpeg -ErrorAction SilentlyContinue)) { $installList += "ffmpeg" }
if (!$skipDeno -and !(Get-Command deno -ErrorAction SilentlyContinue)) { $installList += "deno" }

Write-Host "The following packages will be installed/updated: $($installList -join ', ')"
if (!$NoConfirm) {
    $confirmation = Read-Host "Do you want to proceed? (y/n)"
    if ($confirmation -notmatch "^[Yy]$") {
        Write-Host "Installation cancelled."
        exit 1
    }
}

# 2. Install Dependencies via Winget
Write-Host "Installing Winget dependencies..." -ForegroundColor Yellow

# Install Visual C++ Redistributable (Required for gevent/greenlet)
Write-Host "Checking Visual C++ Redistributable..."
winget list -e --id "Microsoft.VCRedist.2015+.x64" --accept-source-agreements
if ($LASTEXITCODE -ne 0) {
    Write-Host "Installing Visual C++ Redistributable (x64)..."
    winget install --id "Microsoft.VCRedist.2015+.x64" -e --silent --accept-source-agreements --accept-package-agreements
} else {
    Write-Host "Visual C++ Redistributable is already installed."
}

# Install FFmpeg
if (!(Get-Command ffmpeg -ErrorAction SilentlyContinue)) {
    Write-Host "Installing ffmpeg..."
    winget install --id=Gyan.FFmpeg -e --silent --accept-source-agreements --accept-package-agreements
    if ($LASTEXITCODE -ne 0) { throw "Failed to install ffmpeg via winget" }
} else {
    Write-Host "ffmpeg is already installed."
}

# 3. Install Deno
if (!$skipDeno) {
    if (!(Get-Command deno -ErrorAction SilentlyContinue)) {
        Write-Host "Installing deno..."
        winget install --id=DenoLand.Deno -e --silent --accept-source-agreements --accept-package-agreements
        if ($LASTEXITCODE -ne 0) { throw "Failed to install deno via winget" }
    } else {
        Write-Host "deno is already installed."
    }
}

# 4. Install/Configure uv
if (!(Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host "Installing uv..."
    # Attempt to install uv via irm
    powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
    if ($LASTEXITCODE -ne 0) { throw "Failed to install uv" }

    # Reload Path for the current session
    $env:Path = [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path","User")
}
# 5. Install/Upgrade dependencies via uv
Write-Host "Checking for existing uv installations..." -ForegroundColor Yellow
$uvPackages = ""
$uvPackages = uv tool list | Out-String

# 6. Install this fork from GitHub. The executable remains named pikaraoke.
$wasInstalled = $uvPackages -match "(?m)^pikaraoke-happy\s"
$packageSource = "git+https://github.com/youngNW/pikaraoke-happy.git"
if ($wasInstalled) {
    Write-Host "Updating PiKaraoke Happy from GitHub via uv..." -ForegroundColor Yellow
    if ($Local) {
        uv tool install --force .
    } else {
        uv tool install --force --from $packageSource pikaraoke-happy
    }
} else {
    Write-Host "Installing PiKaraoke Happy from GitHub via uv..." -ForegroundColor Yellow
    if ($Local) {
        uv tool install .
    } else {
        uv tool install --from $packageSource pikaraoke-happy
    }
}
if ($LASTEXITCODE -ne 0) { throw "Failed to install/upgrade pikaraoke via uv tool" }

# 7. Locate the installed executable
$pikaraokeExe = Resolve-PikaraokeExe
if (!$pikaraokeExe) {
    Write-Host "Could not find pikaraoke.exe after installation." -ForegroundColor Red
}
if ($ExePathOutFile -and $pikaraokeExe) {
    # ANSI: Inno Setup's LoadStringFromFile reads it that way.
    Set-Content -Path $ExePathOutFile -Value $pikaraokeExe -Encoding Default -NoNewline
}

# 8. Create Desktop Shortcuts
if ($NoShortcuts) {
    Write-Host "Skipping desktop shortcuts (-NoShortcuts)." -ForegroundColor Yellow
} else {
    Write-Host "Creating Desktop Shortcuts..." -ForegroundColor Yellow
    try {
        $desktopPath = [System.Environment]::GetFolderPath("Desktop")
        if ([string]::IsNullOrWhiteSpace($desktopPath)) { throw "Could not resolve Desktop path" }

        if ($pikaraokeExe) {
            $WScriptShell = New-Object -ComObject WScript.Shell

            # Download Icon from GitHub once if needed
            $iconPath = Join-Path ([System.IO.Path]::GetDirectoryName($pikaraokeExe)) "logo.ico"
            $iconFound = $false
            try {
                $iconUrl = "https://raw.githubusercontent.com/youngNW/pikaraoke-happy/refs/heads/master/pikaraoke/static/icons/logo.ico"
                if (!(Test-Path $iconPath)) {
                    Invoke-WebRequest -Uri $iconUrl -OutFile $iconPath -ErrorAction Stop
                }
                if (Test-Path $iconPath) { $iconFound = $true }
            } catch {
                Write-Host "Could not download icon from GitHub." -ForegroundColor Cyan
            }

            # Create multiple shortcuts
            $shortcutConfigs = @(
                @{ Name = "PiKaraoke"; Args = "" },
                @{ Name = "PiKaraoke (headless)"; Args = "--headless" }
            )

            foreach ($config in $shortcutConfigs) {
                $sName = $config.Name
                $shortcutPath = Join-Path $desktopPath "$sName.lnk"
                $shortcut = $WScriptShell.CreateShortcut($shortcutPath)
                $shortcut.TargetPath = $pikaraokeExe
                $shortcut.Arguments = $config.Args
                $shortcut.WorkingDirectory = [System.IO.Path]::GetDirectoryName($pikaraokeExe)
                if ($iconFound) {
                    $shortcut.IconLocation = "$iconPath,0"
                }
                $shortcut.Save()
                Write-Host "Created shortcut: $sName" -ForegroundColor Green
            }
        } else {
            Write-Host "Could not find pikaraoke.exe to create shortcuts." -ForegroundColor Red
        }
    } catch {
        Write-Host "Failed to create desktop shortcuts: $($_.Exception.Message)" -ForegroundColor Red
    }
}

Write-Host "`n--------------------------------------------------------" -ForegroundColor Green
Write-Host "Installation complete!" -ForegroundColor Green
Write-Host "Please restart your terminal (PowerShell) to ensure all PATH changes are loaded."
Write-Host "Then, simply run: `pikaraoke` or launch PiKaraoke from the desktop shortcuts."
Write-Host "`nTIP: Put your karaoke files in: $(Join-Path $HOME 'pikaraoke-songs')" -ForegroundColor Cyan
Write-Host "--------------------------------------------------------"

# Offer to set an admin password while the box is still open to everyone.
# -NoConfirm (used by the Inno bootstrapper and the CI smoketest) skips it,
# leaving the open-by-default state untouched.
if (!$NoConfirm -and $pikaraokeExe) {
    $appData = if ($env:APPDATA) { $env:APPDATA } else { $HOME }
    $defaultConfig = Join-Path $appData "pikaraoke\config.ini"
    $offerPassword = $true
    if ($wasInstalled) {
        if (!(Test-Path $defaultConfig)) {
            # Existing install keeping its config elsewhere, or never run: a
            # default-path password would orphan a file the server never reads.
            $offerPassword = $false
        } else {
            & $pikaraokeExe set-admin-password --status 2>$null | Out-Null
            if ($LASTEXITCODE -eq 0) { $offerPassword = $false }
        }
    }
    if ($offerPassword) {
        Write-Host "`nSetting an admin password is recommended to secure PiKaraoke. Without one," -ForegroundColor Yellow
        Write-Host "anyone on your network can control playback, edit songs and shut the system down."
        $reply = Read-Host "Set an admin password? [Y/n]"
        if ($reply -match '^(n|no)$') {
            Write-Host "Skipped. PiKaraoke stays open to everyone on the network."
        } else {
            & $pikaraokeExe set-admin-password
        }
    }
}
