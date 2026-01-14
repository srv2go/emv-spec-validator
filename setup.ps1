<# 
.SYNOPSIS
    ESAVE - EMV Specification Agentic Validation Ecosystem
    Windows Setup Script

.DESCRIPTION
    This script sets up the ESAVE POC environment on Windows.
    It installs Python dependencies, Ollama, and configures the system.

.NOTES
    Requirements:
    - Windows 10/11
    - 16GB RAM (minimum)
    - 50GB free disk space
    - Internet connection for initial setup

.EXAMPLE
    .\setup.ps1
    .\setup.ps1 -SkipOllama
    .\setup.ps1 -UseCloud
#>

param(
    [switch]$SkipOllama,
    [switch]$UseCloud,
    [switch]$Verbose
)

$ErrorActionPreference = "Stop"

# Colors for output
function Write-Success { Write-Host $args -ForegroundColor Green }
function Write-Info { Write-Host $args -ForegroundColor Cyan }
function Write-Warn { Write-Host $args -ForegroundColor Yellow }
function Write-Err { Write-Host $args -ForegroundColor Red }

# Banner
Write-Host @"

╔═══════════════════════════════════════════════════════════════════╗
║                                                                   ║
║   ███████╗███████╗ █████╗ ██╗   ██╗███████╗                      ║
║   ██╔════╝██╔════╝██╔══██╗██║   ██║██╔════╝                      ║
║   █████╗  ███████╗███████║██║   ██║█████╗                        ║
║   ██╔══╝  ╚════██║██╔══██║╚██╗ ██╔╝██╔══╝                        ║
║   ███████╗███████║██║  ██║ ╚████╔╝ ███████╗                      ║
║   ╚══════╝╚══════╝╚═╝  ╚═╝  ╚═══╝  ╚══════╝                      ║
║                                                                   ║
║   EMV Specification Agentic Validation Ecosystem                  ║
║   Version 1.0.0-POC                                               ║
║                                                                   ║
╚═══════════════════════════════════════════════════════════════════╝

"@ -ForegroundColor Blue

Write-Info "Starting ESAVE Setup..."
Write-Host ""

# Check system requirements
Write-Info "[1/7] Checking system requirements..."

# Check RAM
$ram = (Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB
if ($ram -lt 14) {
    Write-Warn "Warning: System has ${ram}GB RAM. 16GB recommended for optimal performance."
    Write-Warn "The system will use low-memory mode."
}
else {
    Write-Success "RAM: ${ram}GB - OK"
}

# Check disk space
$disk = (Get-PSDrive C).Free / 1GB
if ($disk -lt 50) {
    Write-Err "Error: Insufficient disk space. Need 50GB, have ${disk}GB"
    exit 1
}
Write-Success "Disk Space: ${disk}GB free - OK"

# Check Python
Write-Info "[2/7] Checking Python installation..."
$pythonVersion = $null
try {
    $pythonVersion = python --version 2>&1
    if ($pythonVersion -match "Python 3\.(\d+)") {
        $minorVersion = [int]$Matches[1]
        if ($minorVersion -ge 10) {
            Write-Success "Python: $pythonVersion - OK"
        }
        else {
            Write-Err "Python 3.10+ required. Found: $pythonVersion"
            exit 1
        }
    }
}
catch {
    Write-Err "Python not found. Please install Python 3.10+ from https://python.org"
    exit 1
}

# Create virtual environment
Write-Info "[3/7] Creating Python virtual environment..."
$venvPath = ".\.venv"

if (Test-Path $venvPath) {
    Write-Warn "Virtual environment exists. Skipping creation."
}
else {
    python -m venv $venvPath
    Write-Success "Virtual environment created at $venvPath"
}

# Activate virtual environment
Write-Info "Activating virtual environment..."
& "$venvPath\Scripts\Activate.ps1"

# Install Python dependencies
Write-Info "[4/7] Installing Python dependencies..."
Write-Info "This may take 5-10 minutes..."

pip install --upgrade pip wheel setuptools | Out-Null

# Install requirements
if (Test-Path "requirements.txt") {
    pip install -r requirements.txt
    Write-Success "Python dependencies installed"
}
else {
    Write-Err "requirements.txt not found!"
    exit 1
}

# Install/Configure Ollama
if (-not $SkipOllama) {
    Write-Info "[5/7] Setting up Ollama (Local LLM)..."
    
    $ollamaInstalled = $false
    try {
        $ollamaVersion = ollama --version 2>&1
        $ollamaInstalled = $true
        Write-Success "Ollama already installed: $ollamaVersion"
    }
    catch {
        Write-Info "Ollama not found. Installing..."
        
        # Download Ollama installer
        $ollamaUrl = "https://ollama.com/download/OllamaSetup.exe"
        $installerPath = "$env:TEMP\OllamaSetup.exe"
        
        Write-Info "Downloading Ollama..."
        Invoke-WebRequest -Uri $ollamaUrl -OutFile $installerPath
        
        Write-Info "Installing Ollama (this may require admin privileges)..."
        Start-Process -FilePath $installerPath -Wait
        
        # Refresh PATH
        $env:Path = [System.Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path", "User")
        
        Write-Success "Ollama installed"
        $ollamaInstalled = $true
    }
    
    if ($ollamaInstalled) {
        Write-Info "Pulling required models (this may take 10-20 minutes)..."
        
        # Start Ollama service if not running
        $ollamaProcess = Get-Process -Name "ollama" -ErrorAction SilentlyContinue
        if (-not $ollamaProcess) {
            Write-Info "Starting Ollama service..."
            Start-Process -FilePath "ollama" -ArgumentList "serve" -WindowStyle Hidden
            Start-Sleep -Seconds 5
        }
        
        # Pull models
        Write-Info "Pulling Mistral 7B (Q4 quantized - ~4GB)..."
        ollama pull mistral:7b-instruct-v0.3-q4_K_M
        
        Write-Info "Pulling embedding model (~275MB)..."
        ollama pull nomic-embed-text
        
        Write-Info "Pulling Phi-3 Mini (fallback model - ~2GB)..."
        ollama pull phi3:mini
        
        Write-Success "Models downloaded successfully"
    }
}
else {
    Write-Warn "[5/7] Skipping Ollama setup (--SkipOllama specified)"
}

# Create directory structure
Write-Info "[6/7] Creating directory structure..."

$directories = @(
    "data\chromadb",
    "data\documents",
    "data\specifications",
    "data\cache",
    "data\reports",
    "data\feedback",
    "logs"
)

foreach ($dir in $directories) {
    if (-not (Test-Path $dir)) {
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
    }
}
Write-Success "Directory structure created"

# Initialize configuration
Write-Info "[7/7] Initializing configuration..."

# Check if settings.yaml exists
if (-not (Test-Path "config\settings.yaml")) {
    Write-Err "config\settings.yaml not found!"
    exit 1
}

Write-Success "Configuration verified"

# Final setup
Write-Host ""
Write-Host "═══════════════════════════════════════════════════════════════════" -ForegroundColor Green
Write-Success "ESAVE Setup Complete!"
Write-Host "═══════════════════════════════════════════════════════════════════" -ForegroundColor Green
Write-Host ""
Write-Info "Quick Start Commands:"
Write-Host ""
Write-Host "  1. Activate environment:" -ForegroundColor White
Write-Host "     .\.venv\Scripts\Activate.ps1" -ForegroundColor Yellow
Write-Host ""
Write-Host "  2. Launch Web UI:" -ForegroundColor White
Write-Host "     python -m esave.cli ui" -ForegroundColor Yellow
Write-Host ""
Write-Host "  3. Validate a specification:" -ForegroundColor White
Write-Host "     python -m esave.cli validate <spec_file.pdf>" -ForegroundColor Yellow
Write-Host ""
Write-Host "  4. Interactive chat:" -ForegroundColor White
Write-Host "     python -m esave.cli chat" -ForegroundColor Yellow
Write-Host ""
Write-Info "Web UI will be available at: http://127.0.0.1:7860"
Write-Host ""

# Check if Ollama is running
if (-not $SkipOllama) {
    $ollamaProcess = Get-Process -Name "ollama" -ErrorAction SilentlyContinue
    if ($ollamaProcess) {
        Write-Success "Ollama service is running"
    }
    else {
        Write-Warn "Note: Start Ollama before using ESAVE:"
        Write-Host "     ollama serve" -ForegroundColor Yellow
    }
}

Write-Host ""
Write-Info "For documentation, see README.md"
Write-Host ""
