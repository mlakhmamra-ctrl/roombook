# RoomBook SaaS - creates every Azure resource and configures GitHub Actions.
#
#   powershell -ExecutionPolicy Bypass -File infra\deploy-azure.ps1
#
# - Stops at the first failing command and says which step failed.
# - Never prints a secret: passwords, keys and publish profiles go straight to
#   Azure app settings or GitHub secrets.
# - Can be rerun: existing resources are kept, secrets are rotated.

param(
    # Azure for Students offers B-series VMs in swedencentral, not in germanywestcentral.
    [string]$Location = "swedencentral",
    [string]$ResourceGroup = "rg-roombook-saas",
    [string]$Repo = "roombook"
)

$ErrorActionPreference = "Stop"
# az (Python) otherwise writes in the console code page and fails on some responses.
$env:PYTHONIOENCODING = "utf-8"
$env:Path =[Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

function Check($step) { if ($LASTEXITCODE -ne 0) { throw "FAILED: $step (exit $LASTEXITCODE)" } }

function Step($text) { Write-Host ""; Write-Host "== $text" -ForegroundColor Cyan }

# Runs an az/gh command whose failure is expected (existence checks); returns $true on success.
function Succeeds([scriptblock]$Command) {
    $previous = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    & $Command 2>$null | Out-Null
    $ok = $LASTEXITCODE -eq 0
    $ErrorActionPreference = $previous
    return $ok
}

function New-Secret([int]$Bytes = 32) {
    $buffer = New-Object byte[] $Bytes
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($buffer)
    return [Convert]::ToBase64String($buffer).Replace("+", "-").Replace("/", "_").TrimEnd("=")
}

# Secrets go through a temporary file, so they never appear on a command line.
function Write-TempFile([string]$Content, [string]$Extension) {
    $path = Join-Path $env:TEMP ("roombook-" + [guid]::NewGuid() + $Extension)
    [IO.File]::WriteAllText($path, $Content, (New-Object Text.UTF8Encoding $false))
    return $path
}

function Set-AppSettings([string]$Kind, [string]$Name, [hashtable]$Settings) {
    $items = @($Settings.GetEnumerator() | ForEach-Object { @{ name = $_.Key; value = [string]$_.Value; slotSetting = $false } })
    $file = Write-TempFile (ConvertTo-Json -InputObject $items -Depth 3) ".json"
    try {
        az $Kind config appsettings set -g $ResourceGroup -n $Name --settings "@$file" -o none; Check "app settings $Name"
    } finally {
        Remove-Item $file -Force
    }
}

function Enable-PublishProfile([string]$App) {
    az resource update -g $ResourceGroup --namespace Microsoft.Web --resource-type basicPublishingCredentialsPolicies `
        --parent "sites/$App" --name scm --set properties.allow=true -o none; Check "publish credentials $App"
}

# ---------------------------------------------------------------- names
$existing = @()
if (Succeeds { az group show -n $ResourceGroup -o none }) {
    $existing = @(az resource list -g $ResourceGroup --query "[].name" -o tsv)
}
$found = $existing | Where-Object { $_ -match "^(roombook-identity|vnet-roombook)-([a-z0-9]{4})$" } | Select-Object -First 1
if ($found) { $s = $found.Substring($found.Length - 4); Write-Host "Resuming with suffix $s" }
else { $s = -join ((97..122) + (48..57) | Get-Random -Count 4 | ForEach-Object { [char]$_ }) }

$names = [ordered]@{
    plan         = "plan-roombook-$s"
    identity     = "roombook-identity-$s"
    rooms        = "roombook-rooms-$s"
    reservations = "roombook-reservations-$s"
    web          = "roombook-web-$s"
    function     = "roombook-func-$s"
    storage      = "stroombook$s"
    apim         = "apim-roombook-$s"
    vm           = "vm-roombook-db"
    vnet         = "vnet-roombook-$s"
    workspace    = "log-roombook-$s"
    insights     = "appi-roombook-$s"
}
$services = @("identity", "rooms", "reservations")
$VnetCidr = "10.20.0.0/16"
$DbSubnet = "10.20.1.0/24"
$AppsSubnet = "10.20.2.0/24"
$DbIp = "10.20.1.4"
$owner = az account show --query user.name -o tsv; Check "az login"
Write-Host "Region $Location, group $ResourceGroup, suffix $s, account $owner"

# ---------------------------------------------------------------- 0. providers
Step "0/12 Resource providers (free)"
Succeeds { az config set extension.use_dynamic_install=yes_without_prompt -o none } | Out-Null
foreach ($provider in "Microsoft.Web", "Microsoft.Compute", "Microsoft.Network", "Microsoft.Storage",
                      "Microsoft.Insights", "Microsoft.OperationalInsights", "Microsoft.ApiManagement",
                      "Microsoft.ManagedIdentity") {
    az provider register -n $provider --wait; Check "provider $provider"
}

# ---------------------------------------------------------------- 1. group + network
Step "1/12 Resource group and virtual network"
# An existing group keeps its own location; its resources can live in $Location.
if (-not (Succeeds { az group show -n $ResourceGroup -o none })) {
    az group create -n $ResourceGroup -l $Location -o none; Check "group"
}
if ($existing -notcontains $names.vnet) {
    az network vnet create -g $ResourceGroup -n $names.vnet -l $Location --address-prefixes $VnetCidr `
        --subnet-name snet-db --subnet-prefixes $DbSubnet -o none; Check "vnet"
    az network vnet subnet create -g $ResourceGroup --vnet-name $names.vnet -n snet-apps `
        --address-prefixes $AppsSubnet --delegations Microsoft.Web/serverFarms -o none; Check "apps subnet"
}

# ---------------------------------------------------------------- 2. VM (IaaS)
Step "2/12 PostgreSQL virtual machine (IaaS)"
if ($existing -notcontains $names.vm) {
    $candidates = "Standard_B2ats_v2", "Standard_B2ts_v2", "Standard_B1s", "Standard_B2als_v2", "Standard_B2s"
    $skus = az vm list-skus -l $Location --resource-type virtualMachines -o json | ConvertFrom-Json; Check "vm sizes"
    $allowed = @($skus | Where-Object { @($_.restrictions).Count -eq 0 } | ForEach-Object { $_.name })
    $size = $candidates | Where-Object { $allowed -contains $_ } | Select-Object -First 1
    if (-not $size) { throw "FAILED: none of $($candidates -join ', ') is allowed in $Location" }
    Write-Host "    VM size: $size"

    $myIp = (Invoke-RestMethod -Uri "https://api.ipify.org" -TimeoutSec 20).Trim()
    az network nsg create -g $ResourceGroup -n nsg-roombook-db -l $Location -o none; Check "nsg"
    az network nsg rule create -g $ResourceGroup --nsg-name nsg-roombook-db -n allow-ssh-admin --priority 100 `
        --source-address-prefixes "$myIp/32" --destination-port-ranges 22 --protocol Tcp --access Allow -o none; Check "nsg ssh"
    az network nsg rule create -g $ResourceGroup --nsg-name nsg-roombook-db -n allow-postgres-from-apps --priority 110 `
        --source-address-prefixes $AppsSubnet --destination-port-ranges 5432 --protocol Tcp --access Allow -o none; Check "nsg postgres"
    az network nsg rule create -g $ResourceGroup --nsg-name nsg-roombook-db -n deny-postgres-other --priority 200 `
        --source-address-prefixes "*" --destination-port-ranges 5432 --protocol Tcp --access Deny -o none; Check "nsg deny"

    $cloudInit = (Get-Content "$PSScriptRoot\vm-cloud-init.yaml" -Raw).Replace("__VNET_CIDR__", $VnetCidr)
    $cloudInitFile = Write-TempFile $cloudInit ".yaml"
    try {
        az vm create -g $ResourceGroup -n $names.vm -l $Location --image Ubuntu2404 --size $size `
            --vnet-name $names.vnet --subnet snet-db --private-ip-address $DbIp --nsg nsg-roombook-db `
            --public-ip-sku Standard --admin-username azureuser --generate-ssh-keys `
            --storage-sku StandardSSD_LRS --os-disk-size-gb 30 --custom-data $cloudInitFile -o none; Check "vm create"
    } finally {
        Remove-Item $cloudInitFile -Force
    }
}
Write-Host "    Waiting for cloud-init (PostgreSQL install)..."
$status = (az vm run-command invoke -g $ResourceGroup -n $names.vm --command-id RunShellScript `
    --scripts "cloud-init status --wait >/dev/null; cloud-init status" --query "value[0].message" -o tsv) -join "`n"; Check "cloud-init"
if ($status -notmatch "status: done") { throw "FAILED: cloud-init did not finish: $status" }

$dbPasswords = @{}
$sql = ""
foreach ($svc in $services) {
    $dbPasswords[$svc] = New-Secret 24
    $sql += "ALTER ROLE ${svc}_user PASSWORD '$($dbPasswords[$svc])';`n"
}
$dbScript = Write-TempFile ("#!/bin/bash`nset -e`nsudo -u postgres psql -v ON_ERROR_STOP=1 -q <<'SQL'`n" + $sql + "SQL`necho passwords-set`n") ".sh"
try {
    $result = (az vm run-command invoke -g $ResourceGroup -n $names.vm --command-id RunShellScript `
        --scripts "@$dbScript" --query "value[0].message" -o tsv) -join "`n"; Check "db passwords"
} finally {
    Remove-Item $dbScript -Force
}
if ($result -notmatch "passwords-set") { throw "FAILED: could not set database passwords" }

# ---------------------------------------------------------------- 3. storage (queue)
Step "3/12 Storage account and event queue"
if ($existing -notcontains $names.storage) {
    az storage account create -g $ResourceGroup -n $names.storage -l $Location --sku Standard_LRS `
        --kind StorageV2 --min-tls-version TLS1_2 --allow-blob-public-access false -o none; Check "storage"
}
$storageConnection = az storage account show-connection-string -g $ResourceGroup -n $names.storage --query connectionString -o tsv; Check "storage connection"
az storage queue create -n reservation-events --connection-string $storageConnection -o none; Check "queue"

# ---------------------------------------------------------------- 4. monitoring
Step "4/12 Log Analytics and Application Insights"
if ($existing -notcontains $names.workspace) {
    az monitor log-analytics workspace create -g $ResourceGroup -n $names.workspace -l $Location --retention-time 30 -o none; Check "workspace"
}
$workspaceId = az monitor log-analytics workspace show -g $ResourceGroup -n $names.workspace --query id -o tsv; Check "workspace id"
if ($existing -notcontains $names.insights) {
    az monitor app-insights component create -g $ResourceGroup --app $names.insights -l $Location `
        --workspace $workspaceId --kind web --application-type web -o none; Check "app insights"
}
$insightsConnection = az monitor app-insights component show -g $ResourceGroup --app $names.insights --query connectionString -o tsv; Check "insights connection"

# ---------------------------------------------------------------- 5. App Service (PaaS)
Step "5/12 App Service plan B1 and four web apps (PaaS)"
if ($existing -notcontains $names.plan) {
    az appservice plan create -g $ResourceGroup -n $names.plan -l $Location --is-linux --sku B1 -o none; Check "plan"
}
foreach ($svc in $services) {
    if ($existing -notcontains $names[$svc]) {
        az webapp create -g $ResourceGroup -p $names.plan -n $names[$svc] --runtime "PYTHON:3.12" -o none; Check "webapp $svc"
    }
}
if ($existing -notcontains $names.web) {
    az webapp create -g $ResourceGroup -p $names.plan -n $names.web --runtime "NODE:24-lts" -o none; Check "webapp web"
}
$hosts = @{}
foreach ($key in $services + "web") {
    $hosts[$key] = az webapp show -g $ResourceGroup -n $names[$key] --query defaultHostName -o tsv; Check "host $key"
}

# ---------------------------------------------------------------- 6. configuration
Step "6/12 Service configuration (VNet, secrets, startup, HTTPS)"
$keys = & "$Root\.venv\Scripts\python.exe" "$PSScriptRoot\generate_jwt_keys.py" | ConvertFrom-Json; Check "jwt keys (needs .venv with cryptography)"
$frontendOrigin = "https://$($hosts.web)"

foreach ($svc in $services) {
    $app = $names[$svc]
    # No parentheses in --query: az.cmd hands its arguments to cmd.exe, which chokes on them.
    $integrated = @(az webapp vnet-integration list -g $ResourceGroup -n $app --query "[].name" -o tsv)
    if ($integrated.Count -eq 0 -or -not $integrated[0]) {
        az webapp vnet-integration add -g $ResourceGroup -n $app --vnet $names.vnet --subnet snet-apps -o none; Check "vnet integration $svc"
    }
    $settings = @{
        SECRET_KEY                             = New-Secret 50
        DEBUG                                  = "False"
        ALLOWED_HOSTS                          = $hosts[$svc]
        DATABASE_URL                           = "postgres://${svc}_user:$($dbPasswords[$svc])@${DbIp}:5432/${svc}_db?sslmode=require"
        CORS_ALLOWED_ORIGINS                   = $frontendOrigin
        APPLICATIONINSIGHTS_CONNECTION_STRING  = $insightsConnection
        SCM_DO_BUILD_DURING_DEPLOYMENT         = "true"
    }
    if ($svc -eq "identity") {
        $settings.JWT_PRIVATE_KEY = $keys.private
        $settings.CSRF_TRUSTED_ORIGINS = "https://$($hosts.identity)"
    } else {
        $settings.JWT_PUBLIC_KEY = $keys.public
    }
    if ($svc -eq "reservations") {
        $settings.ROOMS_SERVICE_URL = "https://$($hosts.rooms)"
        $settings.EVENTS_CONNECTION_STRING = $storageConnection
        $settings.EVENTS_QUEUE_NAME = "reservation-events"
    }
    Set-AppSettings "webapp" $app $settings
    az webapp config set -g $ResourceGroup -n $app --startup-file "bash startup.sh" --ftps-state Disabled --min-tls-version 1.2 -o none; Check "config $svc"
    az resource update -g $ResourceGroup --namespace Microsoft.Web --resource-type config --parent "sites/$app" `
        --name web --set properties.healthCheckPath=/api/health/ -o none; Check "health check $svc"
    az webapp update -g $ResourceGroup -n $app --https-only true -o none; Check "https $svc"
    Enable-PublishProfile $app
}
$dbPasswords = $null

Set-AppSettings "webapp" $names.web @{ SCM_DO_BUILD_DURING_DEPLOYMENT = "false" }
az webapp config set -g $ResourceGroup -n $names.web --startup-file "pm2 serve /home/site/wwwroot --no-daemon --spa" `
    --ftps-state Disabled --min-tls-version 1.2 -o none; Check "config web"
az webapp update -g $ResourceGroup -n $names.web --https-only true -o none; Check "https web"
Enable-PublishProfile $names.web

# ---------------------------------------------------------------- 7. Azure Function (FaaS)
Step "7/12 Azure Function, Flex Consumption (FaaS)"
if ($existing -notcontains $names.function) {
    az functionapp create -g $ResourceGroup -n $names.function --storage-account $names.storage `
        --flexconsumption-location $Location --runtime python --runtime-version 3.12 `
        --app-insights $names.insights -o none; Check "function app"
}
Set-AppSettings "functionapp" $names.function @{
    STORAGE_CONNECTION = $storageConnection
    EVENTS_QUEUE_NAME  = "reservation-events"
}
az functionapp update -g $ResourceGroup -n $names.function --set httpsOnly=true -o none; Check "function https"

# ---------------------------------------------------------------- 8. API gateway
Step "8/12 API Management, Consumption tier (can take several minutes)"
if ($existing -notcontains $names.apim) {
    az apim create -g $ResourceGroup -n $names.apim -l $Location --sku-name Consumption `
        --publisher-name "Equipe Creneau - RoomBook" --publisher-email $owner -o none; Check "apim"
}
foreach ($svc in $services) {
    az apim api create -g $ResourceGroup --service-name $names.apim --api-id $svc --display-name "RoomBook $svc" `
        --path "api/$svc" --service-url "https://$($hosts[$svc])/api" --protocols https `
        --subscription-required false -o none; Check "apim api $svc"
    foreach ($method in "GET", "POST", "PUT", "PATCH", "DELETE") {
        az apim api operation create -g $ResourceGroup --service-name $names.apim --api-id $svc `
            --operation-id "$svc-$($method.ToLower())" --display-name "$method /*" --method $method `
            --url-template "/*" -o none; Check "apim operation $svc $method"
    }
}
$apimId = az apim show -g $ResourceGroup -n $names.apim --query id -o tsv; Check "apim id"
$policyXml = (Get-Content "$PSScriptRoot\apim-global-policy.xml" -Raw).Replace("__FRONTEND_ORIGIN__", $frontendOrigin)
# Not "az rest": API Management answers with a UTF-8 BOM that az cannot parse or print on Windows.
$armToken = az account get-access-token --resource https://management.azure.com/ --query accessToken -o tsv; Check "arm token"
$policyBody = ConvertTo-Json @{ properties = @{ format = "rawxml"; value = $policyXml } } -Depth 3
Invoke-RestMethod -Method Put -Uri "https://management.azure.com$apimId/policies/policy?api-version=2022-08-01" `
    -Headers @{ Authorization = "Bearer $armToken" } -ContentType "application/json; charset=utf-8" `
    -Body ([Text.Encoding]::UTF8.GetBytes($policyBody)) | Out-Null
$armToken = $null
$gatewayUrl = az apim show -g $ResourceGroup -n $names.apim --query gatewayUrl -o tsv; Check "gateway url"

# ---------------------------------------------------------------- 9. alerts
Step "9/12 Alerts (5xx errors, VM CPU)"
az monitor action-group create -g $ResourceGroup -n ag-roombook --short-name roombook `
    --action email team $owner -o none; Check "action group"
foreach ($svc in $services) {
    $appId = az webapp show -g $ResourceGroup -n $names[$svc] --query id -o tsv
    az monitor metrics alert create -g $ResourceGroup -n "alert-5xx-$svc" --scopes $appId `
        --condition "total Http5xx > 5" --window-size 5m --evaluation-frequency 1m `
        --action ag-roombook --description "More than 5 server errors in 5 minutes" -o none; Check "alert $svc"
}
$vmId = az vm show -g $ResourceGroup -n $names.vm --query id -o tsv
az monitor metrics alert create -g $ResourceGroup -n alert-vm-cpu --scopes $vmId `
    --condition "avg Percentage CPU > 80" --window-size 15m --evaluation-frequency 5m `
    --action ag-roombook --description "Database VM CPU above 80%" -o none; Check "alert vm"

# ---------------------------------------------------------------- 10. GitHub
Step "10/12 GitHub secrets and variables"
$repoFull = gh repo view $Repo --json nameWithOwner --jq .nameWithOwner; Check "github repo"
$profiles = @{
    AZURE_IDENTITY_PUBLISH_PROFILE     = $names.identity
    AZURE_ROOMS_PUBLISH_PROFILE        = $names.rooms
    AZURE_RESERVATIONS_PUBLISH_PROFILE = $names.reservations
    AZURE_FRONTEND_PUBLISH_PROFILE     = $names.web
}
foreach ($secret in $profiles.Keys) {
    az webapp deployment list-publishing-profiles -g $ResourceGroup -n $profiles[$secret] --xml | gh secret set $secret --repo $repoFull; Check "secret $secret"
}
# Flex Consumption has no publish profile, and the tenant forbids app registrations:
# GitHub logs in through OIDC as a managed identity that only the main branch of this
# repository may use, with rights on this one Function App. No secret is stored.
$functionId = az functionapp show -g $ResourceGroup -n $names.function --query id -o tsv; Check "function id"
$deployIdentity = "id-roombook-github-$s"
if (-not (Succeeds { az identity show -g $ResourceGroup -n $deployIdentity -o none })) {
    az identity create -g $ResourceGroup -n $deployIdentity -l $Location -o none; Check "deploy identity"
}
$deployClientId = az identity show -g $ResourceGroup -n $deployIdentity --query clientId -o tsv; Check "identity client id"
$deployPrincipalId = az identity show -g $ResourceGroup -n $deployIdentity --query principalId -o tsv; Check "identity principal id"
$assigned = @(az role assignment list --assignee $deployPrincipalId --scope $functionId --role "Website Contributor" --query "[].id" -o tsv)
if ($assigned.Count -eq 0 -or -not $assigned[0]) {
    az role assignment create --assignee-object-id $deployPrincipalId --assignee-principal-type ServicePrincipal `
        --role "Website Contributor" --scope $functionId -o none; Check "identity role"
}
# GitHub sends the subject either with names only or, for newer repositories,
# with the owner and repository ids too: trust both forms, main branch only.
$ownerId = gh api "repos/$repoFull" --jq .owner.id; Check "github owner id"
$repoId = gh api "repos/$repoFull" --jq .id; Check "github repo id"
$owner, $repoName = $repoFull.Split("/")
$subjects = @{
    "github-main"     = "repo:${repoFull}:ref:refs/heads/main"
    "github-main-ids" = "repo:${owner}@${ownerId}/${repoName}@${repoId}:ref:refs/heads/main"
}
foreach ($credential in $subjects.Keys) {
    if (-not (Succeeds { az identity federated-credential show -g $ResourceGroup --identity-name $deployIdentity -n $credential -o none })) {
        az identity federated-credential create -g $ResourceGroup --identity-name $deployIdentity -n $credential `
            --issuer https://token.actions.githubusercontent.com --subject $subjects[$credential] `
            --audiences api://AzureADTokenExchange -o none; Check "federated credential $credential"
    }
}
$variables = @{
    IDENTITY_APP_NAME     = $names.identity
    ROOMS_APP_NAME        = $names.rooms
    RESERVATIONS_APP_NAME = $names.reservations
    FRONTEND_APP_NAME     = $names.web
    FUNCTION_APP_NAME     = $names.function
    API_URL               = $gatewayUrl
    AZURE_CLIENT_ID       = $deployClientId
    AZURE_TENANT_ID       = (az account show --query tenantId -o tsv)
    AZURE_SUBSCRIPTION_ID = (az account show --query id -o tsv)
}
foreach ($variable in $variables.Keys) {
    gh variable set $variable --body $variables[$variable] --repo $repoFull; Check "variable $variable"
}
# Leftovers of the single-backend version.
Succeeds { gh secret delete AZURE_BACKEND_PUBLISH_PROFILE --repo $repoFull } | Out-Null
Succeeds { gh variable delete BACKEND_APP_NAME --repo $repoFull } | Out-Null

# ---------------------------------------------------------------- 11. branch protection
Step "11/12 Protect the main branch (needs GitHub Pro or a public repo)"
$protection = Write-TempFile '{"required_status_checks":null,"enforce_admins":false,"required_pull_request_reviews":null,"restrictions":null,"allow_force_pushes":false,"allow_deletions":false}' ".json"
if (Succeeds { gh api -X PUT "repos/$repoFull/branches/main/protection" --input $protection }) {
    Write-Host "    main is protected (no force push, no deletion)"
} else {
    Write-Host "    Branch protection not available on this plan: enable it later in GitHub settings" -ForegroundColor Yellow
}
Remove-Item $protection -Force

# ---------------------------------------------------------------- 12. summary
Step "12/12 Done. Nothing has been pushed."
Write-Host "FRONTEND : https://$($hosts.web)"
Write-Host "GATEWAY  : $gatewayUrl"
foreach ($svc in $services) { Write-Host ("{0,-12} : https://{1}/api/health/" -f $svc, $hosts[$svc]) }
Write-Host "FUNCTION : $($names.function)"
Write-Host "DB VM    : $($names.vm) (private IP $DbIp)"
Write-Host ""
Write-Host "Next: git push -u origin main"
