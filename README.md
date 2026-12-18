# Caderno de Mandarim

Plataforma local em português brasileiro. O piloto oferece duas aulas de Fundamentos, duas de HSK 1 e uma unidade de HSK 2, exercícios com feedback, animação e treino de traços, vocabulário pesquisável, histórico de nivelamento e um tutor de apresentação pessoal. A conta guarda a trilha, as conclusões e o rascunho de cada tentativa. O teste completo depende da aprovação de seus arquivos de escuta.

## Executar no Windows

Com Docker Desktop em execução no modo de contêineres Linux, abra o PowerShell na pasta que contém compose.yaml.

```powershell
Copy-Item .env.example .env
notepad .env
docker compose up --build -d
docker compose logs migrate
Start-Process http://localhost:8080
```

No arquivo .env, substitua os dois exemplos de senha por valores locais diferentes antes de iniciar. A imagem instala as dependências, compila o React e executa o FastAPI. O serviço db inicializa o usuário da aplicação no primeiro uso do volume. O serviço migrate aplica o Alembic, importa os seis lotes e concede os privilégios de execução. O serviço api só inicia depois dessas etapas. Use a origem exata indicada acima para os cookies e o CSRF. Para encerrar, execute `docker compose down`. Os dados ficam no volume nomeado dados. O projeto usa a porta 8080 da máquina apenas na interface de loopback.

## Primeiro percurso

1. Abra **Criar minha conta** e cadastre um e-mail e uma senha de 15 a 128 caracteres.
2. Em **Fundamentos**, abra **Os quatro tons**, veja a animação e responda à prática. Uma resposta incorreta fica disponível para revisão durante a aula. Acertar salva a conclusão.
3. Selecione **Seguir esta trilha** em HSK 1 e abra **Como você se chama?**. O tutor recebe uma tentativa por rodada. A prática guiada já funciona sem chave.
4. Em **Nivelamento**, cada bloco tem quatro itens de escuta e quatro de leitura. O rascunho é salvo a cada escolha. O aluno pode sair, entrar novamente e retomar pelo histórico. Em desenvolvimento, o MP3 pendente de revisão impede a conclusão até a liberação. O resultado mostra as notas de escuta e leitura por bloco. Se você passar nos três blocos, verá **HSK 4 recomendado**. **Ver vocabulário HSK 4** abre o filtro sem alterar a trilha. **Aplicar recomendação** salva a escolha na conta. Enquanto as aulas desse nível estão em preparação, você pode consultar o vocabulário e revisar uma aula anterior.
5. Em **Vocabulário**, pesquise hanzi ou pinyin com marcas tonais e filtre por nível. A interface mostra a fonte e o estado da conferência. As definições importadas estão em inglês. As traduções em português das aulas são autorais.

## Fontes, importação e conferência

Os seis arquivos em data/upstream vêm de wordlists/exclusive/newest da versão **v1.4** de Complete HSK Vocabulary. A importação usa a forma simplificada e o pinyin tonal como chave de leitura e agrega as definições de CC-CEDICT já presentes na distribuição. A licença MIT e as informações da fonte acompanham o pacote. CC-CEDICT distribui os dados de dicionário sob CC BY-SA. O traçado usa hanzi-writer-data 2.0.1, derivado de Make Me a Hanzi, com os dados e a licença Arphic em web/public/strokes. A lista local de senhas comuns combina SecLists (10k-most-common) e entradas do projeto. Ao atualizar essa lista, revise a origem, a licença e os testes de cadastro.

- https://github.com/drkameleon/complete-hsk-vocabulary/releases/tag/v1.4
- https://www.mdbg.net/chinese/dictionary?page=cc-cedict
- https://github.com/chanind/hanzi-writer-data
- https://github.com/danielmiessler/SecLists
- https://www.chinesetest.cn/HSK

Para reimportar, execute `docker compose run --rm migrate python -m api.import_words`. O lote é transacional. A saída dá contagens por nível, lacunas e conflitos. No piloto, 5.673 combinações de hanzi e leitura passaram pela importação. O cruzamento com o PDF do programa oficial compara a grafia e o nível principal, sem atribuir automaticamente todas as acepções ou leituras ao currículo oficial. O vocabulário que o extrator não conseguiu confirmar continua identificado pela fonte. Para reproduzir o cruzamento, instale PyMuPDF==1.26.6, baixe o PDF “Test Syllabus” no portal HSK e execute `python -m scripts.check_syllabus CAMINHO_DO_PDF`. O script verifica o SHA-256 da edição antes de processar o texto. As questões de nivelamento são autorais. A calibração pedagógica com alunos permanece pendente.

## Preparar e revisar o áudio

Os 23 MP3 iniciais acompanham a pasta audio. Cada arquivo tem metadados com texto, modelo, versão, voz e velocidade. Ouça os arquivos em um reprodutor e compare com o texto do JSON correspondente. Confira tons, leitura em contexto, números, nomes e pausas. Após revisão por alguém proficiente em mandarim, aprove apenas os IDs conferidos. Por exemplo, para a primeira fala de apresentação:

```powershell
py -3.12 -m scripts.audio approve nome-0
```

A aprovação registra o hash dos bytes e o texto. A comparação com o manifesto detecta divergências nos arquivos. Restrinja a escrita do manifesto e dos MP3 a quem revisa o conteúdo. O Compose monta o catálogo em modo de leitura para a API. Um manifesto ilegível, malformado ou incompatível deixa o arquivo indisponível. Só a prévia técnica em loopback usa `preview.json` como alternativa, com a mesma verificação de roteiro e hash. A reprodução técnica não equivale à revisão linguística. O backend consulta o manifesto a cada reprodução. A montagem do diretório permite liberar material sem reconstruir a imagem. Para refazer a síntese local, instale Python 3.12 e FFmpeg no PATH e execute na raiz do projeto:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-audio.txt
curl.exe -fL https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/kokoro-int8-multi-lang-v1_0.tar.bz2 -o kokoro-model.tar.bz2
(Get-FileHash kokoro-model.tar.bz2 -Algorithm SHA256).Hash
tar -xf kokoro-model.tar.bz2
$env:KOKORO_DIR = (Resolve-Path kokoro-int8-multi-lang-v1_0).Path
.\.venv\Scripts\python -m scripts.audio generate
```

Confira o SHA-256 do arquivo antes de extraí-lo: 72c347230107ef8a31098ec4d468a605244beef5f1ed00db97efa13518800653. O gerador usa Kokoro 1.0 quantizado com sherpa-onnx, voz chinesa zf_xiaobei (ID 45). Reutiliza os arquivos com a mesma receita. Para refazer uma gravação específica, mova o MP3 antigo para outra pasta e execute o gerador com o ID. O aluno pode selecionar 0,75× ou 1× nas aulas.

## Tutor de apresentação

O servidor envia somente a mensagem de prática e as opções de dica revisadas dessa aula. Ele verifica o nível ativo e permite que o modelo selecione uma das duas intervenções. O servidor entrega o hanzi, o pinyin e a tradução correspondentes. O histórico livre de conversa não é persistido.

Para testar o provedor, confirme na sua conta Groq o identificador e a disponibilidade de um modelo Qwen e sua cota. Configure GROQ_MODEL, GROQ_API_KEY e TUTOR_ENABLED=true no .env e execute `docker compose up -d api`. A falha do provedor, o limite de cota, o tempo excedido e uma resposta fora do esquema acionam a dica fixa. A chave fica no serviço api.

## Verificações

O ambiente de desenvolvimento precisa de Node e Python apenas para executar ferramentas fora do Compose. Build e lint:

```powershell
Push-Location web
npm ci
npm run lint
npm run build
Pop-Location
```

### Proteção dos arquivos locais

Na raiz, execute `.\tests\check_private.ps1` antes do commit e na verificação semanal. O script confere exclusões, arquivos ignorados que já entraram no índice, materiais essenciais e `git diff --cached --check`. Revise também o diff, os recursos gerados e os caminhos copiados pelo Dockerfile com saída sanitizada. Mantenha credenciais e gravações privadas fora das pastas de conteúdo compartilhadas com a aplicação. A lista `data/passwords.txt` contém exemplos públicos de escolhas fracas, usados pelo cadastro. Não inclua nela senhas de usuários.

### Regressão semanal local

Use Python 3.12, Google Chrome e PostgreSQL descartável em loopback. Comece na raiz do projeto com o frontend compilado. Configure a autenticação do banco fora do repositório. A URL abaixo é um exemplo para uma instância exclusiva já criada. O usuário do banco de teste precisa de permissão para migrar.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt -r requirements-test.txt
$env:Path = (Resolve-Path .venv\Scripts).Path + ';' + $env:Path
$env:PYTHONUTF8 = '1'
$env:CHROME_BINARY = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
$env:MANDARIM_TEST_DB = '1'
$env:TUTOR_ENABLED = 'false'
$env:APP_ORIGIN = 'http://localhost:8080'
$env:TEST_ORIGIN = $env:APP_ORIGIN
$env:DATABASE_URL = 'postgresql+psycopg://127.0.0.1:5432/mandarim_test'
python -m compileall -q api scripts tests
python -m ruff check api scripts tests
python -m alembic upgrade head
python -m api.import_words
python -m pytest -q --tb=line tests/test_platform.py tests/test_search.py tests/test_security_review.py tests/test_media_session.py
```

A suíte verifica a sessão encerrada pelo status 401 com o cabeçalho `X-Session-State: expired`. Uma falha de credenciais mantém a resposta 401 sem esse indicador. Para repetir uma consulta ao painel, use **Tentar carregar o painel**. A ação faz apenas uma leitura adicional, sem reenviar a senha.

Para os percursos de navegador, use outro banco descartável vazio, como `mandarim_browser_test`, para isolar os contadores de autenticação. Ajuste `DATABASE_URL` e repita a migração e a importação. Abra os dois terminais com as mesmas variáveis e o mesmo Python. Em um deles, execute `python -m uvicorn api.main:app --host 127.0.0.1 --port 8080 --no-access-log`. Aguarde a inicialização e rode no outro terminal, em sequência, os comandos abaixo.

```powershell
python -m pytest -q --tb=line tests/browser_recovery.py
python -m tests.search_acceptance
python -m tests.browser_flow
```

Encerre a API de teste com Ctrl+C. Execute `python -m tests.browser_placement` com a porta 8080 livre. O teste cria e encerra sua própria API e usa um manifesto de áudio temporário. Ele compara as preferências padrão e regional nas larguras de 1120 e 390 px. Após a saída, um novo contexto do Chrome confirma a trilha, a conclusão da aula, a voz e os placares da conta.

Use uma instância de teste isolada também para o inventário de áudio e o atalho de recomendação. No primeiro terminal, configure `$env:APP_ORIGIN = 'http://127.0.0.1:4174'` para habilitar o inventário técnico e rode `python -m uvicorn api.main:app --host 127.0.0.1 --port 4175 --no-access-log`. Os dois ensaios abaixo usam somente leituras do servidor local em 4175. A sessão e o resultado do teste de atalho são simulados.

```powershell
$env:PREVIEW_TEST_ORIGIN = 'http://127.0.0.1:4175'
python -m tests.browser_recommendation
python -m tests.browser_audio_preview
```

Ao final, encerre a instância de teste e descarte apenas os bancos criados para essa execução. As falhas de rede, as respostas atrasadas, o microfone e os timbres alternativos usam simulações locais. As contas, o login, o salvamento e a retomada dos percursos integrados passam pela API e pelo PostgreSQL. Identifique no relatório a versão do Git, o diff local, a etapa e o comando de cada resultado. Registre apenas métodos, rotas, estados e contagens nos diagnósticos de autenticação.

## Próximas fases

| Trilha | Tarefa de conclusão planejada | Materiais e avaliação |
| --- | --- | --- |
| HSK 2 | Combinar horário e local (unidade disponível na prévia) | Diálogo e atividade de compreensão disponíveis. Revisão linguística das gravações pendente. |
| HSK 3 | Entender uma mudança de planos e sugerir alternativa | Pinyin sob demanda, áudio a 1× e revisão espaçada |
| HSK 4 | Explicar um problema e pedir solução | Produção escrita com avaliação complementar após revisão |
| HSK 5 | Resumir proposta e justificar decisão | Hanzi como padrão, comparação com modelo após nova tentativa |
| HSK 6 | Comparar argumentos e defender posição | Registro formal, avaliação complementar, áudio a 1× e 1,1× |

A expansão requer conteúdo revisado, tarefa de conclusão e persistência de progresso para cada nível. A prática oral opcional pode usar transcrição por iniciativa do aluno. A edição `piloto-1` avalia escuta e leitura dos blocos HSK 1 a 3. O HSK 4 é uma recomendação de estudo. Avaliar o HSK 4 exigirá uma nova edição, bloco próprio, conteúdo e áudio revisados, regras de pontuação com testes de limites e aprovação pedagógica. As tentativas anteriores devem manter sua edição e seus resultados.

## Registro da validação local

| Verificação | Execução e resultado |
| --- | --- |
| Backend | Seis grupos de testes passaram com PostgreSQL 16.2 real. Incluem 75 combinações de pontuação, cadastro duplicado concorrente, limite de login, CSRF, sessão expirada e revogada, isolamento de duas contas, submissão concorrente, repetição de bloco, nova tentativa e reimportação. |
| Frontend | ESLint, TypeScript e Vite passaram. Chromium exercitou cadastro, conclusão da primeira aula, traçado, tutor sem chave, áudio indisponível, rascunho, logout, novo login, retomada e busca de vocabulário. Largura móvel conferida em 390 px. A API do navegador usou a credencial limitada mandarim_app. |
| Importação | Lotes HSK 1–6 totalizaram 366, 253, 548, 1.063, 1.644 e 1.799 leituras respectivamente. O importador retornou zero conflitos e zero lacunas de definição ou leitura nesses lotes. O cruzamento automatizado encontrou 5.178 pares de grafia e nível no PDF oficial. |
| Áudio | Kokoro sintetizou 23 arquivos, e FFmpeg decodificou todos. O segundo percurso em Chromium reproduziu os 12 áudios de escuta e concluiu os três blocos. A aprovação dos áudios foi simulada em um diretório temporário exclusivo desse teste. |
| Tutor | Foram exercitados o modo sem chave, HTTP 429, JSON inválido e seleção fora do conjunto permitido. A integração ao vivo com Qwen depende de credencial e modelo da conta Groq. |
| Compose | A CLI validou a configuração. O ambiente oferecia PostgreSQL e Chromium locais e não dispunha de daemon Docker. A subida completa das imagens no Docker Desktop do Windows segue pendente. |

O segundo percurso pode ser reproduzido com o PostgreSQL de teste preparado, DATABASE_URL e MANDARIM_TEST_DB configurados, frontend compilado e porta 8080 livre. Execute `.\.venv\Scripts\python -m tests.browser_placement`. O teste inicia e encerra sua própria API e descarta o manifesto simulado. A pasta audio do projeto segue dependente de revisão linguística.

## Listas e voz

Em **Minhas listas**, crie ou renomeie uma lista e pesquise as palavras que deseja incluir. As listas e suas palavras pertencem à conta. A migração Alembic 003 adiciona essas tabelas e a preferência de voz. Em instalações existentes com a credencial limitada, execute também o passo de concessão de privilégios descrito no Compose.

Em **Configurações**, selecione a variedade e a voz, ouça a amostra e salve. Durante o estudo, uma gravação alternativa aprovada tem prioridade. Quando ela falta, o aluno ouve a gravação padrão e vê um aviso. O nivelamento usa o áudio fixo de cada questão. A prática oral usa o microfone após clicar em **Gravar minha voz** e permite ouvir e descartar a gravação na aba.

Para incluir uma alternativa revisada, use a pasta audio/voices/alternativa ou audio/voices/sichuan com o MP3 da frase e o manifesto reviewed.json no mesmo formato do áudio padrão. A amostra das configurações usa nome-0 em todas as variedades. Apenas a voz padrão possui amostra própria nesta entrega. O catálogo da Microsoft lista zh-CN-sichuan-YunxiNeural. A síntese depende da disponibilidade na região da conta, aprovação de custos e direitos de distribuição e revisão linguística. [Catálogo oficial do Azure Speech](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/language-support)
