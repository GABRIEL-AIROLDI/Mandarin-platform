# Verificação local de 8 de dezembro de 2026

| Etapa | Comandos e cenário | Evidência |
| --- | --- | --- |
| P0, proteção | git rev-parse --show-toplevel, git check-ignore --quiet | A pasta extraída e sua pasta superior estão sem .git. Em repositório temporário com as mesmas regras, nove caminhos privados foram ignorados e .env.example ficou disponível. A inspeção do índice real, do diff preparado e de segredos versionados depende de um checkout. Nenhuma operação Azure foi executada. |
| P0, linha de base | npm.cmd run lint, npm.cmd run build, python -m compileall -q api scripts tests, python -m ruff check api tests scripts, pytest, tests.browser_flow e tests.browser_placement | Verificações estáticas aprovadas, sete testes de API aprovados com PostgreSQL temporário. O Chrome concluiu o percurso de conta e retomada e os três blocos de nivelamento em duas larguras. |
| P1, busca | python -m tests.search_acceptance | Antes, bàba falhou. Depois, as cinco grafias localizaram 爸爸 com o filtro HSK 1. lǜ, lü4 e lv4 retornaram a mesma seleção. lu4 retornou entradas distintas. Houve resultados nos seis filtros. O texto exibido continua vindo das colunas originais. |
| P2, recomendação | python -m tests.browser_recommendation e test_regras em pytest | Antes, o botão de vocabulário estava ausente. Depois, a tentativa simulada HSK 4 abriu o filtro 4. As 75 combinações da regra cobrem empate e diferenças de escuta e leitura. Aplicar a recomendação continua sendo uma operação explícita. |
| P3, conteúdo | Catálogo da API, tests.browser_audio_preview e tests.browser_placement | Antes, o catálogo não tinha aula de nível 2. A unidade usa dois MP3 existentes com roteiros idênticos às falas do diálogo. Os 23 arquivos da prévia chegaram ao fim da reprodução no Chrome. O manifesto de revisão do teste é temporário. |
| P3, aprovação linguística | Inspeção de audio/reviewed.json | Pendente revisão da pronúncia de 我们下午三点见。 e 请在学校门口等我。 por pessoa habilitada. A reprodução na prévia usa o inventário técnico. |
| P4 a P6 | Inspeção de rotas, código React e catálogo de voz | Listas pessoais, captação de voz e seleção de variedade ainda estão pendentes na sequência de implementação. Azure depende de checkout verificável e aprovação de provedor, custos e roteiros. |

A API, o teste de interface com resultado simulado e o teste integrado com PostgreSQL são verificações distintas. Na primeira repetição da regressão, a origem da prévia foi herdada por engano e o teste que esperava recusa de áudio não revisado recebeu HTTP 200. A repetição usa a origem de teste localhost:8080.
Na busca com tom explícito, os resultados de lv4 e lü4 contêm lǜ. As duas primeiras páginas dos seis níveis retornaram 30 registros por página e nenhum identificador repetido entre as páginas do mesmo nível.
A repetição isolada passou nos sete testes de API e nos dois percursos de navegador. Em 1120 e 390 px, o navegador abriu a unidade HSK 2, reproduziu as duas falas até o fim, recebeu feedback após erro, concluiu a atividade e confirmou o estado Concluída após logout e novo login. Em seguida chegou a HSK 4 provisório e aplicou a recomendação. O pytest emitiu um aviso de depreciação de AnyIO no cliente de testes Starlette.

## Continuação de 11 de dezembro

P4 a P6 estão implementadas. O teste pytest de listas confirmou criação, renomeação, reabertura, exclusão de palavra, isolamento por conta e duas inclusões simultâneas com um único resultado. A migração de 002 para 003 foi executada sobre uma conta fictícia com aula concluída e preservou ambos os registros. A suíte de API passou com oito testes.

No Chrome, a suíte browser_flow percorreu listas, duas escolhas de voz padrão e uma regional com áudio simulado, troca de amostra, preferência salva, restauração e retorno à voz padrão quando faltou a alternativa. O teste da prática oral usou um microfone simulado, exercitou a recusa, a gravação, a reprodução de uma URL blob e o descarte. A janela de gravação não fez requisições de escrita. A primeira execução apontou ambiguidade no rótulo da voz, corrigida antes da repetição.

A conta Azure, o custo aplicável e os direitos para distribuir arquivos sintetizados aguardam aprovação. A revisão auditiva da unidade HSK 2 permanece pendente. O projeto agora possui repositório local Git e as regras de exclusão foram testadas contra o índice real.

| Verificação final | Comando | Estado | Evidência |
| --- | --- | --- | --- |
| Nivelamento em 1120 e 390 px | python -m tests.browser_placement em cada largura | aprovado | Após a correção de foco, cada execução reproduziu 12 MP3, registrou 24 respostas, exibiu três placares e aplicou HSK 4 provisório. Foi utilizado um manifesto simulado de revisão. |
| Listas, voz e prática oral | python -m tests.browser_flow | aprovado | Listas persistidas, preferência de voz recuperada e gravação local descartada com microfone simulado. |
| Persistência e migração | python -m pytest | aprovado | Oito testes passaram em PostgreSQL descartável. |
| Pronúncia e novas gravações regionais | Revisão humana e aprovação do provedor | bloqueado | A validação técnica de reprodução não certifica a pronúncia. As alternativas de voz foram exercitadas com amostras de teste. |
