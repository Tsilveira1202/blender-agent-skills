# Matriz de compatibilidade

Verificação em 1º de dezembro de 2026. **Verificado** indica teste concluído. **Parcialmente verificado** indica teste limitado por escopo, plataforma ou capacidade. **Esperado** indica compatibilidade estrutural documentada. **Não testado** indica ausência de teste concluído. **Não suportado** indica ausência da capacidade no backend indicado.

| Agente | Windows | Linux | macOS |
| --- | --- | --- | --- |
| Codex CLI 0.171.0-alpha.13.2 | Descoberta, ativação automática do Router e leitura progressiva verificadas em três cenários pareados de planejamento com MXC em somente leitura. | Esperado estruturalmente. Sessão não testada. | Esperado estruturalmente. Sessão não testada. |
| Claude Code, Gemini CLI, Cursor, GitHub Copilot, OpenCode, Cline, Roo Code e Kiro | Esperado estruturalmente. Sessões não testadas. | Esperado estruturalmente. Sessões não testadas. | Esperado estruturalmente. Sessões não testadas. |
| Antigravity App, CLI e IDE | O CLI 1.5.15 listou o Router junto às especialidades Blender globais. Ativação isolada e comparação de contexto ficaram sem verificação. App e IDE sem teste de sessão. | Esperado estruturalmente. Sessões não testadas. | Esperado estruturalmente. Sessões não testadas. |
| Windsurf / Devin | Esperado para os caminhos de projeto documentados. Sessão não testada. | Esperado estruturalmente. Sessões não testadas. | Esperado estruturalmente. Sessões não testadas. |

No Windows, o instalador portátil foi exercitado em escopos isolados e o Skills CLI 1.9.1 copiou e listou o Router. O Blender MCP executou `audit_source_model` em uma cena descartável do Blender 5.3.0 com Safe Mode ativo e retornou `PASS`. A captura do viewport, outros validadores em sessão ao vivo e a importação em Unity, Godot, Unreal ou Roblox permanecem sem verificação. Consulte o [relatório de validação](validacao-universal.md).

A [pesquisa técnica](../audit/research.md) registra fontes, caminhos de descoberta e diferenças por agente. A [matriz em inglês](../../COMPATIBILITY.md) detalha as capacidades verificadas.
