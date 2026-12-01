# Testes e evidências

Ambiente de verificação em 1º de dezembro de 2026: Windows, Python 3.14.7, Blender 5.3.0, Codex CLI 0.171.0-alpha.13.2, Skills CLI 1.9.1 e Node.js 24.18.0. Os [comandos completos de validação](../validation.md) e a [matriz](compatibilidade-universal.md) registram o escopo dos testes.

- Os 14 testes universais passaram, incluindo determinismo, idempotência, verificação sem escrita, checagem de referências e comparação com o inventário. O validador do Skill Creator aprovou a entrada Router.
- O instalador portátil cobriu instalação autônoma, troca Router ↔ Full, atualização, desinstalação seletiva, preservação de terceiros, bloqueio de conflitos e recuperação de interrupção. A suíte PowerShell original passou nos dez cenários isolados e no smoke.
- Os testes estáticos Full passaram. O Router passou nos casos A, B, D, E, F e emissão MCP. Isso cobre malha, rig e deformação, animação temporal, otimização, preparação de exportação, Pipeline State e QA Gate. A integração sintética Roblox passou.
- O caso C de encaixe de acessórios retornou `PARTIAL` no Blender 5.3.0 e falhou na asserção que exigia `PASS`. A mesma falha ocorreu no commit original com o mesmo binário.
- O Skills CLI copiou somente `using-blender`. Os 325 arquivos do manifesto da cópia coincidiram por SHA-256. O servidor Codex retornou uma skill no projeto Router e 96 no projeto Full. A instalação do host permaneceu visível fora desses escopos.
- A política de execução do Windows bloqueou a leitura de arquivos nas duas tentativas de ativação pelo Codex CLI. Um teste independente com entrada explícita selecionou Blender Director e Rigging e localizou os validadores corretos para o cenário de dedos deformados.
- O Blender MCP respondeu à inspeção da versão e da cena. A revisão automática bloqueou o payload do auditor na sessão ao vivo porque o pacote contém rotinas capazes de criar coleções e duplicar objetos. A auditoria passou em modo headless isolado.

## Benchmark

Os [46 cenários](../../benchmarks/cases.json) registram especialistas obrigatórios e opcionais. A medição do pacote encontrou 373 bytes de metadados no Router e 16.289 no Full, redução de 97,7%. Dividir caracteres por quatro dá uma estimativa de 93 e 4.072 tokens. As estimativas excluem caminhos, formatação específica do cliente e contexto de execução. Os 7.219 tokens do Antigravity vieram da medição inicial fornecida pelo usuário.

O teste manual Router encontrou 2 de 2 especialistas obrigatórios com zero documentos de especialidades desnecessárias nesse cenário. A comparação comportamental pareada permanece pendente. Consulte o [procedimento reproduzível](../../benchmarks/README.md) para Codex, Claude Code e Antigravity Neon e Hydrogen. O procedimento manual completo, incluindo verificação em engines, está na [validação em inglês](../validation.md).
