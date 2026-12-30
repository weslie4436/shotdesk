# 下載模型。可以一直重複執行：抓好的會跳過，斷掉的會接著抓。
#   -Set turbo,flash  只抓這幾組    -List  只看清單    -Status  看抓到哪了
#   -Yes              不問就開始，抓「一定要」的和你選的    -Background  在背景抓，不開視窗
# 有哪些模型、你選了哪顆、要用到哪些檔，都去問 home/models.py，跟主機、網頁看的是同一份。這裡只管抓。
param([string]$Set = '', [switch]$List, [switch]$Status, [switch]$Yes, [switch]$Background)
. "$PSScriptRoot/lib.ps1"
trap { Stop-Nicely $_ }

function Invoke-Model([string[]]$With) {
    $r = Invoke-Quiet $Python (@('-s', '-X', 'utf8', [IO.Path]::Combine($Root, 'home', 'models.py')) + $With) '' @{ HF_ENDPOINT = $HubSite }
    if ($r.Code -ne 0) { Add-Note $r.Err; throw "讀不到模型清單或設定檔。把這個紀錄檔給我看。$(@($r.Err.Trim() -split "`n")[-1])" }
    ConvertFrom-Json $r.Out
}
function Show-List { foreach ($t in (Invoke-Model @('show')).lines) { Say $t }; Say '' }
function Read-Choice {
    # 問你要換哪顆、要加抓哪些。打錯、或問到一半說不要，就再問一次。回傳要加抓的代號。
    $more = @()
    while ($true) {
        $text = [string](Read-Host '直接按 Enter 就開始抓。要換別顆、要加抓，打代號；清單上沒有的，貼檔案網址或 Ollama 的名字')
        if (-not $text.Trim()) { return $more }
        $got = Invoke-Model @('take', $text)
        $more += @($got.sets)
        $again = @($got.bad).Count -gt 0
        foreach ($t in @($got.say)) { Good $t }
        foreach ($q in @($got.ask)) {
            Say "  $($q.text) 要放在哪個位子？"
            $k = 0
            foreach ($p in @($q.seats)) { $k++; Say "    $k　$($p.name)" }
            $pick = @([string](Read-Host '打號碼，可以好幾個，用逗號隔開。不要就按 Enter') -split '[,，\s]+' | Where-Object { $_ -match '^\d$' -and [int]$_ -ge 1 -and [int]$_ -le $k })
            if (-not $pick.Count) { $again = $true }
            foreach ($n in $pick) {
                $r = Invoke-Model @('choose', @($q.seats)[[int]$n - 1].key, $q.text)
                if ($r.bad) { Bad $r.bad; $again = $true } else { Good $r.say }
            }
        }
        foreach ($t in @($got.bad)) { Bad $t }
        if (-not $again) { return $more }
    }
}
function Get-Part([string]$Path) { @($Path -split '/' | ForEach-Object { [Uri]::EscapeDataString($_) }) -join '/' }
function Get-Tree([string]$Repo, [string]$Rev, [string]$Folder) {
    # 問 Hugging Face 這個資料夾裡每個檔的確切大小和檢查碼。
    $url = "$HubSite/api/models/$Repo/tree/$(Get-Part $Rev)" + $(if ($Folder) { '/' + (Get-Part $Folder) } else { '' })
    $bad = 0
    $busy = 0
    while ($bad -lt 3) {
        $r = Invoke-Quiet $Curl @('-sSL', '-m', '60', '-w', "`n%{http_code}", $url)
        $cut = $r.Out.LastIndexOf("`n")
        $http = if ($cut -ge 0) { $r.Out.Substring($cut + 1).Trim() } else { '' }
        if ($http -eq '200') { $data = ConvertFrom-Json $r.Out.Substring(0, $cut); foreach ($d in $data) { $d }; return }
        Add-Note "查 $url 失敗：curl=$($r.Code) http=$http $($r.Err.Trim())"
        if ($http -eq '401' -or $http -eq '403') { throw "要先登入 Hugging Face 才看得到：$HubSite/$Repo" }
        if ($http -eq '404') { throw "來源頁不見了：$HubSite/$Repo" }
        if ($http -eq '429') { $busy++; Wait-Turn $url $busy; continue }
        $bad++
        Start-Sleep -Seconds ($RetryWait * $bad)
    }
    throw "問不到 $Repo 的檔案清單，檢查網路後再執行一次。"
}
function Find-File($File) {
    # 把清單上的一行變成真的要抓的檔案（網址、大小、檢查碼、放哪裡）。
    if ($File.url) { return [pscustomobject]@{ Url = $File.url; To = [IO.Path]::Combine($File.to, $File.name); Bytes = [long]$File.bytes; Sha = $File.sha256; Name = $File.what; Page = $File.url } }
    $folder = if ($File.path.Contains('/')) { $File.path.Substring(0, $File.path.LastIndexOf('/')) } else { '' }
    $hit = @(Get-Tree $File.repo $File.rev $folder | Where-Object { $_.type -eq 'file' -and $(if ($File.path) { $_.path -ceq $File.path } else { $_.path -like $File.match }) })
    if (-not $hit.Count) { throw "$HubSite/$($File.repo) 裡找不到這個檔案，可能改名了。" }
    foreach ($h in $hit) {
        $lfs = $h.PSObject.Properties['lfs']
        if (-not $lfs) { throw "沒有附檢查碼，先不抓：$HubSite/$($File.repo)" }
        [pscustomobject]@{
            Url = "$HubSite/$($File.repo)/resolve/$(Get-Part $File.rev)/$(Get-Part $h.path)"
            To = [IO.Path]::Combine($File.to, $(if ($File.name) { $File.name } else { ($h.path -split '/')[-1] }))
            Bytes = [long]$lfs.Value.size; Sha = $lfs.Value.oid; Name = $File.what; Page = "$HubSite/$($File.repo)"
        }
    }
}
function Install-Node($Node) {
    # 有些模型要靠外掛才跑得動。照固定版本抓，放在引擎資料夾外面，引擎本身保持原廠的樣子。
    $to = Get-Place 'work' ([IO.Path]::Combine('custom_nodes', $Node.name))
    $tag = [IO.Path]::Combine($to, 'installed-version.txt')
    if ((Get-Size $tag) -and [IO.File]::ReadAllText($tag, $Utf8) -eq $Node.commit) { return 'had' }
    $pack = Get-Place 'tools' "_download/$($Node.name).zip"
    New-Folder (Split-Path -Parent $pack)
    New-Folder (Split-Path -Parent $to)
    if (Test-Path -LiteralPath $pack) { Remove-Item -LiteralPath $pack }
    Receive-Part "$CodeSite/$($Node.repo)/archive/$($Node.commit).zip" $pack 0 $Node.name
    Install-Pack $pack 'zip' "$(($Node.repo -split '/')[-1])-$($Node.commit)" $to
    Remove-Item -LiteralPath $pack
    foreach ($k in @($Node.pip)) {
        $r = Invoke-Quiet $Python @('-s', '-m', 'pip', 'install', '--no-deps', '--no-warn-script-location', '--disable-pip-version-check', $k)
        if ($r.Code -ne 0) { Add-Note $r.Err; throw "外掛 $($Node.name) 要用的 $k 裝不起來。" }
    }
    [IO.File]::WriteAllText($tag, $Node.commit, $Utf8)
    'new'
}
function Receive-Ollama([string]$Name) {
    # 用自己的連接埠和資料夾，不會動到你其他專案的 Ollama。
    $at = '127.0.0.1:' + $Cfg.writer.port
    $store = Get-Place 'models' 'ollama'
    New-Folder $store
    $srv = Start-Quiet (Get-Place 'tools' 'ollama/ollama.exe') @('serve') '' @{ OLLAMA_HOST = $at; OLLAMA_MODELS = $store }
    try {
        foreach ($i in 1..40) {
            $r = Invoke-Quiet $Curl @('-sS', '-m', '3', '-o', $Nowhere, '-w', '%{http_code}', "http://$at/api/version")
            if ($r.Out -eq '200') { break }
            if ($srv.HasExited -or $i -eq 40) { throw '本地副導的程式開不起來。' }
            Start-Sleep -Milliseconds 500
        }
        $log = Get-Place 'logs' 'ollama-pull.txt'
        $ask = Get-Place 'logs' 'ollama-ask.json'
        [IO.File]::WriteAllText($ask, "{`"model`":`"$Name`"}", $Utf8)
        foreach ($try in 1..6) {
            [IO.File]::WriteAllText($log, '')
            $p = Start-Quiet $Curl @('-sSN', '-X', 'POST', '-H', 'Content-Type: application/json', '-d', "@$ask", '-o', $log, "http://$at/api/pull")
            while (-not $p.WaitForExit(700)) {
                $now = Read-Tail $log
                if ($now -and $now.PSObject.Properties['total'] -and $now.PSObject.Properties['completed']) {
                    Show-Line ('  {0}　{1:N2} / {2:N2} GB' -f $Name, ($now.completed / 1e9), ($now.total / 1e9))
                    Save-Progress $Name $now.completed $now.total 0
                }
            }
            Show-Line ''
            $end = Read-Tail $log
            if ($end -and $end.PSObject.Properties['status'] -and $end.status -eq 'success') { return }
            Add-Note ('副導下載中斷：' + $(if ($end) { ConvertTo-Json $end -Compress } else { $p.ErrTask.Result.Trim() }))
            Start-Sleep -Seconds ($RetryWait * $try)
        }
        throw "$Name 抓不完。檢查名字有沒有打錯、網路通不通，再執行一次會接著抓。"
    } finally { if (-not $srv.HasExited) { $srv.Kill() } }
}
function Read-Tail([string]$Path) {
    # 最後一筆看得懂的進度。寫到一半的那行看不懂就跳過。
    $lines = @(Get-Tail $Path 40)
    for ($i = $lines.Count - 1; $i -ge 0; $i--) { try { return (ConvertFrom-Json $lines[$i]) } catch { continue } }
}

$Python = Get-Python
if (-not (Test-Path -LiteralPath $Python)) { Bad '先點「2 安裝工具」，這一步要用到它裝的 Python'; exit 1 }
if ($List) { Show-List; exit 0 }
if ($Status) {
    $f = Get-Place 'logs' 'download.json'
    if (Test-Path -LiteralPath $f) { $d = Read-Json $f; Say ('最後一次更新 {0}：{1}　{2:N2} / {3:N2} GB　每秒 {4:N0} MB' -f $d.at, $d.name, ($d.got / 1e9), ($d.bytes / 1e9), ($d.speed / 1e6)); Say '' }
    Show-List
    exit 0
}
if ($Background) {
    $line = "-NoLogo -NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Yes" + $(if ($Set) { " -Set $Set" } else { '' })
    Start-Process -FilePath (Get-Process -Id $PID).Path -ArgumentList $line -WindowStyle Hidden
    Say '開始在背景下載。要看進度，再執行一次加上 -Status。'
    exit 0
}

Open-Note 'models'
New-Folder (Get-Place 'logs')
try { $lock = [IO.File]::Open((Get-Place 'logs' 'download.lock'), [IO.FileMode]::OpenOrCreate, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None) }
catch { Bad '已經有一個下載在跑了'; exit 1 }
$ask = if ($Set) { @('only') + @($Set -split '[,，\s]+' | Where-Object { $_ }) } else {
    $more = @()
    if (-not $Yes) { Show-List; $more = @(Read-Choice) }
    @('need') + $more
}
Set-Awake

$trouble = @(); $seen = @{}
foreach ($round in 1, 2) {
    # 自己指定的靜圖模型，抓下來看了檔頭才知道要配哪些零件，所以抓完再問一次還缺什麼
    $want = Invoke-Model $ask
    foreach ($t in @($want.bad)) { if (-not $seen[$t]) { $seen[$t] = 1; Bad $t; $trouble += $t } }
    $new = @($want.files | Where-Object { $_ -and -not $seen[$_.key] })
    if (-not $new.Count) { break }
    foreach ($f in $new) { $seen[$f.key] = 1 }

    # 先全部問過大小，確定硬碟放得下再開始
    $jobs = @(); $pull = @()
    foreach ($f in $new) {
        if ($f.ollama) { if ($f.have) { Good "$($f.what)，已經有了" } else { $pull += $f }; continue }
        try { $jobs += @(Find-File $f) } catch { Bad "$($f.what)：$($_.Exception.Message)"; $trouble += $f.what }
    }
    $left = 0
    foreach ($j in $jobs) { $n = Get-Size $j.To; if ($n -ne $j.Bytes) { $left += $j.Bytes - (Get-Size "$($j.To).part") } }
    $need = [Math]::Ceiling($left / 1e9 + (Get-Sum $pull 'gb'))
    $free = Get-FreeGb (Get-Place 'models')
    Say ('還要下載 {0} GB，硬碟剩 {1} GB。' -f $need, $free)
    if ($need -gt 0 -and $free -lt $need + 20) { Bad '硬碟不夠。要再留至少 20 GB 給影片，先清出空間'; exit 1 }

    foreach ($j in $jobs) {
        try {
            $how = Get-File $j.Url $j.To $j.Bytes $j.Sha $j.Name $j.Page
            Good ("$($j.Name)　$(($j.To -split '[\\/]')[-1])" + $(if ($how -eq 'had') { '　本來就有，核對過了' } else { '　抓好，檢查碼相符' }))
        } catch { Bad $_.Exception.Message; $trouble += $j.Name }
    }
    foreach ($f in $pull) { try { Receive-Ollama $f.ollama; Good "$($f.what)　抓好" } catch { Bad $_.Exception.Message; $trouble += $f.what } }
}
foreach ($n in @((Read-Json "$PSScriptRoot/tools.json").nodes | Where-Object { $want.sets -contains $_.set })) {
    try { $how = Install-Node $n; Good ("外掛 $($n.name)" + $(if ($how -eq 'had') { '，已經裝好' } else { '　裝好了' })) }
    catch { Bad $_.Exception.Message; $trouble += $n.name }
}
$lock.Dispose()

Say ''
if ($trouble.Count) { Say "有 $($trouble.Count) 個沒弄好，原因在上面。其他的都留著，處理好再執行一次就會接著抓。" } else { Say '要的模型都在了。' }
Say "紀錄在 $LogFile"
exit $trouble.Count
