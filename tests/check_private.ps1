# Execute da raiz do checkout. Usa apenas nomes de arquivos na saida.
$ErrorActionPreference = 'Stop'
$privados = @(
    '.env', '.env.azure.local', '.preview-db/preview-password',
    '.venv/pyvenv.cfg', 'web/node_modules/exemplo/index.js', 'web/dist/index.html',
    'secrets/speech.key', 'requests/private/synthesis.json', 'responses/private/synthesis.json',
    'playwright/.auth/aluno.json', 'test-results/login/trace.zip', 'recordings/private/aluno.webm',
    '.api-local/voz.local.http', 'credentials.local.json', 'captura.private.har',
    'audio/recordings/private/aluno.webm', 'web/playwright/.auth/aluno.json',
    'web/test-results/login/trace.zip', 'web/.env.local', 'playwright-report/index.html',
    'local.pfx', 'cert.p12', 'web/secrets/test.json'
)
$essenciais = @(
    '.gitignore', '.dockerignore', '.env.example', 'Dockerfile', 'data/passwords.txt',
    'data/SecLists-LICENSE', 'web/package-lock.json', 'audio/nome-0.mp3',
    'audio/preview.json', 'api/main.py', 'README.md'
)
foreach ($arquivo in $privados) {
    git check-ignore --no-index --quiet -- $arquivo
    if ($LASTEXITCODE -ne 0) { throw "Falta regra de exclusao para $arquivo" }
}
# Inclui casos em que o arquivo ja estava no indice antes da regra.
$rastreados = git ls-files --cached --ignored --exclude-standard
if ($LASTEXITCODE -ne 0 -or $rastreados) {
    throw "Revise os arquivos ignorados presentes no indice: $rastreados"
}
foreach ($arquivo in $essenciais) {
    git check-ignore --no-index --quiet -- $arquivo
    if ($LASTEXITCODE -ne 1) { throw "Confira a visibilidade de $arquivo" }
    git ls-files --error-unmatch -- $arquivo | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Falta no indice: $arquivo" }
}
git diff --cached --check
if ($LASTEXITCODE -ne 0) { throw 'Confira o diff preparado.' }
Write-Output "OK: $($privados.Count) caminhos privados e $($essenciais.Count) arquivos essenciais."
