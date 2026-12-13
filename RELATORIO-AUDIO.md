# Reprodução de áudio na prévia local

A aba da porta 4173 recebia HTML ao solicitar a sessão da API, o que impedia até a entrada na trilha. Na aplicação completa, a consulta a /api/audio/tons-0 devolvia HTTP 404. Havia 23 MP3, mas a rota exigia o manifesto de revisão linguística, ausente no projeto. O mesmo controle impedia concluir um bloco com áudio pendente.

A prévia antiga agora abre a aplicação local na porta 4174. Nessa origem a API aceita os arquivos inventariados em audio/preview.json depois de conferir o texto do roteiro e o SHA-256 do MP3. Uma cópia com bytes alterados foi recusada. As outras origens continuam exigindo o manifesto de revisão. A reprodução técnica não atesta a pronúncia.

| Seção | Primeiro clique no Chrome |
| --- | --- |
| Fundamentos, Os quatro tons | 4 de 4 até o fim |
| Fundamentos, Um primeiro cumprimento | 3 de 3 até o fim |
| HSK 1, Como você se chama? | 2 de 2 até o fim |
| HSK 1, De onde você é? | 2 de 2 até o fim |
| Nivelamento, blocos HSK 1, 2 e 3 | 4 de 4 até o fim em cada bloco |
| Trilhas de aula HSK 2 a 6 | Planejadas, sem gravações de aula no catálogo |
| Vocabulário e tutor textual | Sem controle de áudio próprio |

Para repetir, com a prévia ativa e CHROME_BINARY apontando para o Chrome, execute a partir da pasta do projeto:
    
    .\.venv\Scripts\python -m tests.browser_audio_preview

O teste cria um elemento de áudio novo para cada roteiro, com carregamento somente por clique, e aguarda o evento ended. Também foi conferido o botão Ouvir da primeira aula no navegador integrado.
Na rodada de regressão, ESLint, TypeScript, Vite, compilação Python e Ruff passaram. Os sete testes de API passaram com PostgreSQL descartável. O fluxo de cadastro, estudo e retomada passou. Em 1120 e 390 px, a suíte de nivelamento concluiu os três blocos e aplicou HSK 4 provisório com o manifesto simulado do teste. O pytest emitiu um aviso de depreciação do AnyIO no cliente Starlette.
