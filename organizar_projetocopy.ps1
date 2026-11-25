$ErrorActionPreference = "Stop"

# 1. Criação da estrutura de pastas limpa
$pastas = @(
    "setup_implantacao\dados_oficiais",
    "setup_implantacao\batches",
    "setup_implantacao\testes_carga",
    "docs\legislacao",
    "docs\arquitetura",
    "_arquivo_morto_backups\pesquisas_mhtml",
    "_arquivo_morto_backups\bancos_antigos",
    "_arquivo_morto_backups\rascunhos_txt"
)

foreach ($p in $pastas) {
    New-Item -ItemType Directory -Force -Path $p | Out-Null
}

function Mover_SeExistir($origem, $destino) {
    if (Test-Path $origem) {
        Move-Item -Path $origem -Destination $destino -Force
        Write-Host "[OK] Movido: $origem -> $destino" -ForegroundColor Green
    }
}

# 2. Arquivar pesquisas .mhtml da raiz
Get-ChildItem -Path "." -Filter "*.mhtml" -File | ForEach-Object {
    Mover_SeExistir $_.FullName "_arquivo_morto_backups\pesquisas_mhtml\"
}

# 3. Arquivar bancos .db antigos/POC da raiz (mantém o pdvcpa.db principal se estiver lá)
foreach ($db in @("pdv_contingencia.db", "pdv_cpa.db", "poc_iva_reforma.db", "poc_iva_reforma_old.db", "backend\pdv_cpa.db")) {
    Mover_SeExistir $db "_arquivo_morto_backups\bancos_antigos\"
}

# 4. Arquivar todos os arquivos .txt de backup espalhados no projeto (exceto requirements.txt, estrutura_projeto.txt e inventario_arquivos.txt)
$txtPreservar = @("requirements.txt", "estrutura_projeto.txt", "inventario_arquivos.txt")
Get-ChildItem -Recurse -Filter "*.txt" -File | Where-Object {
    $_.FullName -notmatch '\\(\.venv|\.git|_arquivo_morto_backups|docs)\\' -and
    ($txtPreservar -notcontains $_.Name)
} | ForEach-Object {
    Mover_SeExistir $_.FullName "_arquivo_morto_backups\rascunhos_txt\"
}

# 5. Consolidar Documentação e Legislações em docs\
foreach ($doc in @("DOCUMENTACAO_SISTEMA.md", "ROTEIRO_TESTES.md", "diagram.svg", "Nova+planilha+de+calculo+do+IBS+CBS+e+IS+2026.xlsx")) {
    Mover_SeExistir $doc "docs\arquitetura\"
}
if (Test-Path "doc") {
    Get-ChildItem -Path "doc" | ForEach-Object { Mover_SeExistir $_.FullName "docs\" }
    Remove-Item -Path "doc" -Recurse -Force -ErrorAction SilentlyContinue
}
foreach ($leg in @("PORTARIA MDS Nº 966, DE 6 DE MARÇO DE 2024 - PORTARIA MDS Nº 966, DE 6 DE MARÇO DE 2024 - DOU - Imprensa Nacional.pdf", "Resolução CGSN Nº 196 DE 16_11_2026 - Federal - LegisWeb.pdf", "Resolução_196_20261124.html")) {
    Mover_SeExistir $leg "docs\legislacao\"
}

# 6. Consolidar Dados Governamentais (tipiIbpt) e Batches de Implantação
if (Test-Path "tipiIbpt") {
    Get-ChildItem -Path "tipiIbpt" -File | ForEach-Object {
        Mover_SeExistir $_.FullName "setup_implantacao\dados_oficiais\"
    }
    Remove-Item -Path "tipiIbpt" -Recurse -Force -ErrorAction SilentlyContinue
}

foreach ($scriptTest in @("popular_produtos_anexos.py", "popular_produtos_anexos_preco_zero.py", "exportar_regras_lc224.py", "teste_assinatura.py")) {
    Mover_SeExistir $scriptTest "setup_implantacao\testes_carga\"
}
Mover_SeExistir "xml_teste_malha" "setup_implantacao\testes_carga\"

# 7. Copiar os scripts batch de backend\suporte para setup_implantacao\batches (mantendo cópia em backend\suporte para não quebrar imports)
foreach ($batch in @("sincronizador_lc214.py", "importador_tipi_ibpt.py", "indexador_nesh_oma.py", "compilador_fiscal_json.py", "extrator_conhecimento_fiscal.py", "validador_malha_sefaz.py")) {
    $src = "backend\suporte\$batch"
    if (Test-Path $src) {
        Copy-Item -Path $src -Destination "setup_implantacao\batches\" -Force
        Write-Host "[OK] Catalogado em setup_implantacao\batches: $batch" -ForegroundColor Cyan
    }
}

Write-Host "`nOrganizacao concluida com sucesso! Verifique a pasta _arquivo_morto_backups antes de excluir qualquer arquivo." -ForegroundColor Yellow
