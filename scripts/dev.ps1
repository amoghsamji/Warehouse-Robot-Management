$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (-not (Test-Path ".env")) { Copy-Item ".env.example" ".env"; Write-Host "Created .env from .env.example (edit ports if 5432/9000 are taken)" }

Write-Host "1/3 PostgreSQL (docker compose)..."
docker compose up -d db
if ($LASTEXITCODE -ne 0) { throw "Docker is not running. Start Docker Desktop, or point DATABASE_URL in .env at a native PostgreSQL 15+." }

Write-Host "2/3 Backend..."
if (-not (Test-Path "backend\.venv")) {
    python -m venv backend\.venv
    backend\.venv\Scripts\python -m pip install -q -r backend\requirements.txt
}
Start-Process -FilePath "backend\.venv\Scripts\python.exe" -ArgumentList "-m", "app" -WorkingDirectory "backend"

Write-Host "3/3 Frontend..."
if (-not (Test-Path "frontend\node_modules")) { npm install --prefix frontend }
Start-Process -FilePath "npm.cmd" -ArgumentList "run", "dev", "--prefix", "frontend" -WorkingDirectory $root

Write-Host "Open http://localhost:5173  (API docs: http://127.0.0.1:8000/docs)"
