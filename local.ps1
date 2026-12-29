$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$python = '.\.venv\Scripts\python.exe'
if (!(Test-Path $python)) { throw 'Create .venv and install requirements first. See README.' }
$env:BANK_DEBUG = '1'
$env:BANK_HOSTS = 'localhost,127.0.0.1'
New-Item -ItemType Directory -Force .local | Out-Null
if (!(Test-Path .local/key)) {
    & $python -c "import secrets; open('.local/key','x').write(secrets.token_urlsafe(64))"
}
$env:BANK_SECRET = Get-Content -Raw .local/key
$env:BANK_DEMO = '1'
$env:BANK_DB = '.local/demo.sqlite3'
if ($args.Count -eq 1 -and $args[0] -eq 'accounts') {
    $protected = Get-Content .local/demo-accounts.dpapi -Raw
    $credential = ConvertTo-SecureString -String $protected.Trim()
    [System.Net.NetworkCredential]::new('', $credential).Password
    exit 0
}
if ($args.Count) {
    & $python manage.py @args
    exit $LASTEXITCODE
}
& $python manage.py migrate --noinput
if ($LASTEXITCODE) { exit $LASTEXITCODE }
& $python manage.py demo
if ($LASTEXITCODE) { exit $LASTEXITCODE }
& $python manage.py runserver 127.0.0.1:8000 --noreload
