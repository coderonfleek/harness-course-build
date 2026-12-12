param(
    [Parameter(Mandatory, Position=0)]
    [ValidatePattern('^[0-9]{2}-[0-9]{2}$')]
    [string]$Lesson,
    [switch]$Preview
)

$ErrorActionPreference = 'Stop'
function Invoke-CourseGit {
    & git @args
    if ($LASTEXITCODE -ne 0) { throw "Git ha interrotto l'operazione: git $args" }
}

Push-Location $PSScriptRoot
try {
    if ((Invoke-CourseGit branch --show-current) -ne 'learning') {
        throw 'Passa al branch learning prima di procedere.'
    }
    $marker = Invoke-CourseGit log --first-parent -1 --grep='^Course-Lesson: ' --format='%(trailers:key=Course-Lesson,valueonly)'
    $base = ($marker -join '').Trim()
    # learning initially integrated 03-02 manually.
    if (!$base) { $base = 'e75db6fdae6ae5f33c92f2202813cff7fda45ae5' }
    if ($base -notmatch '^[a-f0-9]{40}$') { throw 'Riferimento alla lezione corrente mancante.' }
    $target = @(Invoke-CourseGit branch --list "$Lesson-*" --format='%(refname:short)')
    if ($target.Count -ne 1) { throw "Lezione assente o ambigua: $Lesson" }
    $tip = Invoke-CourseGit rev-parse "refs/heads/$($target[0])"
    $current = Invoke-CourseGit branch --points-at $base --list '[0-9][0-9]-[0-9][0-9]-*' --format='%(refname:short)'
    if (@($current).Count -ne 1) { throw "Verifica il branch della lezione di partenza ($base)." }
    $next = Invoke-CourseGit branch --list '[0-9][0-9]-[0-9][0-9]-*' --format='%(refname:short)' |
        Sort-Object | Where-Object { $_ -gt $current } | Select-Object -First 1
    if ($target[0] -ne $next) { throw "Lezione corrente: $current. Prossima: $next" }
    Write-Host "$current -> $target"
    Invoke-CourseGit diff --stat $base $tip
    Invoke-CourseGit diff $base $tip -- .env.example requirements.txt
    if ($Preview) { return }
    if (Invoke-CourseGit status --porcelain --untracked-files=all) {
        throw 'Salva le modifiche locali prima di proseguire.'
    }
    foreach ($state in 'CHERRY_PICK_HEAD','MERGE_HEAD','REVERT_HEAD','rebase-merge','rebase-apply','sequencer') {
        if (Test-Path -LiteralPath (Invoke-CourseGit rev-parse --git-path $state)) {
            throw 'Completa prima la procedura Git in corso.'
        }
    }
    if (Invoke-CourseGit ls-tree -r --name-only $tip -- .env) { throw 'La lezione contiene un file .env.' }
    $backup = "backup/learning-before-$Lesson-$(Get-Date -Format yyyyMMdd-HHmmssfff)"
    Invoke-CourseGit branch $backup HEAD
    Write-Host "Backup locale: $backup"

    # A single parent makes the patch equal to the difference between lesson
    # snapshots, even when the instructor used multiple or divergent commits.
    $tree = Invoke-CourseGit rev-parse "$tip^{tree}"
    $patch = Invoke-CourseGit commit-tree $tree -p $base -m "Import $target" -m "Course-Lesson: $tip"
    & git cherry-pick $patch
    if ($LASTEXITCODE -ne 0) {
        throw 'Controlla git status. In caso di conflitti risolvili, usa git add sui file e git cherry-pick --continue. Per annullare usa git cherry-pick --abort.'
    }
    Write-Host 'Verifica il risultato e aggiorna le dipendenze e .env se necessario. Nessun push eseguito.'
} finally {
    Pop-Location
}
