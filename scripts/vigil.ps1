<#
.SYNOPSIS
  Despliegue y uso diario de VIGIL en un solo comando.

.DESCRIPTION
  Uso:  .\scripts\vigil.ps1 <accion> [-Puerto 8000] [-Destino C:\Copias]
  Sin accion muestra un menu. Acciones:
    instalar    Primera instalacion: entorno Python, dependencias, frontend y base de datos.
    iniciar     Arranca VIGIL y abre el navegador (Ctrl+C para pararlo).
    actualizar  Tras un git pull: copia de seguridad, dependencias, frontend y migraciones.
    copia       Crea una copia de seguridad (.zip) de la base de datos y los adjuntos.
    comprobar   Comprueba la integridad de los datos (vigil check).
    estado      Dice si VIGIL esta en marcha.
    parar       Para el VIGIL que este escuchando en el puerto.
  No hace nada fuera de la carpeta del proyecto ni toca el sistema (no instala servicios).
#>
param(
  [ValidateSet("", "instalar", "iniciar", "actualizar", "copia", "comprobar", "estado", "parar")]
  [string]$Accion = "",
  [int]$Puerto = 8000,
  [string]$Destino = ""
)

$ErrorActionPreference = "Stop"
$Raiz = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Raiz "backend"
$Frontend = Join-Path $Raiz "frontend"
$Venv = Join-Path $Backend ".venv\Scripts"
$Url = "http://127.0.0.1:$Puerto"

function Paso($texto) { Write-Host "`n==> $texto" -ForegroundColor Cyan }
function Falla($texto) { Write-Host "ERROR: $texto" -ForegroundColor Red; exit 1 }

function Ejecuta([string]$Carpeta, [string]$Programa, [string[]]$Argumentos) {
  Push-Location $Carpeta
  try {
    & $Programa @Argumentos
    if ($LASTEXITCODE -ne 0) { Falla "'$Programa $($Argumentos -join ' ')' termino con error ($LASTEXITCODE)." }
  } finally { Pop-Location }
}

function Requisitos {
  if (-not (Get-Command python -ErrorAction SilentlyContinue)) { Falla "Falta Python 3.12 o superior (https://www.python.org)." }
  if (-not (Get-Command npm -ErrorAction SilentlyContinue)) { Falla "Falta Node.js 20 o superior (https://nodejs.org)." }
}

function EntornoListo {
  if (-not (Test-Path (Join-Path $Venv "uvicorn.exe"))) { Falla "VIGIL no esta instalado todavia. Ejecuta primero: .\scripts\vigil.ps1 instalar" }
}

function Instalar {
  Requisitos
  Paso "Creando el entorno de Python"
  if (-not (Test-Path (Join-Path $Venv "python.exe"))) { Ejecuta $Backend "python" @("-m", "venv", ".venv") }
  Paso "Instalando las dependencias del backend"
  Ejecuta $Backend (Join-Path $Venv "pip.exe") @("install", "-e", ".[dev]")
  Paso "Instalando y compilando el frontend"
  Ejecuta $Frontend "npm" @("install")
  Ejecuta $Frontend "npm" @("run", "build")
  Paso "Preparando la base de datos"
  Ejecuta $Backend (Join-Path $Venv "alembic.exe") @("upgrade", "head")
  Write-Host "`nListo. Para arrancar:  .\scripts\vigil.ps1 iniciar" -ForegroundColor Green
}

function Copia {
  EntornoListo
  $args = @("backup")
  if ($Destino) { $args += $Destino } else {
    $carpeta = Join-Path $Raiz "backups"
    New-Item -ItemType Directory -Force $carpeta | Out-Null
    $args += $carpeta
  }
  Paso "Creando la copia de seguridad"
  Ejecuta $Backend (Join-Path $Venv "vigil.exe") $args
}

function Actualizar {
  Requisitos
  EntornoListo
  if (Escuchando) { Falla "VIGIL esta en marcha en el puerto $Puerto. Paralo antes de actualizar (.\scripts\vigil.ps1 parar)." }
  Copia
  Paso "Actualizando las dependencias del backend"
  Ejecuta $Backend (Join-Path $Venv "pip.exe") @("install", "-e", ".[dev]")
  Paso "Actualizando y compilando el frontend"
  Ejecuta $Frontend "npm" @("install")
  Ejecuta $Frontend "npm" @("run", "build")
  Paso "Aplicando las migraciones de la base de datos"
  Ejecuta $Backend (Join-Path $Venv "alembic.exe") @("upgrade", "head")
  Write-Host "`nActualizado. La copia previa esta en la carpeta backups." -ForegroundColor Green
}

function Escuchando {
  [bool](Get-NetTCPConnection -LocalPort $Puerto -State Listen -ErrorAction SilentlyContinue)
}

function Iniciar {
  EntornoListo
  if (-not (Test-Path (Join-Path $Frontend "dist\index.html"))) { Falla "Falta compilar el frontend. Ejecuta: .\scripts\vigil.ps1 instalar" }
  if (Escuchando) { Falla "El puerto $Puerto ya esta en uso (quiza VIGIL ya esta en marcha: $Url)." }
  Paso "Aplicando migraciones pendientes"
  Ejecuta $Backend (Join-Path $Venv "alembic.exe") @("upgrade", "head")
  Paso "Arrancando VIGIL en $Url  (Ctrl+C para pararlo)"
  Start-Job { Start-Sleep 3; Start-Process $using:Url } | Out-Null
  Ejecuta $Backend (Join-Path $Venv "uvicorn.exe") @("app.main:app", "--host", "127.0.0.1", "--port", "$Puerto")
}

function Estado {
  if (Escuchando) { Write-Host "VIGIL esta en marcha: $Url" -ForegroundColor Green }
  else { Write-Host "VIGIL no esta en marcha en el puerto $Puerto." }
}

function Parar {
  $conexion = Get-NetTCPConnection -LocalPort $Puerto -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
  if (-not $conexion) { Write-Host "No hay nada escuchando en el puerto $Puerto."; return }
  $proceso = Get-Process -Id $conexion.OwningProcess -ErrorAction SilentlyContinue
  if (-not $proceso -or $proceso.ProcessName -notmatch "python|uvicorn") {
    Falla "El puerto $Puerto lo usa otro programa ($($proceso.ProcessName)); no lo toco."
  }
  Stop-Process -Id $proceso.Id
  Write-Host "VIGIL parado." -ForegroundColor Green
}

function Comprobar { EntornoListo; Ejecuta $Backend (Join-Path $Venv "vigil.exe") @("check") }

if (-not $Accion) {
  Write-Host "VIGIL - que quieres hacer?" -ForegroundColor Cyan
  $opciones = "instalar", "iniciar", "actualizar", "copia", "comprobar", "estado", "parar"
  for ($i = 0; $i -lt $opciones.Count; $i++) { Write-Host ("  {0}) {1}" -f ($i + 1), $opciones[$i]) }
  $n = Read-Host "Numero (Enter para salir)"
  if (-not $n) { exit 0 }
  if ($n -notmatch '^[1-7]$') { Falla "Opcion no valida." }
  $Accion = $opciones[[int]$n - 1]
}

switch ($Accion) {
  "instalar" { Instalar }
  "iniciar" { Iniciar }
  "actualizar" { Actualizar }
  "copia" { Copia }
  "comprobar" { Comprobar }
  "estado" { Estado }
  "parar" { Parar }
}
