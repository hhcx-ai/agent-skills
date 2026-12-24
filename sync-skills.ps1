# sync-skills.ps1 — 自建 skill 双端同步与体检
#
# 作用：把仓库里的 skills/ 拉到最新，并检查每个宿主目录里的 skill 是不是
#       指回仓库的 junction（目录联接），或与仓库内容一致。
#
# 为什么有两个模式：
#   Junction —— 宿主只是加载目录，不会自己改写（.agents\skills、.workbuddy\skills、
#               Doubao\skills）。用链接，仓库改完立即生效，零副本。
#   Mirror   —— 客户端会托管并回写该目录（workspace\.user_skills 是豆包会话级技能目录，
#               曾被客户端成体系地重写）。这里放实体副本，由本脚本单向从仓库覆盖。
#               好处是客户端怎么折腾都碰不到仓库真身。
#
# 教训：Windows 的 junction 对"删目录"是透明的。任何 Remove-Item -Recurse 落在链接上，
#       删的是仓库里的真文件。所以本脚本删除一律走 rmdir，且删除前二次确认不是仓库内路径。
#
# 用法：
#   powershell -ExecutionPolicy Bypass -File sync-skills.ps1          # 拉取 + 体检
#   powershell -ExecutionPolicy Bypass -File sync-skills.ps1 -NoPull   # 只体检
#   powershell -ExecutionPolicy Bypass -File sync-skills.ps1 -Fix      # 体检并补齐/纠正/镜像

param(
  [switch]$NoPull,
  [switch]$Fix
)

$ErrorActionPreference = 'Stop'
$Repo      = $PSScriptRoot
$SkillsDir = Join-Path $Repo 'skills'
$Git       = 'C:\Program Files\Git\cmd\git.exe'
if (-not (Test-Path $Git)) { $Git = 'git' }

$Hosts = @(
  @{ Name = '豆包';       Mode = 'Junction'; Path = Join-Path $env:USERPROFILE '.agents\skills' },
  @{ Name = 'WorkBuddy';  Mode = 'Junction'; Path = Join-Path $env:USERPROFILE '.workbuddy\skills' },
  @{ Name = '豆包Doubao'; Mode = 'Junction'; Path = Join-Path $env:USERPROFILE 'Doubao\skills' },
  @{ Name = '豆包会话级'; Mode = 'Mirror';   Path = Join-Path $env:USERPROFILE 'AppData\Local\Doubao\User Data\Default\.doubao\agent_mode\workspace\.user_skills' }
)

function Is-Link($p) {
  if (-not (Test-Path -LiteralPath $p)) { return $false }
  $i = Get-Item -LiteralPath $p -Force
  return (($i.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0)
}

# 只删链接本身，绝不穿透
function Remove-LinkOnly($p) {
  cmd /c rmdir "$p" | Out-Null
}

# 删实体目录：先确认不在仓库内、也不是链接
function Remove-RealDir($p) {
  $full = (Resolve-Path -LiteralPath $p).Path
  if ($full.StartsWith($Repo, 'OrdinalIgnoreCase')) { throw "拒绝删除仓库内路径：$full" }
  if (Is-Link $p) { Remove-LinkOnly $p; return }
  Remove-Item -LiteralPath $p -Recurse -Force
}

function New-Junction($link, $src) {
  if (Test-Path -LiteralPath $link) {
    if (Is-Link $link) { Remove-LinkOnly $link } else { Remove-RealDir $link }
  }
  cmd /c mklink /J "$link" "$src" | Out-Null
}

# 用仓库内容覆盖目标（目标已确认不是链接）
function Copy-Tree($src, $dst) {
  robocopy "$src" "$dst" /MIR /NFL /NDL /NJH /NJS /NP | Out-Null
  if ($LASTEXITCODE -ge 8) { throw "robocopy 失败（exit $LASTEXITCODE）：$src -> $dst" }
}

function Get-TreeHash($p) {
  Get-ChildItem -LiteralPath $p -Recurse -File -Force |
    ForEach-Object { $_.FullName.Substring($p.Length + 1) + '|' + (Get-FileHash -LiteralPath $_.FullName -Algorithm MD5).Hash }
}

function Test-SameTree($a, $b) {
  $fa = @(Get-TreeHash $a)
  $fb = @(Get-TreeHash $b)
  if ($fa.Count -ne $fb.Count) { return $false }
  $d = Compare-Object $fa $fb
  return ($null -eq $d)
}

# 1. 拉取
if (-not $NoPull) {
  Write-Host '[1/3] git pull --rebase' -ForegroundColor Cyan
  Push-Location $Repo
  & $Git pull --rebase
  Pop-Location
} else {
  Write-Host '[1/3] 跳过拉取' -ForegroundColor DarkGray
}

# 2. 体检
Write-Host '[2/3] 体检' -ForegroundColor Cyan
$skills = Get-ChildItem $SkillsDir -Directory | Select-Object -ExpandProperty Name
$problems = 0

foreach ($h in $Hosts) {
  Write-Host ("`n  宿主：{0}（{1}）  {2}" -f $h.Name, $h.Mode, $h.Path) -ForegroundColor Yellow
  if (-not (Test-Path $h.Path)) { Write-Host '    目录不存在，跳过'; continue }

  foreach ($s in $skills) {
    $link = Join-Path $h.Path $s
    $src  = Join-Path $SkillsDir $s

    if ($h.Mode -eq 'Junction') {
      if (-not (Test-Path -LiteralPath $link)) {
        Write-Host ("    [缺失] {0}" -f $s) -ForegroundColor Red
        $problems++
        if ($Fix) { New-Junction $link $src; Write-Host '          已补齐' -ForegroundColor Green }
        continue
      }
      if (Is-Link $link) {
        $target = (Get-Item -LiteralPath $link -Force).Target
        $t = if ($target) { $target } else { '' }
        $ok = $false
        if ($t) { try { $ok = ((Resolve-Path $t).Path -eq (Resolve-Path $src).Path) } catch { $ok = $false } }
        if ($ok) {
          Write-Host ("    [正常] {0}" -f $s) -ForegroundColor Green
        } else {
          Write-Host ("    [指错] {0} -> {1}" -f $s, $t) -ForegroundColor Red
          $problems++
          if ($Fix) { New-Junction $link $src; Write-Host '          已改回仓库' -ForegroundColor Green }
        }
      } else {
        Write-Host ("    [实体副本] {0}  （不是 junction，两端可能漂移）" -f $s) -ForegroundColor Red
        $problems++
        if ($Fix) { New-Junction $link $src; Write-Host '          已改为 junction' -ForegroundColor Green }
      }
    }
    else {
      # Mirror 模式：目标必须是实体副本，且内容与仓库一致
      if (Test-Path -LiteralPath $link) {
        if (Is-Link $link) {
          Write-Host ("    [错位链接] {0}  （镜像宿主不该放 junction）" -f $s) -ForegroundColor Red
          $problems++
          if ($Fix) {
            Remove-LinkOnly $link
            New-Item -ItemType Directory -Force -Path $link | Out-Null
            Copy-Tree $src $link
            Write-Host '          已改为实体副本' -ForegroundColor Green
          }
          continue
        }
        if (Test-SameTree $src $link) {
          Write-Host ("    [正常] {0}" -f $s) -ForegroundColor Green
        } else {
          Write-Host ("    [内容不一致] {0}  （副本与仓库不同）" -f $s) -ForegroundColor Red
          $problems++
          if ($Fix) { Copy-Tree $src $link; Write-Host '          已用仓库覆盖' -ForegroundColor Green }
        }
      } else {
        Write-Host ("    [缺失] {0}" -f $s) -ForegroundColor Red
        $problems++
        if ($Fix) {
          New-Item -ItemType Directory -Force -Path $link | Out-Null
          Copy-Tree $src $link
          Write-Host '          已从仓库复制' -ForegroundColor Green
        }
      }
    }
  }

  # 孤儿：宿主里有、仓库里没有
  Get-ChildItem $h.Path -Directory | ForEach-Object {
    if ($skills -notcontains $_.Name) {
      Write-Host ("    [非仓库项] {0}  （插件自带或手工放的，保持原样）" -f $_.Name) -ForegroundColor DarkYellow
    }
  }
}

# 3. 结论
Write-Host ''
if ($problems -eq 0) {
  Write-Host '[3/3] 全部正常：三个宿主指回仓库同一份文件，会话级目录与仓库内容一致' -ForegroundColor Green
  exit 0
} else {
  if ($Fix) {
    Write-Host ("[3/3] 原发现 {0} 处问题，已按上面的修正动作处理，请再跑一次 -NoPull 复验" -f $problems) -ForegroundColor Yellow
    exit 0
  }
  Write-Host ("[3/3] 发现 {0} 处问题，加 -Fix 可自动修正" -f $problems) -ForegroundColor Red
  exit 1
}
