# 把資料夾，或整個壓縮檔（zip），拖到「匯入角色.cmd」或「匯入空景.cmd」上：先檢查，沒有大問題才匯入。裡面是角色還是空景，程式自己認。
# 一次拖好幾包也可以：有人物表的先做，聲音那種小包要等人都在了才對得上。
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
function Test-People([string]$At) {
    foreach ($d in @($At) + [IO.Directory]::GetDirectories($At)) { if (Test-Path -LiteralPath ([IO.Path]::Combine($d, 'people.csv'))) { return $true } }
    $false
}

$code = 0
try {
    Clear-Box
    $n = 0
    $packs = @(foreach ($one in $args) {
        $n += 1
        $at = Open-Pack $one $n
        [pscustomobject]@{ Name = [IO.Path]::GetFileName($one.TrimEnd('\')); At = $at; Late = -not (Test-People $at) }
    })
    $packs = @($packs | Sort-Object Late)
    $n = 0
    foreach ($p in $packs) {
        $n += 1
        if ($packs.Count -gt 1) { Say ''; Say "第 $n 包，共 $($packs.Count) 包：$($p.Name)" }
        $told = @()
        foreach ($do in 'check', 'import') {
            $r = Invoke-Quiet $py @('-s', '-X', 'utf8', $run, $do, $p.At) $Root
            $lines = @($r.Out.Trim() -replace '要匯入就把 check 換成 import。' -split "`r?`n")
            Say (@($lines | Where-Object { $told -notcontains $_ }) -join "`r`n").Trim()      # 檢查的時候講過的，匯入就不再講一遍
            $told = $lines
            if ($r.Err.Trim()) { Say $r.Err.Trim() }
            $code = $r.Code
            if ($code -ne 0) { break }
            if ($do -eq 'check') { Say ''; [void](Read-Host '按 Enter 開始匯入，不要的話直接關掉視窗') }
        }
        if ($code -ne 0) {
            if ($n -lt $packs.Count) { Warn "後面 $($packs.Count - $n) 包先不動。這一包處理好，再一起拖一次" }
            break
        }
    }
} finally { Clear-Box }
exit $code
