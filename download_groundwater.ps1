$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Out = Join-Path $Root 'data\raw\groundwater'
New-Item -ItemType Directory -Force -Path $Out | Out-Null

$Resources = @(
    @{ Name = 'rajasthan_gw_manual_quarterly_1991_2020.csv'; Id = '1d8fe1ef-e65d-495a-84d3-a92fb546b6c9'; Url = 'https://nwdp.nwic.gov.in/dataset/80a4d746-34b5-419d-abb3-97ea3ee76085/resource/1d8fe1ef-e65d-495a-84d3-a92fb546b6c9/download/gwl_manual_quarterly_rajasthan-gw_rj_1991_2020.csv' },
    @{ Name = 'rajasthan_gw_manual_quarterly_2021_2025.csv'; Id = '7437288d-42bb-4997-bb9b-8b3137632143'; Url = 'https://nwdp.nwic.gov.in/dataset/80a4d746-34b5-419d-abb3-97ea3ee76085/resource/7437288d-42bb-4997-bb9b-8b3137632143/download/gwl_manual_quarterly_rajasthan_gw_rj_2021_2025.csv' },
    @{ Name = 'rajasthan_gw_manual_monthly_2011_2024.csv'; Id = '95139a81-1835-4c43-82b1-d36e9d16b0e4'; Url = $null }
)

$Manifest = @()
foreach ($R in $Resources) {
    $Target = Join-Path $Out $R.Name
    $DownloadUrl = $R.Url
    try {
        if (-not $DownloadUrl) {
            $Api = "https://nwdp.nwic.gov.in/api/3/action/resource_show?id=$($R.Id)"
            $Meta = Invoke-RestMethod -Uri $Api -Headers @{ 'User-Agent' = 'AquaPredictAI-data-client/1.0' }
            if (-not $Meta.success -or -not $Meta.result.url) { throw 'Portal API did not return a resource download URL.' }
            $DownloadUrl = $Meta.result.url
        }
        Write-Host "Downloading $($R.Name) ..."
        Invoke-WebRequest -Uri $DownloadUrl -OutFile $Target -Headers @{ 'User-Agent' = 'AquaPredictAI-data-client/1.0' }
        $Bytes = (Get-Item $Target).Length
        if ($Bytes -lt 1000) { throw "Downloaded file is suspiciously small ($Bytes bytes)." }
        $Head = [System.IO.File]::ReadAllText($Target, [System.Text.Encoding]::UTF8)
        if ($Head.TrimStart().StartsWith('<!DOCTYPE') -or $Head.TrimStart().StartsWith('<html')) { throw 'The portal returned an HTML page instead of CSV.' }
        $Hash = (Get-FileHash -Algorithm SHA256 $Target).Hash
        $Manifest += [pscustomobject]@{ file=$R.Name; resource_id=$R.Id; download_url=$DownloadUrl; bytes=$Bytes; sha256=$Hash; status='downloaded_unvalidated' }
        Write-Host "Saved: $Target ($Bytes bytes)"
    }
    catch {
        Write-Warning "Could not download $($R.Name): $($_.Exception.Message)"
        $Manifest += [pscustomobject]@{ file=$R.Name; resource_id=$R.Id; download_url=$DownloadUrl; bytes=0; sha256=''; status="failed: $($_.Exception.Message)" }
    }
}
$ManifestPath = Join-Path $Out 'download_manifest.json'
$Manifest | ConvertTo-Json -Depth 5 | Set-Content -Encoding UTF8 $ManifestPath
Write-Host "`nManifest: $ManifestPath"
Write-Host 'Important: downloaded_unvalidated means transfer succeeded; inspect columns, dates, units, and Ajmer coverage before modeling.'
