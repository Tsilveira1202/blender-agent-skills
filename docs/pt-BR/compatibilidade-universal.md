# Matriz de compatibilidade

Verificação em 1º de dezembro de 2026. **Verificado** indica teste concluído. **Parcialmente verificado** indica teste limitado por escopo, plataforma ou capacidade. **Esperado** indica compatibilidade estrutural documentada. **Não testado** indica ausência de teste concluído. **Não suportado** indica ausência da capacidade no backend indicado.

| Agente | Windows | Linux | macOS |
| --- | --- | --- | --- |
| Codex CLI 0.171.0-alpha.13.2 | Parcialmente verificado. A descoberta listou 1 Router / 96 Full nos projetos de teste. | Esperado estruturalmente. Sessão não testada. | Esperado estruturalmente. Sessão não testada. |
| Claude Code, Gemini CLI, Cursor, GitHub Copilot, OpenCode, Cline, Roo Code e Kiro | Esperado estruturalmente. Sessões não testadas. | Esperado estruturalmente. Sessões não testadas. | Esperado estruturalmente. Sessões não testadas. |
| Antigravity App, CLI e IDE | Esperado estruturalmente. Referência Unity instalada inspecionada. Sessão Blender não testada. | Esperado estruturalmente. Sessões não testadas. | Esperado estruturalmente. Sessões não testadas. |
| Windsurf / Devin | Esperado para os caminhos de projeto documentados. Sessão não testada. | Esperado estruturalmente. Sessões não testadas. | Esperado estruturalmente. Sessões não testadas. |

No Windows, o instalador portátil foi exercitado em escopos isolados. O Skills CLI 1.9.1 copiou e listou o Router. Blender 5.3.0 executou as validações aplicáveis registradas no [relatório](validacao-universal.md). A ativação automática e a leitura progressiva em sessões de agentes ainda exigem validação completa. A inspeção do Blender MCP respondeu. A execução de validadores na sessão ao vivo, a captura do viewport e a importação em Unity, Godot, Unreal ou Roblox permanecem sem verificação.

A [pesquisa técnica](../audit/research.md) registra fontes, caminhos de descoberta e diferenças por agente. A [matriz em inglês](../../COMPATIBILITY.md) detalha as capacidades verificadas.
