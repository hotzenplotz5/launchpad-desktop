# LPD.0: public, read-only API smoke. No credentials or configuration changes.
param(
    [string]$Account = 'hotzenplotz5',
    [ValidateSet('1.0','devel','beta')][string]$ApiVersion = '1.0'
)
$ErrorActionPreference = 'Stop'
$root = "https://api.launchpad.net/$ApiVersion"
function Read-LaunchpadJson([string]$Url) {
    $uri = [Uri]$Url
    if ($uri.Scheme -ne 'https' -or $uri.Host -ne 'api.launchpad.net') {
        throw 'Unexpected API link.'
    }
    Invoke-RestMethod -Uri $uri -Method Get -Headers @{Accept='application/json'} -TimeoutSec 30
}
try {
    $watch = [Diagnostics.Stopwatch]::StartNew()
    $person = Read-LaunchpadJson "$root/~$([Uri]::EscapeDataString($Account))"
    if ($person.name -ne $Account -or -not $person.ppas_collection_link) {
        throw 'Unexpected person response or missing PPA collection link.'
    }
    Write-Host "PROFILE=PASS ACCOUNT=$($person.name) API_VERSION=$ApiVersion"
    $next = [string]$person.ppas_collection_link
    $seen = @{}
    $archives = @()
    $total = $null
    while ($next) {
        if ($seen.ContainsKey($next)) { throw 'Repeated pagination link.' }
        $seen[$next] = $true
        $page = Read-LaunchpadJson $next
        if ($null -eq $page.PSObject.Properties['entries']) {
            throw 'Invalid PPA collection response.'
        }
        if ($null -eq $total) { $total = $page.total_size }
        $archives += @($page.entries)
        $next = [string]$page.next_collection_link
    }
    if ($null -ne $total -and $archives.Count -ne $total) {
        throw "PPA collection count differs from total_size: $($archives.Count) / $total"
    }
    $archives | Format-Table name, displayname -AutoSize
    Write-Host "PPAS=PASS COUNT=$($archives.Count) PAGES=$($seen.Count) ELAPSED_MS=$($watch.ElapsedMilliseconds)"
    Write-Host 'OAUTH=NOT_VERIFIED'
} catch {
    $status = $_.Exception.Response
    if ($null -ne $status) { Write-Host "HTTP_STATUS=$([int]$status.StatusCode)" }
    Write-Error ("API_SMOKE=FAIL: " + $_.Exception.Message) -ErrorAction Continue
    throw
}
