# Launch all Campus Helpdesk services using .venv Python (avoids blocked script .exe shims)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Py = Join-Path $Root ".venv\Scripts\python.exe"

if (-not (Test-Path $Py)) {
    throw "Virtual environment not found at $Py"
}

Write-Host "Ensuring sample PDFs and RAG index are ready..."
& $Py (Join-Path $Root "data\generate_sample_pdfs.py")
& $Py -c "from src.rag.ingestion import ensure_index_ready; print(ensure_index_ready())"

Write-Host "Starting A2A Policy Specialist Server on port 8001..."
Start-Process -FilePath $Py -ArgumentList "-m", "src.a2a_specialist.server" -WorkingDirectory $Root

Start-Sleep -Seconds 3

Write-Host "Starting FastAPI Backend on port 8000..."
Start-Process -FilePath $Py -ArgumentList "-m", "src.backend.api" -WorkingDirectory $Root

Start-Sleep -Seconds 3

Write-Host "Starting Streamlit UI on port 8501..."
Start-Process -FilePath $Py -ArgumentList "-m", "streamlit", "run", "src/ui/app.py", "--server.port", "8501" -WorkingDirectory $Root

Write-Host "Services started:"
Write-Host "  A2A Specialist : http://127.0.0.1:8001/.well-known/agent-card.json"
Write-Host "  FastAPI Docs   : http://127.0.0.1:8000/docs"
Write-Host "  Streamlit UI   : http://127.0.0.1:8501"
Write-Host "  n8n Workflow   : http://127.0.0.1:5678 (start via: docker compose -f n8n/docker-compose.yml up -d)"
