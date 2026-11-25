<#
.SYNOPSIS
    Registers the task that WAKES THE .90 (ALTSERVIDOR-IA) on every .11 boot and
    every weekday morning.
    Rode UMA vez, no servidor 192.168.7.11, como Administrador.

.DESCRIPTION
    A corrente inteira, para ninguem precisar remontar depois:

        .11 liga -> tarefa OrcaView-WOL-AltservidorIA (boot + 30s)
                 -> wake_altservidor_ia.py segura ate -NaoAntesDe (06:34)
                    e manda o magic packet
                 -> .90 acorda
                 -> autologon do .90 (~16s)
                 -> tarefa "OrcaView Stack AtLogon" (+60s) roda
                    tools\ops\subir_stack_boot.ps1 do web_orcaview_V118
                 -> npm run start:all-detailed  = OrcaView no ar

    Ou seja: a unica peca que faltava era esta. O lado do .90 ja existia e
    funciona; nao se mexe nele.

    The .11 does NOT reboot daily: it shuts down at 21:02 Mon-Fri (scheduled task)
    and the BIOS powers it on at ~06:12. Nothing happens on weekends, so if someone
    powers the .11 on by hand on a Saturday it stays up until Monday night, there is
    no Monday boot, and the boot trigger alone never fires (05/10/2026). Hence the
    second trigger: every -DailyDays at -DailyAt, independent of the boot. With the
    .90 already up the run only logs "JA responde ao ping". Net effect: the .90 is
    woken every weekday morning, even if it was shut down on purpose. To opt out:
    -Desinstalar (or -DailyAt '' to keep only the boot trigger).

    Por que o gatilho e boot+30s e nao boot puro: o adaptador de rede da .11
    ainda esta subindo no instante do boot, e broadcast que sai antes da porta
    do switch convergir se perde. Por isso, alem do atraso, o script insiste:
    reenvia a rodada a cada -Reenviar segundos ate o .90 responder ou a janela
    de -Wait acabar. Uma rodada custa 1,2 KB.

    Segunda chance (15/09/2026, pedido do Marcelo): se a janela acabar sem o .90
    responder, o gatilho repete a tarefa -RetryMinutes minutos depois do primeiro
    disparo -- UMA vez so. Com o .90 ja ligado a repeticao so escreve "JA responde
    ao ping" no log e sai. -RetryMinutes 0 desliga a repeticao.

    Time of the .90 (Marcelo's request, 2026-10-29; reached the .11 on 2026-11-03):
    the .11 boots at ~06:12 and the .90 used to come up with it; he wants it up at
    06:45 (moved to 06:34 on 2026-11-25). The boot run passes --nao-antes-de and sleeps until -NaoAntesDe; a boot
    after that time (back from a power outage) sends at once. A boot during the night
    also waits for the morning. Two consequences shape the defaults:
      * -DailyAt is -NaoAntesDe too. The boot and daily retries at +RetryMinutes
        would land on the boot instance still sleeping (IgnoreNew drops them), so the
        second chance is the DAILY trigger's retry (06:49), after the boot window.
      * The execution limit covers the sleep (up to a day), else Windows kills the
        task mid-wait and the packet never goes out.
    -NaoAntesDe '' restores the old behavior (send right after boot).

    Roda como SYSTEM (LogonType ServiceAccount): dispensa senha e roda com
    ninguem logado -- que e exatamente o caso no boot.

    Chama o python.exe DIRETO, com caminho absoluto resolvido aqui na
    instalacao. Nao ha PowerShell no meio: e o jeito mais curto e foge do bug
    conhecido do -File sob SYSTEM (ver install_monitor_task.ps1).

    Idempotente: se a tarefa ja existir, e removida e recriada.

.PARAMETER Wait
    Janela total, em segundos, que a tarefa espera o .90 responder ao ping.

.PARAMETER Reenviar
    Reenvia a rodada de magic packets a cada N segundos dentro da janela.

.PARAMETER DelaySeconds
    Atraso entre o boot da .11 e o disparo.

.PARAMETER RetryMinutes
    Minutos depois do primeiro disparo em que a tarefa roda de novo, uma unica
    vez, caso o .90 nao tenha acordado. Tem de ser maior que a janela de -Wait,
    senao a repeticao cai na instancia ainda em curso e e ignorada. 0 = sem retry.

.PARAMETER DailyAt
    Time (HH:mm) of the daily trigger. Must fall after the BIOS power-on (~06:12)
    plus the boot delay, so on normal days the boot run has already woken the .90.
    Empty string = no daily trigger (boot only, the pre-05/10/2026 behavior).

.PARAMETER NaoAntesDe
    Time (HH:mm) before which the run holds the send (wake_altservidor_ia.py
    --nao-antes-de). Empty string = send as soon as the task runs.

.PARAMETER DailyDays
    Weekdays of the daily trigger. Default Mon-Fri, matching the .11 schedule.

.PARAMETER Desinstalar
    Remove a tarefa e sai. Nao apaga o script nem o log.

.EXAMPLE
    powershell -NoProfile -ExecutionPolicy Bypass -File .\install_wol_task.ps1

.EXAMPLE
    powershell -NoProfile -ExecutionPolicy Bypass -File .\install_wol_task.ps1 -Desinstalar
#>
[CmdletBinding()]
param(
    [string]$TaskName     = 'OrcaView-WOL-AltservidorIA',
    [int]$Wait            = 600,
    [int]$Reenviar        = 60,
    [int]$DelaySeconds    = 30,
    [int]$RetryMinutes    = 15,
    [string]$DailyAt      = '06:34',
    [string]$NaoAntesDe   = '06:34',
    [string[]]$DailyDays  = @('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'),
    [switch]$Desinstalar
)

$ErrorActionPreference = 'Stop'

# --- Desinstalacao: sai antes de qualquer verificacao de caminho -------------
if ($Desinstalar) {
    $existente = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if ($existente) {
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
        Write-Host "Tarefa '$TaskName' removida. O .90 nao sera mais acordado pela .11."
    }
    else {
        Write-Host "Tarefa '$TaskName' nao existe. Nada a fazer."
    }
    exit 0
}

# --- O script e o python ----------------------------------------------------
$scriptPath = Join-Path $PSScriptRoot 'wake_altservidor_ia.py'
if (-not (Test-Path -LiteralPath $scriptPath)) {
    throw "wake_altservidor_ia.py nao encontrado em '$scriptPath'."
}

# Caminho ABSOLUTO do python, resolvido agora. O PATH do SYSTEM nao e o PATH da
# sessao interativa; deixar 'python' solto na acao da tarefa e o tipo de coisa
# que falha calada no proximo boot, meses depois.
# Em 15/09/2026 a tarefa falhou com 0x80070002 porque estava presa ao Python312 e a
# .11 tinha migrado para o 3.14 -- caminho absoluto de python quebra quando o Python
# muda de pasta. Rode este instalador de novo depois de qualquer troca de Python.
$python = (Get-Command python.exe -ErrorAction SilentlyContinue).Source
if (-not $python) {
    $python = @('C:\Program Files\Python314\python.exe') |
        Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
}
if (-not $python -or -not (Test-Path -LiteralPath $python)) {
    throw "python.exe nao encontrado (nem no PATH, nem em Program Files). Instale ou ajuste o caminho."
}

if ($RetryMinutes -gt 0 -and ($RetryMinutes * 60) -le $Wait) {
    throw "RetryMinutes ($RetryMinutes min) tem de ser maior que a janela Wait ($Wait s): a repeticao cairia na instancia ainda em curso e seria ignorada."
}

# Parse up front so a typo fails here, not silently at 06:15 on some Monday.
$horaDiaria = $null
if ($DailyAt) {
    $horaDiaria = [datetime]::ParseExact($DailyAt, 'HH:mm', [Globalization.CultureInfo]::InvariantCulture)
}
if ($NaoAntesDe) {
    [void][datetime]::ParseExact($NaoAntesDe, 'HH:mm', [Globalization.CultureInfo]::InvariantCulture)
}

# logs\ esta inteiro no .gitignore; o proprio script corta o arquivo em 1 MB.
$logDir = Join-Path $PSScriptRoot 'logs'
if (-not (Test-Path -LiteralPath $logDir)) { New-Item -ItemType Directory -Path $logDir | Out-Null }
$logPath = Join-Path $logDir 'wol_altservidor_ia.log'

Write-Host "Registrando '$TaskName':"
Write-Host "  python : $python"
Write-Host "  script : $scriptPath"
Write-Host "  gatilho: boot da .11 + ${DelaySeconds}s"
if ($horaDiaria) { Write-Host ("  diario : {0} em {1}" -f $DailyAt, ($DailyDays -join ',')) }
else { Write-Host "  diario : desligado (so no boot)" }
if ($RetryMinutes -gt 0) { Write-Host "  retry  : mais 1 disparo ${RetryMinutes} min depois, se o .90 nao acordou" }
else { Write-Host "  retry  : desligado" }
if ($NaoAntesDe) { Write-Host "  horario: nao envia antes das $NaoAntesDe (boot antes disso espera)" }
else { Write-Host "  horario: envia logo que roda" }
Write-Host "  janela : ${Wait}s, reenviando a cada ${Reenviar}s"
Write-Host "  log    : $logPath"

$argumentos = '"{0}" --wait {1} --reenviar {2} --log "{3}"' -f $scriptPath, $Wait, $Reenviar, $logPath
if ($NaoAntesDe) { $argumentos += ' --nao-antes-de {0}' -f $NaoAntesDe }
$action = New-ScheduledTaskAction -Execute $python -Argument $argumentos -WorkingDirectory $PSScriptRoot

# Gatilho no boot. O Delay nao e parametro do cmdlet: sai como propriedade.
$trigger = New-ScheduledTaskTrigger -AtStartup
$trigger.Delay = 'PT{0}S' -f $DelaySeconds

# Segunda chance: o cmdlet -AtStartup nao aceita -RepetitionInterval, entao a
# repeticao e emprestada de um gatilho -Once descartavel. Duracao = intervalo + 1
# minuto: cabe exatamente UM disparo a mais (em +RetryMinutes), e o Windows exige
# duracao >= intervalo.
if ($RetryMinutes -gt 0) {
    $repeticao = (New-ScheduledTaskTrigger -Once -At (Get-Date) `
        -RepetitionInterval (New-TimeSpan -Minutes $RetryMinutes) `
        -RepetitionDuration (New-TimeSpan -Minutes ($RetryMinutes + 1))).Repetition
    $trigger.Repetition = $repeticao
}

$triggers = @($trigger)
if ($horaDiaria) {
    # Overlap with the boot run is harmless: MultipleInstances IgnoreNew drops the
    # daily start while the boot instance is still inside its -Wait window.
    $diario = New-ScheduledTaskTrigger -Weekly -DaysOfWeek $DailyDays -At $horaDiaria
    if ($RetryMinutes -gt 0) { $diario.Repetition = $repeticao }
    $triggers += $diario
}

$principal = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest

# O limite de execucao tem de ser MAIOR que a janela de espera, senao o Windows
# mata a tarefa no meio e o log fica pela metade sugerindo falha de rede.
$limite = [Math]::Max(30, [int][Math]::Ceiling($Wait / 60.0) + 10)
# A boot before -NaoAntesDe sleeps first: up to a day (a boot right after the time sleeps none).
if ($NaoAntesDe) { $limite += 24 * 60 }
$settings = New-ScheduledTaskSettingsSet `
    -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Minutes $limite) `
    -StartWhenAvailable `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries

$existente = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
if ($existente) {
    Write-Host "Tarefa ja existe; removendo para recriar..."
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
}

Register-ScheduledTask -TaskName $TaskName `
    -Action $action -Trigger $triggers -Principal $principal -Settings $settings `
    -Description 'No boot da .11 e todo dia util de manha, manda Wake-on-LAN para o ALTSERVIDOR-IA (192.168.0.90) ate ele responder, nunca antes das 06:34 (padrao). O OrcaView sobe sozinho la.' | Out-Null

Write-Host "`nTarefa registrada."
Write-Host "Ela NAO foi disparada agora de proposito: com o .90 ligado, o script"
Write-Host "so responderia 'ja esta ligada' e nao provaria nada."
Write-Host ""
Write-Host "Para testar o caminho de rede sem desligar nada:"
Write-Host "  $python `"$scriptPath`" --dry-run"
Write-Host "  $python `"$scriptPath`" --no-wait     (o .90 ligado responde 'JA responde ao ping')"
Write-Host ""
Write-Host "O teste de verdade e no dia em que o .90 estiver DESLIGADO:"
Write-Host "  Start-ScheduledTask -TaskName '$TaskName'  e acompanhar o log."
