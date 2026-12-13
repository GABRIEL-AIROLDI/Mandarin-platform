# Verificação local de 7 de dezembro de 2026

Windows, Chrome instalado, Python 3.12 da .venv e PostgreSQL 19.0 portátil. Cada rodada inicializou um cluster exclusivo em loopback com senha aleatória, migrou até head e importou o vocabulário. Foram usadas contas fictícias. O usuário de banco da suíte foi o proprietário do cluster. A suíte não verifica os privilégios do usuário de produção.

| Estado | Cenário | Comando | Evidência |
| --- | --- | --- | --- |
| aprovado | ESLint antes e depois | npm.cmd run lint em web | Saída 0 |
| aprovado | TypeScript e Vite antes e depois | npm.cmd run build em web | 29 módulos transformados nas duas versões |
| aprovado | Sintaxe e Ruff antes e depois | python -m compileall -q api scripts tests e, separadamente, python -m ruff check api tests scripts | 18 arquivos Python no escopo e All checks passed |
| aprovado | Linha de base funcional | python -m pytest -q --tb=line tests/test_platform.py, python -m tests.browser_flow e python -m tests.browser_placement | 6 testes passaram, percurso de estudo aprovado e três blocos completos no navegador |
| aprovado | API após alterações | python -m pytest -q --tb=line tests/test_platform.py | 7 testes passaram. Um aviso de depreciação de AnyIO no cliente de teste Starlette |
| aprovado | Isolamento das contas | Mesmo pytest, test_integridade_do_rascunho | B recebeu 404 na leitura e na alteração. A releu a escolha original |
| aprovado | CSRF e entradas inválidas | Mesmo teste de integridade e test_contas | Token ausente ou inválido recebeu 403. Estrutura ausente, lista ou opção 4 recebeu 422. Releitura preservou o rascunho. Com token válido, houve atualização |
| aprovado | Sessão revogada e expirada | Mesmo teste de integridade | Escrita recusada com 401, rascunho confirmado após novo login |
| aprovado | Registros de erro amostrados | Mesmo teste de integridade | Comparação da resposta de rejeição e do log capturado com senha fictícia, cookie e senha temporária do banco. O relatório usa apenas contagens e estados |
| aprovado | Repetição e concorrência | Mesmo pytest, test_tentativa e test_integridade_do_rascunho | Dois campos gravados em paralelo persistiram juntos. Repetição preservou o mapa. Duas submissões finais retornaram o mesmo resultado |
| aprovado | Limites de pontuação | Mesmo pytest, test_regras | Todas as 75 combinações de escuta e leitura dos três níveis. Total até 2 no primeiro bloco recomenda Fundamentos. Menos de 3 em qualquer competência retém o nível. Com pelo menos 3 em ambas, avança ou recomenda HSK 4 provisório no terceiro bloco |
| aprovado | Nivelamento desktop e móvel | python -m tests.browser_placement | 1120 e 390 px. Em cada largura, 12 áudios, 24 escolhas, blocos 1 a 3 identificados, foco por Tab e ausência de rolagem horizontal. A recomendação foi aplicada. O manifesto de aprovação de áudio foi simulado em pasta temporária |

A linha de base inicialmente encontrou dependências ausentes no Python do runtime. A instalação dos requirements na .venv e o cluster temporário resolveram o bloqueio. A primeira execução ampliada de browser_flow falhou porque o seletor de status também encontrou quatro avisos de áudio. O seletor foi restringido à mensagem de salvamento.

Fundamentos e HSK 1 oferecem duas aulas cada. HSK 2 a HSK 6 figuram como trilhas planejadas. O percurso de nivelamento tem três blocos. O catálogo, as rotas e a interface não apresentam entidade de projetos separados. Por isso o teste de reabertura usa progresso e rascunhos da conta. As alterações se concentram na interface, nas suítes e nas instruções de verificação. Não houve migração nova.

| Estado | Cenário | Comando | Evidência |
| --- | --- | --- | --- |
| aprovado | Conta e sessão no navegador | python -m tests.browser_flow | Cadastro, logout, login inválido com mensagem em português, login válido e aviso de expiração após expirar a sessão fictícia no banco |
| aprovado | Salvamento e retomada no navegador | python -m tests.browser_flow | A requisição de rascunho foi interrompida. A opção continuou marcada, o aviso indicou pendência e o botão de nova tentativa salvou. Após recarregar e depois sair e entrar, a mesma opção estava marcada e o painel mostrava uma de quatro aulas concluída |
| aprovado | Rotina semanal | Leitura da configuração existente e atualização da seção Verificações do README | Segundas às 09h00. A rotina já consulta o README e usa as suítes locais ampliadas |

Os ensaios de teclado e legibilidade verificaram foco e largura útil por bloco. Eles não constituem uma auditoria completa de acessibilidade. Os bancos de teste foram encerrados ao final.
