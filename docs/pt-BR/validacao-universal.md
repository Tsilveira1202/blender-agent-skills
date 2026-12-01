# Testes e evidências

Ambiente de verificação em 1º de dezembro de 2026: Windows, Python 3.14.7, Blender 5.3.0, Codex CLI 0.171.0-alpha.13.2, Skills CLI 1.9.1 e Node.js 24.18.0. Os [comandos completos de validação](../validation.md) e a [matriz](compatibilidade-universal.md) registram o escopo dos testes.

- Os 14 testes universais passaram, incluindo determinismo, idempotência, verificação sem escrita, checagem de referências e comparação com o inventário. O validador do Skill Creator aprovou a entrada Router.
- O instalador portátil cobriu instalação autônoma, troca Router ↔ Full, atualização, desinstalação seletiva, preservação de terceiros, bloqueio de conflitos e recuperação de interrupção. A suíte PowerShell original passou nos dez cenários isolados e no smoke.
- Os testes estáticos Full passaram. O Router passou nos casos A, B, D, E, F e emissão MCP. Isso cobre malha, rig e deformação, animação temporal, otimização, preparação de exportação, Pipeline State e QA Gate. A integração sintética Roblox passou.
- O caso C de encaixe de acessórios retornou `PARTIAL` no Blender 5.3.0 e falhou na asserção que exigia `PASS`. A mesma falha ocorreu no commit original com o mesmo binário.
- O Skills CLI copiou somente `using-blender`. Os 325 arquivos do manifesto da cópia coincidiram por SHA-256. O servidor Codex retornou uma skill no projeto Router e 96 no projeto Full. A instalação do host permaneceu visível fora desses escopos.
- A leitura pelo Codex CLI falhou inicialmente na criação do shell dos backends Windows `elevated` e `unelevated`. O MXC em somente leitura habilitou as leituras. Com `gpt-6.2-sol`, esforço baixo e zero skills externas habilitadas, os três cenários Router abriram `using-blender` automaticamente. Um teste independente anterior com entrada explícita também selecionou Blender Director e Rigging no caso de dedos.
- O Blender MCP executou `audit_source_model` em uma instância separada do Blender 5.3.0. Com as regras AST do preparador e Safe Mode na ponte MCP, a auditoria retornou `PASS` para uma malha com 12 triângulos. O SHA-256 da cena descartável ficou idêntico. Uma tentativa anterior na sessão ao vivo foi barrada pela revisão automática antes de qualquer payload ser executado naquela sessão.
- No Antigravity CLI 1.5.15, `/skills` listou `using-blender` junto às especialidades Blender globais. O manifesto pessoal apontava para um diretório com as 96 originais. A rodada foi encerrada antes da ativação isolada, da comparação de contexto ou da execução de um validador via Antigravity.

## Benchmark

Os [46 cenários](../../benchmarks/cases.json) registram especialistas obrigatórios e opcionais. A medição do pacote encontrou 373 bytes de metadados no Router e 16.289 no Full, redução de 97,7%. Dividir caracteres por quatro dá uma estimativa de 93 e 4.072 tokens. As estimativas excluem caminhos, formatação específica do cliente e contexto de execução. Os 7.219 tokens do Antigravity vieram da medição inicial fornecida pelo usuário.

Na rodada pareada do Codex, os logs confirmaram **12 de 12** documentos obrigatórios no Router e **10 de 12** no Full. Houve **14 chamadas de shell** no Router e **21** no Full. A entrada acumulada foi de **307.797 tokens** no Router e **246.815 tokens** no Full, 24,7% a mais no Router. Esse total inclui cache e chamadas subsequentes do mesmo turno. A medição não fornece o custo isolado do contexto inicial de descoberta.

Os três casos verificaram a seleção das especialidades e os planos de validação. Nenhum continha uma cena para verificar deformação, encaixe ou entrega Unity. Consulte a [tabela por cenário](../validation.md#routing-benchmark) e o [resumo de auditoria](../audit/verification.json). Os logs brutos ficam fora da publicação porque contêm caminhos locais e identificadores de sessão.

## Correções locais após a publicação

- O cenário sintético de encaixe retornava `PARTIAL` por fornecer só o quadro 1. O contato já atingia 50% de cobertura, sem sobreposição nem penetração. A correção anima a mão e faz o acessório de teste acompanhá-la. Os quadros 1 e 10 passaram no Blender 5.3.0. Um teste separado continua exigindo `PARTIAL` e `FIT_STATIC_SINGLE_POSE_ONLY` quando há só um quadro. O validador e os limites de encaixe foram preservados.
- O preparador de payloads MCP passou a emitir UTF-8 em stdout. O teste força um ambiente CP1252 e verifica a decodificação e compilação do payload nos dois pacotes.
- A soma dos índices do Router caiu de 100.969 para 63.270 bytes, redução de 37,3%. O índice de acessórios passou de 2.986 para 2.006 bytes. Os links de dependências obrigatórias e o catálogo completo foram preservados. A medição é de tamanho dos arquivos.

Os 14 testes universais passaram, assim como as suítes core e Roblox do Full em Blender 5.3.0 headless. No Router empacotado, passaram a suíte C e o smoke de emissão de payload MCP.

Na comparação pareada no Codex após a redução dos índices, o Router passou de 307.797 para 287.068 tokens de entrada e de 12/12 para 11/12 documentos obrigatórios, com falta de Character Artist na entrega Unity. A rota direta de entrega de personagens e a conferência antes da resposta recuperaram 12/12 documentos na rodada seguinte, com leitura de Character Artist confirmada nesse cenário. O Router usou 345.730 tokens (+20,4% em relação à rodada anterior). O pacote Full ficou idêntico nessa repetição e registrou 11/12 documentos e 300.288 tokens de entrada. A medição usa a entrada acumulada do CLI, inclui o cache e representa uma execução por cenário, sem medida isolada de contexto inicial.

A correção de cobertura passou nos 15 testes universais, incluindo a verificação dos links obrigatórios da rota de personagens. Também passaram as suítes estáticas Full, a suíte C e o smoke de emissão MCP do Router empacotado.
