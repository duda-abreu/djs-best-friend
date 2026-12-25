# sobe o dj's best friend. na primeira vez cria o ambiente e instala tudo sozinho.
Set-Location $PSScriptRoot

$venvPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
$reqHashFile = Join-Path $PSScriptRoot ".venv\.requirements-hash"
$updateStamp = Join-Path $PSScriptRoot ".venv\.last-update"

function Install-Requirements {
    Write-Host "instalando dependências..."
    & $venvPython -m pip install --disable-pip-version-check -q -r requirements.txt
    if ($LASTEXITCODE -ne 0) { Write-Host "falha ao instalar as dependências" -ForegroundColor Red; exit 1 }
    (Get-FileHash requirements.txt).Hash | Set-Content $reqHashFile
}

if (-not (Test-Path $venvPython)) {
    Write-Host "criando ambiente virtual (.venv)..."
    python -m venv .venv
    if ($LASTEXITCODE -ne 0) { Write-Host "não achei o python. instale o Python 3.11+ e tente de novo" -ForegroundColor Red; exit 1 }
    Install-Requirements
} elseif (-not (Test-Path $reqHashFile) -or (Get-Content $reqHashFile) -ne (Get-FileHash requirements.txt).Hash) {
    # requirements.txt mudou desde a última instalação
    Install-Requirements
}

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "criei o .env. preencha SPOTIFY_CLIENT_ID e SPOTIFY_CLIENT_SECRET nele e rode de novo" -ForegroundColor Yellow
    exit 0
}

if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) {
    Write-Host "aviso: ffmpeg não está no PATH, o download não vai funcionar (winget install ffmpeg)" -ForegroundColor Yellow
}

# o yt-dlp quebra quando o YouTube muda, então atualiza uma vez por dia
$stale = -not (Test-Path $updateStamp) -or ((Get-Date) - (Get-Item $updateStamp).LastWriteTime).TotalHours -ge 24
if ($stale) {
    Write-Host "atualizando yt-dlp..."
    & $venvPython -m pip install --disable-pip-version-check -q -U yt-dlp
    if ($LASTEXITCODE -eq 0) { Set-Content $updateStamp (Get-Date -Format o) }
    else { Write-Host "não deu pra atualizar agora (sem internet?), seguindo com a versão instalada" -ForegroundColor Yellow }
}

& $venvPython -m uvicorn app.main:app --reload
