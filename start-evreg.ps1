# Arranca EV-REG cerrando lo que esté oyendo en el mismo puerto (evita 404 por otro servidor).
# Por defecto 5050: en muchos Windows el 5000 lo usa otro servicio (p. ej. AirPlay) y /tramites daba 404.
Set-StrictMode -Version Latest
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

$port = if ($env:EVREG_PORT) { [int]$env:EVREG_PORT } else { 5050 }
Write-Host "Puerto: $port"
$conns = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
if ($conns) {
    $pids = $conns | Select-Object -ExpandProperty OwningProcess -Unique
    foreach ($pid in $pids) {
        if (-not $pid -or $pid -eq 0) { continue }
        $p = Get-Process -Id $pid -ErrorAction SilentlyContinue
        if ($p) {
            Write-Host "Cerrando proceso en puerto ${port}: $($p.ProcessName) (PID $pid)"
            Stop-Process -Id $pid -Force -ErrorAction SilentlyContinue
        }
    }
    Start-Sleep -Milliseconds 600
}

$env:EVREG_PORT = "$port"
Write-Host "Iniciando python app.py ..."
Write-Host "Prueba luego: http://127.0.0.1:${port}/evreg-comprueba"
python app.py
