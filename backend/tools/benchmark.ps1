param(
    [ValidateSet("grid","hockey")][string] $Game = "grid",
    [ValidateSet("on","off")][string] $Compression = "on",
    [int[]] $Tiers = @(1, 5, 10),
    [int[]] $Seeds = @(42, 43, 44),
    [double] $Warmup = 30,
    [double] $Duration = 300,
    [int] $Port = 8765,
    [string] $Output = '.bench/phase5',
    [switch] $CheckRetention
)

$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '../..')
$python = (Resolve-Path '.venv/Scripts/python.exe').Path
$null = New-Item -ItemType Directory -Force -Path $Output
$uri = "http://127.0.0.1:$Port/metrics"
$utf8 = [System.Text.UTF8Encoding]::new($false)

function Write-JsonFile($Path, $Value) {
    [IO.File]::WriteAllText((Join-Path $PWD $Path), ($Value | ConvertTo-Json -Depth 10 -Compress), $utf8)
}

function Get-Resources($Process) {
    $Process.Refresh()
    return @{
        cpu_s = $Process.TotalProcessorTime.TotalSeconds
        rss_bytes = $Process.WorkingSet64
    }
}

function Get-PythonWorker($Launcher) {
    # Windows virtual environments may start the interpreter through a redirector.
    $children = @(Get-CimInstance Win32_Process -Filter "ParentProcessId = $($Launcher.Id) AND Name = 'python.exe'")
    if ($children.Count -gt 1) { throw 'Unexpected extra Python worker.' }
    if ($children.Count -eq 1) { return [Diagnostics.Process]::GetProcessById($children[0].ProcessId) }
    return $Launcher
}

$processor = Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors
$os = Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version,BuildNumber,TotalVisibleMemorySize
$base = git rev-parse HEAD
$sources = @(Get-ChildItem -LiteralPath backend/app -Filter '*.py' | ForEach-Object { "backend/app/$($_.Name)" }) + @(
    'backend/tools/load.py', 'backend/tools/summarize.py', 'backend/tools/bench_server.py', 'backend/tools/benchmark.ps1', 'backend/requirements.txt'
)
$hashes = @{}
foreach ($source in $sources) { $hashes[$source] = (git hash-object -- $source) }
Write-JsonFile "$Output/environment.json" @{
    utc = [DateTimeOffset]::UtcNow.ToString('O')
    source_base = $base
    source_status = @(git status --short)
    source_blobs = $hashes
    processor = @($processor)
    os = $os
    python = (& $python --version)
    packages = @(& $python -m pip freeze | Where-Object { $_ -notmatch '\s@\s' })
    game = $Game
    inputs_per_second = if ($Game -eq 'hockey') { 20 } else { 2.5 }
    compression = $Compression
    transport = 'websockets, 512 bytes, queue 16, ping/timeout 5s, loopback, one worker'
    tiers = $Tiers
    seeds = $Seeds
    warmup = $Warmup
    duration = $Duration
    port = $Port
}

$priorOrigins = $env:ARENA_ALLOWED_ORIGINS
$env:ARENA_ALLOWED_ORIGINS = "http://127.0.0.1:$Port"
try {
    foreach ($tier in $Tiers) {
        foreach ($seed in $Seeds) {
            $stem = "$Output/pairs-$tier-seed-$seed"
            $server = $null
            $driver = $null
            $serverErrors = $null
            try {
                $settings = [Diagnostics.ProcessStartInfo]::new($python, "-m tools.bench_server $Port $Compression")
                $settings.WorkingDirectory = (Resolve-Path 'backend').Path
                $settings.UseShellExecute = $false
                $settings.RedirectStandardInput = $true
                $settings.RedirectStandardError = $true
                $settings.CreateNoWindow = $true
                $server = [Diagnostics.Process]::Start($settings)
                $serverErrors = $server.StandardError.ReadToEndAsync()
                $deadline = [DateTime]::UtcNow.AddSeconds(10)
                $idle = $null
                while (-not $server.HasExited -and [DateTime]::UtcNow -lt $deadline) {
                    try { $idle = Invoke-RestMethod -Uri $uri -TimeoutSec 1 } catch { Start-Sleep -Milliseconds 200 }
                    if ($null -ne $idle) { break }
                }
                if ($server.HasExited -or $null -eq $idle -or $idle.open_sockets -ne 0 -or $idle.completions -ne 0) {
                    throw 'The trial server failed its idle check.'
                }
                Write-Output "Starting $tier pair(s), seed $seed at $([DateTimeOffset]::Now.ToString('HH:mm:ss'))"
                $resources = [Collections.Generic.List[object]]::new()
                $serverWorker = Get-PythonWorker $server
                $serverIdle = Get-Resources $serverWorker
                $watch = [Diagnostics.Stopwatch]::StartNew()
                $driver = Start-Process -FilePath $python -ArgumentList @(
                    'backend/tools/load.py', '--game', $Game, '--url', "ws://127.0.0.1:$Port/ws", '--pairs', $tier,
                    '--warmup', $Warmup, '--duration', $Duration, '--seed', $seed,
                    '--output', "`"$stem.json`""
                ) -PassThru -WindowStyle Hidden -RedirectStandardOutput "$stem.stdout.log" -RedirectStandardError "$stem.stderr.log"
                $null = $driver.Handle
                Start-Sleep -Milliseconds 200
                $driverWorker = Get-PythonWorker $driver
                $nextSample = 0.0
                while (-not $driver.HasExited) {
                    try {
                        $driverSample = Get-Resources $driverWorker
                        $resources.Add(@{elapsed_s = $watch.Elapsed.TotalSeconds; server = (Get-Resources $serverWorker); driver = $driverSample})
                    } catch [InvalidOperationException] {
                        if (-not $driverWorker.HasExited) { throw }
                    }
                    $nextSample = [Math]::Max($nextSample + 1, $watch.Elapsed.TotalSeconds)
                    $remainingMs = [int](1000 * ($nextSample - $watch.Elapsed.TotalSeconds))
                    if ($remainingMs -gt 0) { Start-Sleep -Milliseconds $remainingMs }
                }
                $driver.WaitForExit()
                $after = Invoke-RestMethod -Uri $uri -TimeoutSec 3
                $postDrain = $null
                if ($CheckRetention) {
                    $deadline = [DateTime]::UtcNow.AddSeconds(43)
                    do {
                        $postDrain = Invoke-RestMethod -Uri $uri -TimeoutSec 3
                        $remaining = ($postDrain.rooms_by_phase.PSObject.Properties.Value | Measure-Object -Sum).Sum
                        if ($remaining -eq 0 -and $postDrain.open_sockets -eq 0) { break }
                        Start-Sleep -Seconds 1
                    } while ([DateTime]::UtcNow -lt $deadline)
                }
                Write-JsonFile "$stem.resources.json" @{
                    idle = $idle; server_idle = $serverIdle; samples = @($resources.ToArray())
                    driver_exit = $driver.ExitCode; after = $after; post_drain = $postDrain
                    server_after = (Get-Resources $serverWorker)
                }
                if ($CheckRetention -and ($remaining -ne 0 -or $postDrain.open_sockets -ne 0)) { throw 'Trial did not clear after retention.' }
                Get-Content "$stem.stdout.log"
                if ($driver.ExitCode -ne 0) {
                    Get-Content "$stem.stderr.log"
                    throw 'Trial failed. Evidence was preserved.'
                }
            } finally {
                if ($null -ne $driver -and -not $driver.HasExited) { $driver.Kill(); $driver.WaitForExit() }
                if ($null -ne $server -and -not $server.HasExited) {
                    $server.StandardInput.WriteLine('stop')
                    if (-not $server.WaitForExit(10000)) { $server.Kill(); $server.WaitForExit(); throw 'Server shutdown timed out.' }
                }
                if ($null -ne $serverErrors) {
                    $messages = $serverErrors.GetAwaiter().GetResult()
                    [IO.File]::WriteAllText((Join-Path $PWD "$stem.server.log"), $messages, $utf8)
                    if ($server.ExitCode -ne 0 -or $messages -match '(?m)^ERROR:') {
                        throw "Trial server failed. See $stem.server.log."
                    }
                }
            }
        }
    }
} finally {
    $env:ARENA_ALLOWED_ORIGINS = $priorOrigins
}
