# Guia Técnico da Arquitetura

Este guia resume o funcionamento arquitetural do ecossistema **blender-skills** e referencia diretamente os documentos técnicos canônicos em `skills/`, evitando duplicação de regras.

---

## 1. Orquestração e Seleção Automática (`blender-director`)
- **Orquestrador:** [`skills/blender-director/SKILL.md`](../../skills/blender-director/SKILL.md)
- Os agentes de IA carregam os metadados `name`, `description` e `triggers` do frontmatter YAML de cada `SKILL.md`. Diante de uma tarefa complexa, a `blender-director` coordena automaticamente as Skills necessárias (`character-artist`, `rigging`, `accessory-fitting`, `animation`, `asset-optimization`, `qa-review`, exportadores de engines e guias de estilo).
- **Exclusão de Descoberta:** Documentação compartilhada, perfis e helpers residem em [`skills/references/`](../../skills/references/) com exclusão configurada na descoberta do agente (`"exclude": ["references"]` no `skills.json` do Antigravity), mantendo caminhos relativos `../references/...` 100% funcionais sem poluir o catálogo de Skills ativas.

---

## 2. Pipeline em 9 Estágios e Perfis de Produção
- **Mapa de Estágios:** [`skills/references/asset-pipeline.md`](../../skills/references/asset-pipeline.md)
- **Perfis Consolidados:** [`skills/references/pipeline/profiles.json`](../../skills/references/pipeline/profiles.json) (`v1.0.0`)
- Cada tarefa seleciona `asset_profile` + `task_type` + `engine_profile`. Estágios fora do escopo do `task_type` são marcados como `NOT_APPLICABLE`, enquanto os estágios ativos exigem evidência executável antes de avançar:
  1. **Auditoria de Origem** (`audit_source_model.py`)
  2. **Preparação e Limpeza Geométrica** (`COL_Backup` + retopo/UV/normais + reauditoria)
  3. **Rigging e Skinning** ([`skills/rigging/SKILL.md`](../../skills/rigging/SKILL.md) -> `audit_rig_and_weights.py`)
  4. **Validação de Deformação** (`audit_deformation.py` em repouso e poses extremas)
  5. **Integração de Acessórios** ([`skills/accessory-fitting/SKILL.md`](../../skills/accessory-fitting/SKILL.md) -> `inspect_rig_and_bounds.py`, `create_and_align_socket.py`, `check_mesh_clearance.py`, `transfer_accessory_weights.py`)
  6. **Animação e Validação Temporal** ([`skills/animation/SKILL.md`](../../skills/animation/SKILL.md) -> `audit_animation_temporal.py`)
  7. **Otimização de Assets** ([`skills/asset-optimization/SKILL.md`](../../skills/asset-optimization/SKILL.md) -> `audit_asset_optimization.py`)
  8. **QA Gate Independente** ([`skills/qa-review/SKILL.md`](../../skills/qa-review/SKILL.md) -> `run_qa_gate.py`)
  9. **Exportação e Maturidade** ([`skills/export-pipeline/SKILL.md`](../../skills/export-pipeline/SKILL.md) -> `audit_export_readiness.py`)

---

## 3. Validadores Executáveis, Safe-Mode MCP e Biblioteca Compartilhada
- **Helpers Compartilhados:** [`skills/references/pipeline/blender_common_helpers.py`](../../skills/references/pipeline/blender_common_helpers.py)
- **Empacotador e Validador AST:** [`skills/blender-director/scripts/prepare_mcp_script.py`](../../skills/blender-director/scripts/prepare_mcp_script.py)
- **Regras MCP:** [`skills/references/mcp-integration.md`](../../skills/references/mcp-integration.md) e [`skills/references/mcp-tools.md`](../../skills/references/mcp-tools.md)
- O utilitário `prepare_mcp_script.py` valida segurança AST (`--action check-safe-mode`) em todos os validadores, injeta automaticamente helpers e limites do `profiles.json` para execução via `execute_blender_code` (`--action emit-mcp`) ou executa via CLI headless (`--action run-cli`).

---

## 4. Persistência de Contexto e QA Gate Independente
- **Gerenciador de Estado:** [`skills/blender-director/scripts/pipeline_state.py`](../../skills/blender-director/scripts/pipeline_state.py)
- Persiste manifestos, JSONs brutos e evidências visuais em `<workdir>/.blender_pipeline/<task_id>/` com caminhos relativos portáteis, evitando perda de contexto em sessões longas ou compactações.
- **QA Gate (`run_qa_gate.py`):** Audita somente artefatos reais em disco (nunca confia cegamente em resumos em texto), detecta contradições entre métricas numéricas e ergonomia visual, aplica o modelo de maturidade em 4 estados (`PREPARED_FOR_EXPORT` -> `EXPORTED` -> `IMPORTED_IN_ENGINE` -> `VALIDATED_IN_ENGINE`) e classifica em `PASS`, `PASS WITH NOTES`, `PARTIAL` ou `FAIL`.
- Consulte [`skills/qa-review/references/qa-verdict-template.md`](../../skills/qa-review/references/qa-verdict-template.md) e [`skills/references/validation-checklist.md`](../../skills/references/validation-checklist.md).

---

## 5. Exportação para Engines Suportadas
- **Unity:** [`skills/unity-export/SKILL.md`](../../skills/unity-export/SKILL.md) e [`skills/export-pipeline/references/engine-import.md`](../../skills/export-pipeline/references/engine-import.md) (`unity_humanoid`, `unity_generic`)
- **Godot 4:** [`skills/godot-export/SKILL.md`](../../skills/godot-export/SKILL.md) (`godot4_glb`, exportação GLB/GLTF, convenções de colisão)
- **Unreal Engine 5:** [`skills/unreal-export/SKILL.md`](../../skills/unreal-export/SKILL.md) (`unreal5_fbx`, `LOD0..N`, proxies convexos `UCX_`, sockets `SOCKET_`)
- **Roblox Studio:** [`skills/roblox-export/SKILL.md`](../../skills/roblox-export/SKILL.md) (`roblox_experience` vs. `roblox_marketplace`, R15 vs. Custom Rig, `SurfaceAppearance`, `_Att`, `_InnerCage`/`_OuterCage`, limites em studs)

---

## 6. Criando Novas Skills e Validadores
1. **Nova Skill:** Adicione `skills/<nome>/SKILL.md` com cabeçalho YAML MIT padrão, `triggers` objetivos e links relativos `../references/...`. Atualize o catálogo com `python -B install/generate_skills_guide.py`.
2. **Novo Validador:** Escreva código compatível com Safe Mode AST (sem classes, lambdas ou imports bloqueados — siga [`blender_common_helpers.py`](../../skills/references/pipeline/blender_common_helpers.py)), registre em `SCRIPT_REGISTRY` no [`prepare_mcp_script.py`](../../skills/blender-director/scripts/prepare_mcp_script.py), adicione testes sintéticos positivos/negativos em [`skills/references/pipeline/tests/`](../../skills/references/pipeline/tests/) e execute `--action check-safe-mode` + testes direcionados `--only`.

---

## 7. Backlog Futuro (Fora do Escopo de `v0.1.0-beta.1`)
- Instaladores nativos POSIX (`bash`/`zsh`) para Linux e macOS.
- Testes automatizados de importação e runtime diretamente dentro das engines (Unity, Godot, Unreal e Roblox Studio).
- Verificação diagnóstica opcional de configuração de servidores Blender MCP por agente.
