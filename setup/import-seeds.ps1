# 把資料夾，或整個壓縮檔（zip），拖到「匯入角色.cmd」或「匯入空景.cmd」上：先檢查，沒有大問題才匯入。裡面是角色還是空景，程式自己認。
# 一次拖好幾包也可以，先後不用管；解開過的、還沒解開的放在同一個資料夾，拖那個資料夾也行。有哪幾包、照什麼順序，由 home/seeds.py 的 plan 認。
. "$PSScriptRoot/lib.ps1"
trap { Stop-Nicely $_ }
$py = Get-Python
if (-not (Test-Path -LiteralPath $py)) { Bad '工具還沒裝。先點「2 安裝工具」'; exit 2 }
if (-not $args) { Bad '把放圖的資料夾，或整個壓縮檔（zip），用滑鼠拖到「匯入角色」或「匯入空景」這個檔案上面放開'; exit 1 }

$run = [IO.Path]::Combine($Root, 'home', 'seeds.py')
$box = Get-Place 'data' 'tmp/unpack'
function Clear-Box { if (Test-Path -LiteralPath $box) { Wait-Free { Remove-Item -LiteralPath $box -Recurse -Force } } }
function Open-Pack([string]$Path, [int]$No) {
    # 資料夾直接用；壓縮檔先解開到旁邊，做完會清掉。
    if (Test-Path -LiteralPath $Path -PathType Container) { return $Path.TrimEnd('\') }
    $name = [IO.Path]::GetFileName($Path)
    if ([IO.Path]::GetExtension($Path) -ne '.zip') { throw "「$name」不是資料夾，也不是 zip，讀不了。" }
    Say "先解開 $name"
    $to = [IO.Path]::Combine($box, [string]$No)
    New-Folder $to
    try { Expand-Pack $Path 'zip' $to } catch { Add-Note $_.Exception.Message; throw "「$name」打不開，可能沒有下載完整。重新下載一次再拖。" }
    $to
}
function Get-Zips([string]$In) {
    # 拖進來的是資料夾，裡面還有沒解開的 zip：看起來是角色、空景、聲音的才動，不會去解「下載」資料夾裡不相干的東西。已經解開的（旁邊有同名的資料夾）不用再解一次。
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $odd = @(); $torn = @()
    foreach ($z in @([IO.Directory]::GetFiles($In) | Where-Object { [IO.Path]::GetExtension($_) -eq '.zip' } | Sort-Object)) {
        if (Test-Path -LiteralPath ($z -replace '\.zip$', '') -PathType Container) { continue }
        $ours = $false
        try {
            $pack = [IO.Compression.ZipFile]::OpenRead($z)
            try { $ours = @($pack.Entries | Where-Object { $_.Name -match '^(people.*\.csv|cams\.json|服裝.*\.csv|英文對照.*\.csv|[FM]\d{3}.*\.wav)$' }).Count -gt 0 } finally { $pack.Dispose() }
        } catch { Add-Note $_.Exception.Message; $torn += [IO.Path]::GetFileName($z); continue }
        if ($ours) { $z } else { $odd += [IO.Path]::GetFileName($z) }
    }
    if ($torn.Count) { Warn "這幾個 zip 打不開，可能沒有下載完整，沒有動：$($torn -join '、')。重新下載一次再拖。" }
    if ($odd.Count) { Warn "這個資料夾裡有 $($odd.Count) 個 zip 看起來不是角色也不是空景，沒有動：$($odd -join '、')" }
}

$code = 0
try {
    Clear-Box
    $tops = @(foreach ($one in $args) { $one; if (Test-Path -LiteralPath $one -PathType Container) { Get-Zips $one } })
    $n = 0
    $dirs = @(foreach ($one in $tops) { $n += 1; Open-Pack $one $n })
    $r = Invoke-Quiet $py (@('-s', '-X', 'utf8', $run, 'plan') + $dirs) $Root
    if ($r.Code -ne 0) { throw $r.Err.Trim() }
    $packs = @(foreach ($line in @($r.Out.Trim() -split "`r?`n" | Where-Object { $_ })) {
        $which, $at = $line -split '\|', 2
        [pscustomobject]@{ Name = [IO.Path]::GetFileName($at); At = $at; Which = [int]$which }
    })
    foreach ($p in $packs) {      # 從 zip 解開的，講他認得的那個檔名。一個 zip 裡面有好幾包的，講裡面資料夾的名字，不然每一行都長一樣
        $zip = $tops[$p.Which].TrimEnd('\'); $open = $dirs[$p.Which]
        if ($open -ne $zip -and ($p.At -eq $open -or @($packs | Where-Object { $_.Which -eq $p.Which }).Count -eq 1)) { $p.Name = [IO.Path]::GetFileName($zip) }
    }
    # 好幾包：先把順序列給他看，問一次就做到底。一包卡住不影響別包，最後講清楚哪幾包沒有進去。
    $n = 0; $many = $packs.Count -gt 1; $left = @(); $skip = @()
    if ($many) {
        Say ''
        Say "一共 $($packs.Count) 包，照這個順序匯入："
        foreach ($p in $packs) { $n += 1; Say "  $n. $($p.Name)" }
        Say ''
        [void](Read-Host '按 Enter 全部匯入，不要的話直接關掉視窗')
        $n = 0
    }
    foreach ($p in $packs) {
        $n += 1
        $rest = @($packs | Where-Object { $_.At -ne $p.At } | ForEach-Object { $_.At })      # 同一批的其他包：一個場景拆成兩包給的時候，才不會說缺了另一包有的
        if ($many) { Say ''; Say "第 $n 包，共 $($packs.Count) 包：$($p.Name)" }
        $told = @()
        foreach ($do in 'check', 'import') {
            $r = Invoke-Quiet $py (@('-s', '-X', 'utf8', $run, $do, $p.At) + $rest) $Root
            $lines = @($r.Out.Trim() -split "`r?`n")
            Say (@($lines | Where-Object { $told -notcontains $_ }) -join "`r`n").Trim()      # 檢查的時候講過的，匯入就不再講一遍
            $told = $lines
            if ($r.Err.Trim()) { Say $r.Err.Trim() }
            if ($r.Code -ne 0) { $code = $r.Code; $left += $p.Name; break }
            if ($do -eq 'import') { continue }
            if (-not $many) { Say ''; [void](Read-Host '按 Enter 開始匯入，不要的話直接關掉視窗') }
            elseif (@($lines -match '先不要匯入').Count) {            # 會改到他定好的身材：這種要他當場決定
                Say ''
                if ((Read-Host '這一包要匯入嗎？要就按 Enter，不要就打 N 再按 Enter') -match '^\s*[nＮｎ]') { $skip += $p.Name; break }
            }
        }
    }
    if ($many) {
        Say ''
        if ($skip.Count) { Say "你選了不匯入：$($skip -join '、')" }
        if ($left.Count) { Warn "這幾包沒有匯入：$($left -join '、')。原因寫在上面，處理好再拖這幾包就好" }
        else { Good "$($packs.Count - $skip.Count) 包都匯入好了" }
    }
} finally { Clear-Box }
exit $code
