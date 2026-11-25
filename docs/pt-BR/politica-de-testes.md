# Política Oficial de Testes Direcionados por Impacto

Para equilibrar rigor técnico com baixo tempo e custo de execução, o repositório **blender-skills** adota uma política incremental baseada em impacto — **sem reduzir os critérios de qualidade exigidos dos assets 3D produzidos**.

> Referência original do executor de testes: [`skills/references/pipeline/tests/README.md`](../../skills/references/pipeline/tests/README.md)

---

## Matriz de Escopo por Tipo de Alteração

| Tipo de alteração | Validação necessária | Comando / Alvo | Resultados reutilizados |
|---|---|---|---|
| **Documentação** (`*.md`) | Sintaxe e referências relativas afetadas | `python -B skills/references/pipeline/tests/run_all_tests.py --static-only` | Suítes Blender não afetadas |
| **Metadados de uma Skill** (`SKILL.md`) | Validação do `SKILL.md` modificado + catálogo | `python -B install/generate_skills_guide.py --check` e `--static-only` | Suítes Blender |
| **Perfil de produção** (`profiles.json`) | Esquema estático + testes apenas do perfil afetado | Ex.: `python -B skills/references/pipeline/tests/test_roblox_integration.py --only static,rbx2` | Perfis inalterados |
| **Script individual** (`scripts/*.py`) | Safe-Mode AST + casos específicos e dependentes diretos | `prepare_mcp_script.py --action check-safe-mode` + `--only ...` | Suítes independentes |
| **Integração com engine** (`*-export`) | Testes específicos da integração modificada | Ex.: `test_roblox_integration.py` ou `--only suite_e` | Demais engines |
| **Biblioteca compartilhada** (`blender_common_helpers.py`) | Safe-Mode AST + componentes dependentes | `--static-only` + alvos afetados via `--only` | Suítes não afetadas |
| **Instalador** (`install/*.ps1`) | Sintaxe PowerShell AST + suíte isolada | `powershell -NoProfile -ExecutionPolicy Bypass -File install/test_installer.ps1` | Suítes Blender |
| **Alteração arquitetural de alto impacto** | Regressão abrangente | `python -B skills/references/pipeline/tests/run_all_tests.py --mode full` | — |
| **Publicação de versão estável** | Suíte completa em Blender headless | `python -B skills/references/pipeline/tests/run_all_tests.py --mode full` | — |

---

## Modos do Runner e Critérios de Reutilização

- **`--static-only`**: Verificação pura em Python (frontmatter YAML, JSON de perfis, sintaxe/`py_compile`/AST, Safe Mode AST, links relativos, portabilidade e ausência de `__pycache__`).
- **`--mode targeted`**: Modo rápido padrão (`static` + testes portáteis de persistência/QA `suite_f` e `rbx7`, sem iniciar Blender headless).
- **`--mode full`**: Regressão sintética completa (`Suites A–F`, `emit_mcp`, `RBX-1..7`), reservada para refatorações profundas e versões estáveis.
- **`--only` / `--core-only` / `--roblox-only`**: Execução pontual em validadores modificados.

### Regras Operacionais
1. Resultados anteriores só são reutilizados quando código, perfis, entradas, dependências e ambiente relevante permanecem equivalentes.
2. Nunca reutilize resultados antigos para certificar um componente alterado.
3. Em caso de falha: identifique a causa, corrija apenas o componente afetado e reexecute somente os testes afetados e seus dependentes diretos — sem reiniciar toda a suíte automaticamente.
4. A otimização dos testes de manutenção **nunca** relaxa as tolerâncias ou portões de qualidade aplicados aos modelos 3D nos estágios 1–9.
