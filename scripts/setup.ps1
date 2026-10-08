# Guided installation of Cronobit (Windows, PowerShell 5.1+). Safe to run again: it keeps .env.
# Usage: powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
# "Continue": in Windows PowerShell 5.1, "Stop" turns any stderr output of native commands
# (docker) into a terminating error. Exit codes are checked explicitly instead.
$ErrorActionPreference = "Continue"
Set-Location (Join-Path $PSScriptRoot "..")

function Write-Bold($text) { Write-Host $text -ForegroundColor White }
function Write-Info($text) { Write-Host "  $text" }
function Write-Ok($text) { Write-Host "[OK] $text" -ForegroundColor Green }
function Write-Warn($text) { Write-Host "[!] $text" -ForegroundColor Yellow }
function Stop-Setup($text) {
  Write-Host "[X] $text" -ForegroundColor Red
  exit 1
}

function Read-Answer($question, $default) {
  $answer = Read-Host "  $question [$default]"
  if ([string]::IsNullOrWhiteSpace($answer)) { return $default }
  return $answer.Trim()
}

function New-RandomBytes($count) {
  $bytes = New-Object byte[] $count
  $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
  $rng.GetBytes($bytes)
  $rng.Dispose()
  return $bytes
}

function New-RandomHex($count) {
  return -join ((New-RandomBytes $count) | ForEach-Object { $_.ToString("x2") })
}

function New-FernetKey {
  # 32 random bytes, URL-safe base64 (the format Fernet expects).
  return [Convert]::ToBase64String((New-RandomBytes 32)).Replace("+", "-").Replace("/", "_")
}

function Set-EnvValue($key, $value) {
  # Replaces the KEY= line in .env, uncommenting "# KEY=" if needed.
  $lines = Get-Content .env | ForEach-Object {
    if ($_ -match "^(# )?$([regex]::Escape($key))=") { "$key=$value" } else { $_ }
  }
  # LF endings and no BOM, so Docker Compose reads it exactly like on Linux/macOS.
  [System.IO.File]::WriteAllText((Join-Path (Get-Location) ".env"), (($lines -join "`n") + "`n"))
}

function Test-PortInUse($port) {
  $client = New-Object System.Net.Sockets.TcpClient
  try {
    # Bounded wait: a firewall that drops packets must not freeze the installer.
    return $client.ConnectAsync("127.0.0.1", $port).Wait(1000) -and $client.Connected
  } catch {
    return $false
  } finally {
    $client.Dispose()
  }
}

function Get-LanIp {
  $address = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
    Where-Object {
      $_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*" -and
      $_.InterfaceAlias -notmatch "vEthernet|WSL|Docker|Loopback|Tailscale"
    } |
    Select-Object -First 1
  if ($address) { return $address.IPAddress }
  return ""
}

Write-Bold "Cronobit - instalación guiada"
Write-Host ""

# 1. Docker -----------------------------------------------------------------------------------
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
  Stop-Setup "No encontramos Docker. Instala Docker Desktop desde https://docs.docker.com/desktop/setup/install/windows-install/ y vuelve a ejecutar este script."
}
docker compose version *> $null
if ($LASTEXITCODE -ne 0) { Stop-Setup "Falta Docker Compose v2 ('docker compose'). Actualiza Docker Desktop." }
docker info *> $null
if ($LASTEXITCODE -ne 0) { Stop-Setup "Docker está instalado pero no está corriendo. Abre Docker Desktop y reintenta." }
Write-Ok "Docker y Docker Compose disponibles"

# 2-3. Configuration (.env) -------------------------------------------------------------------
if (Test-Path .env) {
  Write-Ok "Ya existe un archivo .env; se conserva tal cual (bórralo si quieres reconfigurar)."
} else {
  Write-Host ""
  Write-Bold "¿Cómo se va a usar este servidor?"
  Write-Info "1) local      - solo en esta computadora"
  Write-Info "2) lan        - compañeros en la misma red de la oficina"
  Write-Info "3) tailscale  - compañeros en otras casas, vía Tailscale"
  Write-Info "4) vps        - servidor en internet con dominio y HTTPS"
  $choice = Read-Answer "Elige una opción" "1"
  switch ($choice) {
    { $_ -in "1", "local" } { $mode = "local" }
    { $_ -in "2", "lan" } { $mode = "lan" }
    { $_ -in "3", "tailscale" } { $mode = "tailscale" }
    { $_ -in "4", "vps" } { $mode = "vps" }
    default { Stop-Setup "Opción no válida: $choice" }
  }

  $httpPort = "80"
  if ($mode -ne "vps" -and (Test-PortInUse 80)) {
    Write-Warn "El puerto 80 ya está en uso en esta computadora."
    $httpPort = Read-Answer "Puerto HTTP para Cronobit" "8080"
  }
  $portSuffix = if ($httpPort -eq "80") { "" } else { ":$httpPort" }

  $siteAddress = ":80"
  switch ($mode) {
    "local" { $hostName = "localhost" }
    "lan" { $hostName = Read-Answer "IP de esta computadora en la red" (Get-LanIp) }
    "tailscale" {
      $tsIp = ""
      if (Get-Command tailscale -ErrorAction SilentlyContinue) {
        $tsIp = (tailscale ip -4 2>$null | Select-Object -First 1)
      }
      $hostName = Read-Answer "IP o nombre MagicDNS de Tailscale" $tsIp
    }
    "vps" {
      $hostName = Read-Answer "Dominio (debe apuntar a este servidor)" "cronobit.midominio.com"
      $siteAddress = $hostName
    }
  }
  if ([string]::IsNullOrWhiteSpace($hostName)) { Stop-Setup "No pudimos determinar la dirección del servidor." }

  $publicUrl = if ($mode -eq "vps") { "https://$hostName" } else { "http://$hostName$portSuffix" }

  Copy-Item .env.example .env -ErrorAction Stop
  Set-EnvValue "APP_MODE" $mode
  Set-EnvValue "PUBLIC_URL" $publicUrl
  Set-EnvValue "CADDY_SITE_ADDRESS" $siteAddress
  Set-EnvValue "HTTP_PORT" $httpPort
  # local: only this computer can reach the server; other modes listen on the network.
  if ($mode -eq "local") { Set-EnvValue "HTTP_BIND" "127.0.0.1" } else { Set-EnvValue "HTTP_BIND" "0.0.0.0" }
  Set-EnvValue "POSTGRES_PASSWORD" (New-RandomHex 24)
  Set-EnvValue "JWT_SECRET" (New-RandomHex 32)
  Set-EnvValue "ENCRYPTION_KEY" (New-FernetKey)
  Set-EnvValue "CORS_ORIGINS" $publicUrl
  # On Windows, Compose separates COMPOSE_FILE entries with ";".
  if ($mode -eq "vps") { Set-EnvValue "COMPOSE_FILE" "docker-compose.yml;docker-compose.vps.yml" }
  Write-Ok "Archivo .env creado con secretos aleatorios (modo $mode, $publicUrl)"
}

$publicUrl = ((Get-Content .env | Where-Object { $_ -match "^PUBLIC_URL=" }) -split "=", 2)[1]

# 4. Services ---------------------------------------------------------------------------------
Write-Host ""
Write-Bold "Levantando los servicios (la primera vez tarda unos minutos)..."
docker compose up -d --build
if ($LASTEXITCODE -ne 0) { Stop-Setup "No se pudieron levantar los servicios. Revisa el mensaje de arriba." }

Write-Host "  Esperando a que la API responda" -NoNewline
$apiId = docker compose ps -q api
if (-not $apiId) { Stop-Setup "No encontramos el contenedor de la API. Revisa: docker compose ps" }
$status = "starting"
for ($i = 0; $i -lt 60; $i++) {
  $status = docker inspect --format "{{.State.Health.Status}}" $apiId 2>$null
  if ($status -eq "healthy") { break }
  Write-Host "." -NoNewline
  Start-Sleep -Seconds 2
}
Write-Host ""
if ($status -ne "healthy") { Stop-Setup "La API no arrancó. Revisa los logs con: docker compose logs api" }
Write-Ok "Servicios en marcha"

# 5. Extension --------------------------------------------------------------------------------
Write-Host ""
$services = docker compose --profile tools config --services 2>$null
if ($services -contains "extension-build") {
  Write-Bold "Compilando la extensión de Chrome..."
  New-Item -ItemType Directory -Force dist-extension | Out-Null
  docker compose --profile tools run --rm --build extension-build
  if ($LASTEXITCODE -ne 0) { Stop-Setup "No se pudo compilar la extensión." }
  Write-Ok "Extensión lista en .\dist-extension"
} else {
  # docker-compose.prod.yml (published images) does not build: the zip comes with each release.
  Write-Warn "Usas las imágenes publicadas: descarga cronobit-extension-vX.Y.Z.zip de"
  Write-Info "https://github.com/kewingJ/cronobit/releases y descomprímelo en .\dist-extension"
}

# 6. First administrator ----------------------------------------------------------------------
Write-Host ""
Write-Bold "Administrador inicial"
docker compose exec api python -m scripts.create_admin

# 7. Summary ----------------------------------------------------------------------------------
$extensionPath = Join-Path (Get-Location) "dist-extension"
Write-Host ""
Write-Bold "¡Listo! Cronobit está funcionando."
Write-Host ""
Write-Info "URL del servidor:  $publicUrl"
Write-Info "Web:               $publicUrl"
Write-Host ""
Write-Bold "Cargar la extensión en Chrome (una sola vez por computadora):"
Write-Info "1. Abre chrome://extensions"
Write-Info "2. Activa el 'Modo de desarrollador' (arriba a la derecha)"
Write-Info "3. Pulsa 'Cargar descomprimida' y elige la carpeta:"
Write-Info "   $extensionPath"
Write-Info "4. En la bienvenida de la extensión escribe la URL del servidor: $publicUrl"
Write-Host ""
Write-Warn "Docker no puede instalar la extensión en Chrome: este paso es manual y solo se hace una vez."
Write-Info "Tus compañeros cargan la misma carpeta (o el zip de la release) y usan la URL de arriba."
