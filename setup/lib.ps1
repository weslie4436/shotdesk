# 共用的小工具。其他腳本第一行都會載入這個檔。
# 只用 Windows 10 內建的 PowerShell 5.1 和 curl.exe。不需要系統管理員，也不改系統設定。
Set-StrictMode -Version 2
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'      # 5.1 內建的進度條會讓下載慢好幾倍

$Root = Split-Path -Parent $PSScriptRoot
$Utf8 = New-Object Text.UTF8Encoding $false
$OnWindows = [IO.Path]::DirectorySeparatorChar -eq '\'
$Curl = if ($OnWindows) { [IO.Path]::Combine($env:SystemRoot, 'System32', 'curl.exe') } else { 'curl' }
$Nowhere = if ($OnWindows) { 'NUL' } else { '/dev/null' }
$HubSite = 'https://huggingface.co'
$CodeSite = 'https://github.com'
$LogFile = ''
# 這個程式有沒有自己的視窗。有就讓它開的小程式共用，你把視窗關掉，下載也一起停；沒有（別的工具在背景叫的）就藏起來，不然會跳出新視窗。
$HasWindow = try { [Console]::WindowWidth -gt 0 } catch { $false }

# ---------- 說話和記錄 ----------
function Add-Note([string]$Text) {
    if ($script:LogFile) { [IO.File]::AppendAllText($script:LogFile, (Get-Date -Format 'HH:mm:ss') + ' ' + $Text + "`r`n", $Utf8) }
}
function Open-Note([string]$Name) {
    New-Folder (Get-Place 'logs')
    $script:LogFile = Get-Place 'logs' ($Name + '-' + (Get-Date -Format 'MMdd-HHmmss') + '.log')
}
function Say([string]$Text = '') { Write-Host $Text; Add-Note $Text }
function Write-Mark([string]$Mark, [string]$Color, [string]$Text) {
    Write-Host ('  ' + $Mark + '  ') -ForegroundColor $Color -NoNewline
    Write-Host $Text
    Add-Note "[$Mark] $Text"
}
function Good([string]$Text) { Write-Mark '可以' 'Green' $Text }
function Warn([string]$Text) { Write-Mark '注意' 'Yellow' $Text }
function Bad([string]$Text) { Write-Mark '不行' 'Red' $Text }
function Show-Line([string]$Text) {
    # 同一行一直更新。中文字佔兩格，要自己算寬度，不然會留下上一次的尾巴。
    $wide = 76
    try { $wide = [Math]::Max(40, [Console]::WindowWidth - 2) } catch { $wide = 76 }
    $n = 0
    foreach ($c in $Text.ToCharArray()) { if ([int]$c -gt 0x2E7F) { $n += 2 } else { $n += 1 } }
    Write-Host ("`r" + $Text + (' ' * [Math]::Max(0, $wide - $n))) -NoNewline
}

function Stop-Nicely($Problem) {
    # 出錯時只給人看得懂的那句，細節進紀錄檔。
    Show-Line ''
    Bad $Problem.Exception.Message
    Add-Note $Problem.ScriptStackTrace
    if ($script:LogFile) { Say "紀錄在 $script:LogFile" }
    exit 1
}

# ---------- 檔案和設定 ----------
function New-Folder([string]$Path) { [void][IO.Directory]::CreateDirectory($Path) }
function Get-Size([string]$Path) { if (Test-Path -LiteralPath $Path -PathType Leaf) { (Get-Item -LiteralPath $Path).Length } else { [long]0 } }
function Read-Json([string]$Path) { ConvertFrom-Json ([IO.File]::ReadAllText($Path, $Utf8)) }
function Write-Json([string]$Path, $Data) {
    # 5.1 的 Set-Content 會在檔頭多塞記號，所以自己寫；先寫暫存檔再換，寫到一半斷電也不會壞掉。
    [IO.File]::WriteAllText("$Path.tmp", (ConvertTo-Json $Data -Depth 10), $Utf8)
    Move-Item -LiteralPath "$Path.tmp" -Destination $Path -Force
}
function Merge-Setting($Into, $From) {
    foreach ($p in $From.PSObject.Properties) {
        $old = $Into.PSObject.Properties[$p.Name]
        if ($old -and $old.Value -is [Management.Automation.PSCustomObject] -and $p.Value -is [Management.Automation.PSCustomObject]) { Merge-Setting $old.Value $p.Value }
        else { Add-Member -InputObject $Into -NotePropertyName $p.Name -NotePropertyValue $p.Value -Force }
    }
}
function Get-Setting {
    # 跟 home/config.py 同一套規則：預設值，再蓋上這台電腦自己的。
    $all = Read-Json ([IO.Path]::Combine($Root, 'home', 'config.default.json'))
    $mine = if ($env:SHOTDESK_CONFIG) { $env:SHOTDESK_CONFIG } else { [IO.Path]::Combine($Root, 'home', 'config.json') }
    if (Test-Path -LiteralPath $mine) { Merge-Setting $all (Read-Json $mine) }
    $all
}
function Get-Place([string]$Name, [string]$More = '') {
    # 用 .NET 組路徑，磁碟不存在時才不會像 Join-Path 一樣直接報錯。
    $p = [IO.Path]::Combine($Root, [Environment]::ExpandEnvironmentVariables([string]$Cfg.base), [string]$Cfg.paths.$Name)
    if ($More) { $p = [IO.Path]::Combine($p, $More) }
    if ($p -match '[*?]') { throw "路徑裡不能有 * 或 ?：$p" }      # 5.1 的 GetFullPath 遇到會直接報錯，新版的不會。這裡先擋，兩邊才測得一樣
    [IO.Path]::GetFullPath($p)
}
function Get-Sum($Rows, [string]$Field) {
    # 內建的加總遇到空清單會出錯，所以自己加。
    $n = 0.0
    foreach ($r in @($Rows)) { if ($r -and $r.PSObject.Properties[$Field]) { $n += $r.$Field } }
    $n
}
function Get-FreeGb([string]$Path) {
    try { [Math]::Floor((New-Object IO.DriveInfo ([IO.Path]::GetPathRoot($Path))).AvailableFreeSpace / 1e9) } catch { -1 }
}

# ---------- 在背景跑別的程式 ----------
function Format-Arg([string]$Text) {
    if ($Text -ne '' -and $Text -notmatch '[\s"]') { return $Text }
    '"' + (($Text -replace '(\\*)"', '$1$1\"') -replace '(\\+)$', '$1$1') + '"'
}
function Start-Quiet([string]$Exe, [string[]]$With = @(), [string]$In = '', [hashtable]$Vars = @{}) {
    # 不開新視窗，也不搶焦點。
    $i = New-Object Diagnostics.ProcessStartInfo
    $i.FileName = $Exe
    $i.Arguments = (@($With | ForEach-Object { Format-Arg $_ }) -join ' ')
    if ($In) { $i.WorkingDirectory = $In }
    foreach ($k in $Vars.Keys) { $i.EnvironmentVariables[$k] = [string]$Vars[$k] }
    $i.UseShellExecute = $false
    $i.CreateNoWindow = -not $HasWindow
    $i.RedirectStandardOutput = $true
    $i.RedirectStandardError = $true
    $i.StandardOutputEncoding = $Utf8
    $i.StandardErrorEncoding = $Utf8
    $p = [Diagnostics.Process]::Start($i)
    # 兩邊都要一直讀，不然輸出多的程式會卡住。
    Add-Member -InputObject $p -NotePropertyName OutTask -NotePropertyValue ($p.StandardOutput.ReadToEndAsync())
    Add-Member -InputObject $p -NotePropertyName ErrTask -NotePropertyValue ($p.StandardError.ReadToEndAsync())
    $p
}
function Invoke-Quiet([string]$Exe, [string[]]$With = @(), [string]$In = '', [hashtable]$Vars = @{}) {
    $p = Start-Quiet $Exe $With $In $Vars
    $p.WaitForExit()
    [pscustomobject]@{ Code = $p.ExitCode; Out = $p.OutTask.Result; Err = $p.ErrTask.Result }
}

# ---------- 這台電腦 ----------
function Get-Machine {
    $os = Get-CimInstance -ClassName Win32_OperatingSystem
    $sticks = @(Get-CimInstance -ClassName Win32_PhysicalMemory)
    $slots = (Get-CimInstance -ClassName Win32_PhysicalMemoryArray | Measure-Object -Property MemoryDevices -Sum).Sum
    [pscustomobject]@{
        Name = $os.Caption; Build = [int]$os.BuildNumber
        RamGb = [Math]::Round(($sticks | Measure-Object -Property Capacity -Sum).Sum / 1GB); Sticks = $sticks.Count; Slots = [int]$slots
        PageGb = [Math]::Round(($os.TotalVirtualMemorySize - $os.TotalVisibleMemorySize) / 1MB)
    }
}
function Get-Gpu {
    $cmd = Get-Command -Name 'nvidia-smi' -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $cmd) { return }
    $r = Invoke-Quiet $cmd.Source @('--query-gpu=index,name,uuid,memory.total,driver_version', '--format=csv,noheader,nounits')
    if ($r.Code -ne 0) { return }
    foreach ($line in ($r.Out -split "`r?`n")) {
        $c = @($line.Trim() -split '\s*,\s*')
        if ($c.Count -ge 5) { [pscustomobject]@{ Index = [int]$c[0]; Name = $c[1]; Id = $c[2]; Gb = [Math]::Round([double]$c[3] / 1024); Driver = $c[4] } }
    }
}
function Select-Gpu([string]$Name) {
    # 用名字找，不用編號。編號會因為插槽、驅動更新而變，名字和身分碼不會。
    @(Get-Gpu) | Where-Object { $_ -and $_.Name -like "*$Name*" } | Select-Object -First 1
}
function Test-Port([int]$Port) {
    @([Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners() | Where-Object { $_.Port -eq $Port }).Count -gt 0
}
function Get-Python([switch]$NoWindow) {
    Get-Place 'engine' ('python_embeded/' + $(if ($NoWindow) { 'pythonw.exe' } else { 'python.exe' }))
}

function Get-GpuVars($Gpu) {
    # 指定顯示卡只有這一招：把別張卡藏起來，程式就只看得到這一張。
    @{ CUDA_DEVICE_ORDER = 'PCI_BUS_ID'; CUDA_VISIBLE_DEVICES = $Gpu.Id }
}
$Native = @'
[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint flags);
[DllImport("kernel32.dll")] public static extern IntPtr GetStdHandle(int which);
[DllImport("kernel32.dll")] public static extern bool GetConsoleMode(IntPtr handle, out uint mode);
[DllImport("kernel32.dll")] public static extern bool SetConsoleMode(IntPtr handle, uint mode);
'@
function Set-Awake {
    # 抓大檔時不讓電腦睡著。只在這個程式活著的時候有效，不會改電源設定。
    if (-not $OnWindows) { return }
    if (-not ('Shotdesk.Power' -as [type])) { Add-Type -Namespace Shotdesk -Name Power -MemberDefinition $Native }
    [void][Shotdesk.Power]::SetThreadExecutionState([uint32]2147483649)
    # Windows 10 的黑視窗，滑鼠點到就會整個停住，要按一個鍵才繼續。整晚下載的時候不能這樣，先關掉這個視窗的「點一下就選字」
    $in = [Shotdesk.Power]::GetStdHandle(-10)
    [uint32]$mode = 0
    if ([Shotdesk.Power]::GetConsoleMode($in, [ref]$mode)) { [void][Shotdesk.Power]::SetConsoleMode($in, (Get-NoSelect $mode)) }
}
function Get-NoSelect([uint32]$Mode) {
    # 0x40 是「點一下就選字」，要一起給 0x80 才算數。
    if ($Mode -band 0x40) { $Mode -= 0x40 }
    [uint32]($Mode -bor 0x80)
}

# ---------- 下載 ----------
function Get-Sha([string]$Path) {
    $h = try { New-Object Security.Cryptography.SHA256Cng } catch { [Security.Cryptography.SHA256]::Create() }
    $s = New-Object IO.FileStream ($Path, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::Read, 4194304, [IO.FileOptions]::SequentialScan)
    try { (@($h.ComputeHash($s) | ForEach-Object { $_.ToString('x2') }) -join '') } finally { $s.Dispose(); $h.Dispose() }
}
function Get-Ledger {
    $f = Get-Place 'logs' 'have.json'
    if (Test-Path -LiteralPath $f) { Read-Json $f } else { New-Object PSObject }
}
function Set-Done([string]$Path, [string]$Sha) {
    $l = Get-Ledger
    Add-Member -InputObject $l -NotePropertyName $Path -NotePropertyValue ([pscustomobject]@{ bytes = (Get-Size $Path); sha256 = $Sha }) -Force
    New-Folder (Get-Place 'logs')
    Write-Json (Get-Place 'logs' 'have.json') $l
}
function Test-Done([string]$Path, [long]$Bytes, [string]$Sha) {
    $n = Get-Size $Path
    if (-not $n -or ($Bytes -and $n -ne $Bytes)) { return $false }
    if (-not $Sha) { return $true }
    $e = (Get-Ledger).PSObject.Properties[$Path]
    if ($e -and $e.Value.sha256 -eq $Sha -and $e.Value.bytes -eq $n) { return $true }
    Show-Line '  這個檔已經在了，核對一次檢查碼…'
    $same = (Get-Sha $Path) -eq $Sha
    Show-Line ''
    if ($same) { Set-Done $Path $Sha }
    $same
}
function Format-Time([double]$Seconds) {
    if ($Seconds -lt 90) { return ('{0:N0} 秒' -f $Seconds) }
    if ($Seconds -lt 5400) { return ('{0:N0} 分' -f ($Seconds / 60)) }
    '{0:N1} 小時' -f ($Seconds / 3600)
}
function Wait-Part([string]$Part) {
    # 上一次的下載如果還在背景寫同一個檔，兩邊一起寫會寫壞。等它放手，等不到就不要硬來。
    foreach ($try in 1..6) {
        if (-not (Test-Path -LiteralPath $Part)) { return }
        try { [IO.File]::Open($Part, [IO.FileMode]::Open, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None).Dispose(); return } catch { Start-Sleep -Seconds $RetryWait }
    }
    throw '上一次的下載還在背景跑。等它抓完，或重開機再執行一次，會從抓到的地方接著抓。'
}
function Save-Progress([string]$Name, [double]$Got, [double]$Bytes, [double]$Speed) {
    # 網頁靠這個檔看進度。剛好被別人開著寫不進去就算了，不能因為它把下載停掉。
    try { Write-Json (Get-Place 'logs' 'download.json') ([pscustomobject]@{ name = $Name; got = $Got; bytes = $Bytes; speed = [Math]::Round($Speed); at = (Get-Date -Format 's') }) } catch { Add-Note '進度檔這次沒寫進去' }
}
function Wait-Turn([string]$Url, [int]$Times) {
    # 對方說抓太快（429）。這不是斷線，等一分鐘就會再理我們；等了八次都這樣才放棄。
    $who = ([Uri]$Url).Host
    if ($Times -gt 8) { throw "$who 一直說抓太快。過半小時再執行一次，抓好的都還在。" }
    Show-Line "  $who 說抓太快了，等一分鐘再繼續…"
    Start-Sleep -Seconds $BusyWait
    Show-Line ''
}
function Receive-Part([string]$Url, [string]$Part, [long]$Bytes, [string]$Name, [string]$Page = '') {
    # 斷線就從斷掉的地方接著抓。連續六次都沒有前進才放棄。
    Wait-Part $Part
    $stuck = 0
    $busy = 0
    while ($true) {
        $had = Get-Size $Part
        if ($Bytes -and $had -gt $Bytes) { Remove-Item -LiteralPath $Part; $had = 0 }
        if ($Bytes -and $had -eq $Bytes) { return }
        $p = Start-Quiet $Curl @('-L', '--fail', '-sS', '-C', '-', '--connect-timeout', '30', '--speed-limit', '20480', '--speed-time', '60', '-w', '%{http_code}', '-o', $Part, $Url)
        $began = Get-Date
        $told = [DateTime]::MinValue
        while (-not $p.WaitForExit(500)) {
            $now = Get-Size $Part
            $sec = ((Get-Date) - $began).TotalSeconds
            $speed = if ($sec -gt 2) { ($now - $had) / $sec } else { 0 }
            $left = if ($Bytes -and $speed -gt 1000) { '剩 ' + (Format-Time (($Bytes - $now) / $speed)) } else { '' }
            if ($Bytes) { Show-Line ('  {0}　{1:N2} / {2:N2} GB　每秒 {3:N0} MB　{4}' -f $Name, ($now / 1e9), ($Bytes / 1e9), ($speed / 1e6), $left) }
            if (((Get-Date) - $told).TotalSeconds -gt 5) {
                $told = Get-Date
                Save-Progress $Name $now $Bytes $speed
            }
        }
        $p.WaitForExit()
        $http = $p.OutTask.Result.Trim()
        $now = Get-Size $Part
        Show-Line ''
        if ($p.ExitCode -eq 0) {
            if ($Bytes -and $now -ne $Bytes) { throw "「$Name」抓完的大小跟清單不一樣（$now，應該是 $Bytes）。來源可能換過檔案，先停下來不要用。" }
            return
        }
        Add-Note ("斷線：$Name curl=$($p.ExitCode) http=$http 已經有 $now　" + $p.ErrTask.Result.Trim())
        if ($http -eq '401' -or $http -eq '403') {
            $file = (Split-Path -Leaf $Part) -replace '\.part$', ''
            throw "「$Name」要登入才能抓。用瀏覽器打開 $(if ($Page) { $Page } else { $Url })，登入、看過條款按同意，把 $file 抓下來放進 $(Split-Path -Parent $Part)，再執行一次就會核對它。"
        }
        if ($http -eq '404') { throw "「$Name」的網址不見了：$Url" }
        if ($http -eq '429') { $busy++; Wait-Turn $Url $busy; continue }
        if ($p.ExitCode -eq 33) { Remove-Item -LiteralPath $Part; $now = 0 }      # 對方不給接續，只能重抓
        if ($now -gt $had) { $stuck = 0 } else { $stuck++ }
        if ($stuck -ge 6) { throw "「$Name」一直連不上。檢查網路後再執行一次，會從這裡接著抓。" }
        Start-Sleep -Seconds ([Math]::Min(60, $RetryWait * [Math]::Pow(2, $stuck)))
    }
}
$RetryWait = 3
$BusyWait = 60
function Get-File([string]$Url, [string]$To, [long]$Bytes, [string]$Sha, [string]$Name, [string]$Page = '') {
    # 回傳 had＝本來就有，new＝剛抓好。檢查碼對不上的檔案不會留下來。
    if (Test-Done $To $Bytes $Sha) { return 'had' }
    New-Folder (Split-Path -Parent $To)
    foreach ($round in 1, 2) {
        try { Receive-Part $Url "$To.part" $Bytes $Name $Page } catch { if (Get-Size $To) { throw "$($_.Exception.Message)現在放著的那個不對，大小或檢查碼不合。" } else { throw } }
        if (-not $Sha) { break }
        Show-Line "  $Name　核對檢查碼，大檔要一兩分鐘…"
        $same = (Get-Sha "$To.part") -eq $Sha
        Show-Line ''
        if ($same) { break }
        Remove-Item -LiteralPath "$To.part"
        if ($round -eq 2) { throw "「$Name」抓了兩次，都跟官方的檢查碼對不上。先停下來，不要用。" }
        Warn "$Name 的檢查碼對不上，重抓一次"
    }
    Move-Item -LiteralPath "$To.part" -Destination $To -Force
    Set-Done $To $Sha
    'new'
}

# ---------- 解壓縮 ----------
function Expand-Pack([string]$Pack, [string]$Kind, [string]$Into) {
    if ($Kind -eq '7z') {
        $r = Invoke-Quiet (Get-Place 'tools' '7zr.exe') @('x', '-y', '-bd', "-o$Into", $Pack)
        if ($r.Code -ne 0) { throw "解壓縮失敗：$($r.Err.Trim())" }
    } else {
        Add-Type -AssemblyName System.IO.Compression.FileSystem      # 內建的 Expand-Archive 太慢
        [IO.Compression.ZipFile]::ExtractToDirectory($Pack, $Into)
    }
}
function Wait-Free([scriptblock]$Do) {
    # 剛解開的檔案常被防毒軟體抓著掃，這時候改名會被擋，等一下再試就好。
    foreach ($try in 1..20) { try { & $Do; return } catch { if ($try -eq 20) { throw }; Start-Sleep -Seconds $RetryWait } }
}
function Install-Pack([string]$Pack, [string]$Kind, [string]$Inside, [string]$To) {
    # 先解到旁邊，確定好了才換上去；舊的改名留著，出事可以換回來。
    if (Test-Path -LiteralPath "$To.new") { Wait-Free { Remove-Item -LiteralPath "$To.new" -Recurse -Force } }
    Expand-Pack $Pack $Kind "$To.new"
    $from = if ($Inside) { [IO.Path]::Combine("$To.new", $Inside) } else { "$To.new" }
    if (-not (Test-Path -LiteralPath $from)) { throw "壓縮檔裡找不到 $Inside，內容可能改過了。" }
    if (Test-Path -LiteralPath $To) {
        if (Test-Path -LiteralPath "$To.old") { Wait-Free { Remove-Item -LiteralPath "$To.old" -Recurse -Force } }
        Wait-Free { Move-Item -LiteralPath $To -Destination "$To.old" }
    }
    Wait-Free { Move-Item -LiteralPath $from -Destination $To }
    if ($Inside) { Wait-Free { Remove-Item -LiteralPath "$To.new" -Recurse -Force } }
}

# ---------- 主機程式 ----------
function Get-HomeUrl { 'http://127.0.0.1:{0}' -f $Cfg.server.port }
function Get-Key {
    $f = [IO.Path]::Combine($Root, 'home', 'key.txt')
    if (Test-Path -LiteralPath $f) { [IO.File]::ReadAllText($f, $Utf8).Trim([char]0xFEFF, ' ', "`r", "`n") } else { '' }
}
function Send-Home([string]$Do, [string]$Path) {
    # 跟主機程式講一句話。沒在跑、或那個連接埠是別人的，就回 $null。
    $r = Invoke-Quiet $Curl @('-sS', '--noproxy', '*', '-m', '15', '-X', $Do, '-H', "X-Key: $(Get-Key)", "$(Get-HomeUrl)$Path")
    if ($r.Code -ne 0 -or -not $r.Out.Trim()) { return $null }
    $data = try { ConvertFrom-Json $r.Out } catch { $null }
    if ($data -and ($data.PSObject.Properties['device'] -or $data.PSObject.Properties['ok'])) { $data }
}
function Get-Home { Send-Home 'GET' '/api/sync' }
function Get-HomeProcess {
    # 只認我們自己開的那一個：編號要對，而且真的是這個資料夾裡的 Python。
    $f = Get-Place 'logs' 'home.pid'
    if (-not (Test-Path -LiteralPath $f)) { return }
    $p = Get-Process -Id ([int][IO.File]::ReadAllText($f)) -ErrorAction SilentlyContinue
    if ($p -and $p.Path -and (Split-Path -Parent $p.Path) -eq (Split-Path -Parent (Get-Python))) { $p }
}
function Get-Tail([string]$Path, [int]$Count) {
    # 讀最後幾行。對方還在寫也讀得到，一般的讀法會被擋。
    if (-not (Test-Path -LiteralPath $Path)) { return }
    $s = New-Object IO.FileStream ($Path, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::ReadWrite)
    try {
        [void]$s.Seek([Math]::Max(0, $s.Length - 8192), [IO.SeekOrigin]::Begin)
        $text = (New-Object IO.StreamReader ($s, $Utf8)).ReadToEnd()
    } finally { $s.Dispose() }
    @($text -split "`r?`n" | Where-Object { $_.Trim() }) | Select-Object -Last $Count
}
function Start-Home {
    # 在背景開，沒有視窗，關掉這個視窗它也會繼續跑。
    $py = Get-Python -NoWindow
    if (-not (Test-Path -LiteralPath $py)) { throw '工具還沒裝。先點「2 安裝工具」。' }
    if (Test-Port $Cfg.server.port) { throw "連接埠 $($Cfg.server.port) 被別的程式佔住了。重開機再試，或在 home\config.json 把 server.port 換一個號碼。" }
    $log = Get-Place 'logs' 'home.log'
    $main = [IO.Path]::Combine($Root, 'home', 'main.py')
    $began = Get-Date
    $i = New-Object Diagnostics.ProcessStartInfo
    $i.FileName = $py
    $i.Arguments = "-s -X utf8 $(Format-Arg $main)"
    $i.WorkingDirectory = $Root
    $i.UseShellExecute = $OnWindows                       # 這樣開才不會跟這個視窗綁在一起
    if ($OnWindows) { $i.WindowStyle = 'Hidden' }
    $p = [Diagnostics.Process]::Start($i)
    foreach ($n in 1..120) {
        if (Get-Home) { return }
        if ($p.HasExited) { break }
        Start-Sleep -Milliseconds 500
    }
    # 開不起來：有紀錄就給紀錄，連紀錄都還沒有，就換一個會講話的 Python 問原因
    $why = if ((Test-Path -LiteralPath $log) -and (Get-Item -LiteralPath $log).LastWriteTime -ge $began) { @(Get-Tail $log 6) }
    else { $r = Invoke-Quiet (Get-Python) @('-s', '-X', 'utf8', $main, '--selftest') $Root; @($r.Err.Trim() -split "`r?`n") | Select-Object -Last 3 }
    if (-not $p.HasExited) { $p.Kill() }
    foreach ($w in $why) { Say "      $w" }
    throw '主機程式開不起來，上面是它最後講的話。'
}
function Stop-Home {
    # 先好好講，讓它把模型收掉、資料存好。一分鐘還沒走才硬關，而且只關我們自己開的。
    $mine = Get-HomeProcess
    [void](Send-Home 'POST' '/api/quit')
    foreach ($n in 1..120) {
        if (-not (Test-Port $Cfg.server.port) -and (-not $mine -or $mine.HasExited)) { return }
        Start-Sleep -Milliseconds 500
    }
    if ($mine -and -not $mine.HasExited) { Add-Note "一分鐘沒走，硬關 $($mine.Id)"; $mine.Kill(); [void]$mine.WaitForExit(10000) }
    if (Test-Port $Cfg.server.port) { throw '關不掉。重開機就會停。' }
}
function Get-Shortcut { if ($OnWindows) { [IO.Path]::Combine([Environment]::GetFolderPath('Startup'), 'Shotdesk.lnk') } else { Get-Place 'logs' 'Shotdesk.lnk' } }
function Set-AtLogin([bool]$On) {
    # 登入 Windows 就在背景開。只是在「啟動」資料夾放一個捷徑，不改系統設定；刪掉捷徑就沒了。
    $link = Get-Shortcut
    if (-not $On) { if (Test-Path -LiteralPath $link) { Remove-Item -LiteralPath $link }; return }
    if (-not $OnWindows) { [IO.File]::WriteAllText($link, 'test'); return }
    $l = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
    $l.TargetPath = Get-Python -NoWindow
    $l.Arguments = "-s -X utf8 $(Format-Arg ([IO.Path]::Combine($Root, 'home', 'main.py')))"
    $l.WorkingDirectory = $Root
    $l.Description = 'Shotdesk'
    $l.Save()
}

$Cfg = Get-Setting
