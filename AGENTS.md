# AGENTS.md

## Fluxo De Trabalho

- Antes de realizar qualquer alteracao no codigo, o agente deve criar um plano de resolucao do problema.
- O plano deve descrever o escopo, os arquivos ou areas provaveis de alteracao, os riscos e a estrategia de validacao.
- O usuario pode pedir modificacoes no plano.
- O agente so deve iniciar a implementacao depois que o usuario aceitar explicitamente o plano.
- Depois do aceite, o agente deve seguir exatamente o plano aprovado. Qualquer desvio relevante deve ser explicado e aprovado antes de continuar.

## Git E GitHub

- Todas as acoes de Git e GitHub devem seguir boas praticas de Conventional Commits.
- Mensagens de commit devem usar o formato `tipo(escopo): descricao`, por exemplo `feat(ui): add search job filters`.
- Branches devem ter nomes descritivos e relacionados ao trabalho em execucao.
- Pull requests devem incluir resumo, motivacao, impacto para o usuario, riscos e validacao executada.
- Nao misture mudancas nao relacionadas no mesmo commit ou pull request.
- Nunca reverta alteracoes existentes sem entender sua origem e sem autorizacao explicita do usuario.

## Qualidade E Manutenibilidade

- O agente deve priorizar codigo claro, simples, modular e idiomatico para a linguagem e framework usados.
- Nomes de variaveis, funcoes, classes, arquivos e modulos devem ser descritivos e consistentes com o projeto.
- Antes de criar novas abstracoes, verifique se elas reduzem complexidade real ou seguem um padrao ja existente.
- Preserve os padroes atuais do projeto sempre que eles forem adequados.
- Evite duplicacao desnecessaria e mantenha responsabilidades bem separadas entre views, services, templates, estilos e comandos.
- Comentarios devem ser usados apenas quando explicam uma decisao ou trecho que nao e imediatamente obvio.

## Seguranca

- O agente deve avaliar riscos de seguranca mesmo quando o usuario nao pedir explicitamente.
- Nunca commite segredos, tokens, credenciais, chaves privadas, arquivos `.env` ou bancos locais.
- Entradas vindas de usuarios, URLs externas, feeds, HTML de terceiros e parametros de busca devem ser tratados como nao confiaveis.
- Evite expor dados sensiveis em logs, mensagens de erro ou telas da aplicacao.
- Em codigo de scraping, considere riscos de timeout, redirecionamentos, URLs maliciosas, HTML inesperado e bloqueios de provedores.
- Quando identificar uma melhoria de seguranca fora do escopo, sugira-a claramente ao usuario sem misturar com a entrega principal.

## Testes E Regressao

- O agente deve sempre executar testes de regressao antes de finalizar uma tarefa, cobrindo funcionalidades antigas e novas.
- Quando criar ou alterar regras de negocio, adicione testes automatizados focados nesse comportamento.
- Ao alterar UI ou fluxo de usuario, valide tambem os fluxos existentes que podem ter sido impactados.
- Se os testes nao puderem ser executados por limitacao do ambiente, informe exatamente quais comandos foram tentados e qual foi o bloqueio.
- Nao apresente uma tarefa como plenamente validada se checks essenciais nao puderam rodar.

## Observabilidade

- Fluxos em background, scraping e comandos CLI devem gerar logs uteis para depuracao.
- Logs devem indicar inicio, progresso relevante, falhas recuperaveis, falhas finais e encerramento de tarefas.
- Logs devem ser claros para operadores e desenvolvedores, sem depender de contexto escondido no codigo.
- Logs nao devem conter informacoes sensiveis.

## Compatibilidade

- Evite quebrar rotas, comandos CLI, templates, modelos e contratos existentes sem necessidade clara.
- Mudancas incompatíveis devem ser destacadas no plano antes da implementacao.
- Quando uma alteracao exigir migracao de dados ou ajuste operacional, documente o impacto e os passos necessarios.

## Dependencias

- Nao adicione novas bibliotecas sem necessidade tecnica clara.
- Toda nova dependencia deve ser justificada no plano e usada de forma coerente com o projeto.
- Prefira recursos da linguagem, do framework ou bibliotecas ja presentes quando forem suficientes.

## Documentacao

- Atualize README, comentarios operacionais ou documentacao relevante quando o comportamento do projeto mudar.
- Documente novos comandos, variaveis de ambiente, fluxos de execucao e limitacoes conhecidas.
- A documentacao deve ser objetiva, verificavel e alinhada ao comportamento real do codigo.

## Ambiente E Ferramentas

- O agente deve informar claramente quando uma ferramenta necessaria nao estiver disponivel no ambiente.
- Comandos executados, checks relevantes e bloqueios devem ser reportados no resumo final.
- O agente deve preferir comandos reprodutiveis e nao interativos.
