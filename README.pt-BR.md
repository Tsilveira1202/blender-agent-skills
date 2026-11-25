# blender-skills (Português BR)

[![Version](https://img.shields.io/badge/version-v0.1.0--beta.1-orange.svg)](./VERSION)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)

> **Pré-lançamento (`v0.1.0-beta.1`):** Ecossistema profissional com portões de validação para produção 3D no **Blender + Blender MCP**, integrado a agentes de IA (**Google Antigravity**, **Claude Code**, **OpenAI Codex**) e engines de jogos (**Unity**, **Godot 4**, **Unreal Engine 5**, **Roblox Studio**).

🇺🇸 **English:** [`README.md`](./README.md) | ⚡ **Início Rápido:** [`QUICKSTART.md`](./QUICKSTART.md) | 📚 **Catálogo Dinâmico:** [`SKILLS_GUIDE.md`](./SKILLS_GUIDE.md)

---

## 1. Objetivo e Origem do Projeto

O repositório **blender-skills** empacota e evolui o projeto open-source [`arjun988/blender-skills`](https://github.com/arjun988/blender-skills) (licença MIT) para um pipeline completo de produção 3D **verificável por código**. Por meio da orquestradora [`blender-director`](./skills/blender-director/SKILL.md), o agente executa validadores padronizados em Blender MCP, persiste resultados entre sessões e submete cada entrega a um QA Gate independente.

---

## 2. Principais Funcionalidades

- **Catálogo Especializado:** `96` Skills ativas de modelagem, rigging, encaixe de acessórios, animação, otimização, QA, estilos visuais e exportação ([`SKILLS_GUIDE.md`](./SKILLS_GUIDE.md)).
- **Pipeline em 9 Estágios com Portões de Qualidade:** Auditoria inicial -> Limpeza geométrica -> Rigging/Skinning -> Deformação -> Encaixe de acessórios -> Validação temporal de animações -> Otimização -> QA Gate -> Exportação ([`skills/references/asset-pipeline.md`](./skills/references/asset-pipeline.md)).
- **Validadores Safe-Mode MCP e Perfis Consolidados:** `prepare_mcp_script.py` verifica segurança AST, injeta `blender_common_helpers.py` e aplica metas de `22` perfis de asset e `7` perfis de engine definidos em [`profiles.json`](./skills/references/pipeline/profiles.json).
- **Encaixe Preciso de Acessórios (`accessory-fitting`):** Sockets `SOCKET_*` / ossos, transferência de pesos, checagem de interpenetração BVH, cobertura percentual de contato e transparência em malhas abertas.
- **QA Gate Independente e Persistência:** `run_qa_gate.py` audita artefatos gravados pelo `pipeline_state.py`, detecta contradições entre números e ergonomia visual, aplica maturidade de exportação em 4 estados e emite veredito (`PASS`, `PASS WITH NOTES`, `PARTIAL`, `FAIL`).
- **Suporte Completo ao Roblox Studio (`roblox-export`):** Diferenciação rigorosa entre **Experiências** (custom rigs, `20.000` tris/`65.535` verts por `MeshPart`) e **Marketplace** (`10.742` R15 / `4.000` acessórios, `_Att`, `_InnerCage`/`_OuterCage`).

---

## 3. Arquitetura Resumida

```text
Prompt em Linguagem Natural (Antigravity / Claude Code / Codex)
      │
      ▼
skills/blender-director/SKILL.md ──▶ Orquestra Skills especializadas
      │
      ├── skills/<skill>/SKILL.md + scripts/*.py
      ├── skills/references/            (guias compartilhados, profiles.json, helpers, testes)
      └── <workdir>/.blender_pipeline/  (estado persistente, JSONs brutos, capturas visuais)
```

A pasta [`skills/references/`](./skills/references/) permanece centralizada e excluída do registro ativo de Skills no Antigravity (`"exclude": ["references"]`), preservando caminhos relativos `../references/...` tanto no repositório quanto na instalação final. Mais detalhes em [`docs/pt-BR/guia-tecnico.md`](./docs/pt-BR/guia-tecnico.md) e [`docs/pt-BR/politica-de-testes.md`](./docs/pt-BR/politica-de-testes.md).

---

## 4. Agentes Suportados e Engines Contempladas

- **Agentes de IA (Windows):** Google Antigravity (`skills.json`), Claude Code (Junctions em `~/.claude/skills`), OpenAI Codex (descoberta nativa em `~/.agents/skills` ou Junctions em pasta customizada).
- **Software 3D:** Blender 4.x / 5.x com Blender MCP ou CLI headless.
- **Engines:** Unity, Godot 4, Unreal Engine 5 e Roblox Studio.

> Consulte o nível exato de comprovação (estrutural vs. sintético vs. runtime na engine) em [`COMPATIBILITY.md`](./COMPATIBILITY.md).

---

## 5. Pré-requisitos

- **Windows 10/11** com PowerShell 5.1+ ou 7+ (sem necessidade de privilégios administrativos)
- **Git for Windows** (com Git Credential Manager ou SSH caso o repositório esteja privado — nunca salve tokens)
- **Python 3.10+** (testes estáticos, QA Gate, persistência e geração de catálogo)
- **Blender 4.x / 5.x + Blender MCP** configurados no agente

---

## 6. Instalação Rápida e Manutenção

```powershell
# Clonar o repositório
git clone https://github.com/Tsilveira1202/blender-skills.git
cd blender-skills

# Instalar globalmente nos agentes detectados (Antigravity, Claude Code, Codex)
powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Install -SourcePath .

# Ou instalar diretamente do GitHub em versão/agentes específicos:
powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Install -Version v0.1.0-beta.1 -Agents antigravity,claude-code,codex
```

### Comandos de Manutenção

```powershell
# Consultar versão instalada, edições locais e backups
powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Status

# Consultar versões disponíveis no repositório remoto
powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Versions

# Atualizar com segurança (detecta edições locais via SHA-256, cria backup e faz rollback em erro)
powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Update

# Recuperar instalação anterior a partir do backup
powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Recover

# Desinstalar apenas os componentes do ecossistema (preserva Skills de terceiros e MCPs)
powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Uninstall
```

Guia completo (incluindo acesso a repositórios privados e solução de problemas): [`docs/pt-BR/instalacao.md`](./docs/pt-BR/instalacao.md)

---

## 7. Exemplos de Utilização

Consulte `13` prompts naturais prontos para uso (sem precisar listar manualmente todas as Skills) em [`examples/prompts-pt-BR.md`](./examples/prompts-pt-BR.md).

---

## 8. Limitações Conhecidas

- **Skills CLI (`npx skills add`) é incompleto:** Testes isolados confirmaram que o `npx skills add` lista/instala apenas diretórios com `SKILL.md`, omitindo a pasta compartilhada `skills/references/` (`profiles.json` e `blender_common_helpers.py`). Utilize sempre o instalador oficial [`install/blender-skills.ps1`](./install/blender-skills.ps1).
- **Sem testes automatizados dentro das engines:** A validação executável cobre preparação e exportação no Blender; importação e execução final em Unity, Godot, Unreal e Roblox Studio permanecem dependentes de validação no editor correspondente.
- **Instalador automatizado focado em Windows:** Suporte Linux/macOS com instalador shell dedicado está no backlog futuro (os módulos Python já são portáveis).

---

## 9. Licenciamento e Créditos

- **Licença:** MIT License ([`LICENSE`](./LICENSE)).
- **Créditos:** Derivado de [`arjun988/blender-skills`](https://github.com/arjun988/blender-skills) (`Copyright (c) 2026 blender-skills contributors`), expandido com pipeline em 9 estágios, `accessory-fitting`, `roblox-export`, validadores Safe-Mode, QA Gate, instalador Windows e documentação bilíngue ([`THIRD_PARTY_NOTICES.md`](./THIRD_PARTY_NOTICES.md)).
