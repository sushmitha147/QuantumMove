# Start QuantumMove Backend (FastAPI) and Frontend (Vite) in parallel windows
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$root\backend'; .\.venv\Scripts\uvicorn.exe main:app --host 127.0.0.1 --port 8000 --reload"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$root\frontend'; npm.cmd run dev"
Write-Host "QuantumMove starting: Backend -> http://127.0.0.1:8000 | Frontend -> http://127.0.0.1:5173"
