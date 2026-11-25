# Guia de Instalação, Manutenção e Recuperação (PT-BR)

A instalação oficial no Windows é realizada pelo script modular [`install/blender-skills.ps1`](../../install/blender-skills.ps1) — idempotente, parametrizável e sem necessidade de privilégios administrativos.

---

## 1. Pré-requisitos

O instalador verifica os pré-requisitos automaticamente e orienta o usuário quando algo falta, **sem instalar dependências externas automaticamente**:

| Componente | Uso | Onde Obter Manualmente |
|---|---|---|
| **PowerShell 5.1+ / 7+** | Executar `install/blender-skills.ps1` | Nativo no Windows 10/11 |
| **Git for Windows** | Clonar/atualizar diretamente do GitHub | https://git-scm.com/download/win |
| **Python 3.10+** | Testes estáticos, QA Gate, estado persistente e catálogo dinâmico | https://www.python.org/downloads/ |
| **Blender 4.x / 5.x + Blender MCP** | Execução real em cena 3D | https://www.blender.org/download/ |
| **Node.js / npx** *(opcional)* | Inspeção opcional via Skills CLI | https://nodejs.org/ |

> Não exige administrador: NTFS Directory Junctions funcionam normalmente em nível de usuário sob `%USERPROFILE%`.

---

## 2. Mecanismo de Descoberta por Agente

| Agente | Diretório Centralizado | Mecanismo Configurado |
|---|---|---|
| **Google Antigravity** | `%USERPROFILE%\.agents\skills\` | Atualiza `%USERPROFILE%\.gemini\config\skills.json` garantindo `"exclude": ["references"]` e preservando entradas existentes |
| **Claude Code** | `%USERPROFILE%\.agents\skills\` | Cria NTFS Directory Junctions em `%USERPROFILE%\.claude\skills\` apontando para `%USERPROFILE%\.agents\skills\` (sem duplicação) |
| **OpenAI Codex** | `%USERPROFILE%\.agents\skills\` | Descoberta nativa em `%USERPROFILE%\.agents\skills\` quando instalado no diretório global padrão (cria Junctions em `-CodexSkillsDir` apenas em `-TargetDir` customizado) |

> **Isolamento:** O instalador **nunca** altera `mcp_config.json`, `settings.json`, `config.toml` ou Skills de terceiros existentes.

---

## 3. Autenticação em Repositório Privado

Enquanto `https://github.com/Tsilveira1202/blender-skills` estiver privado, utilize a autenticação do próprio sistema Git — **nunca armazene tokens em URLs ou scripts**:

- **HTTPS via Git Credential Manager (Recomendado):**
  ```powershell
  git config --global credential.helper manager
  git ls-remote https://github.com/Tsilveira1202/blender-skills.git
  ```
- **Via SSH:** Passe `-RepoUrl git@github.com:Tsilveira1202/blender-skills.git` com sua chave carregada no `ssh-agent`.
- **Clone local já existente:** Passe `-SourcePath .` dentro da pasta clonada.

---

## 4. Comandos de Instalação

### Instalar Globalmente nos Agentes Detectados
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Install
```

### Instalar em Agentes Específicos
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Install -Agents antigravity,claude-code
```
Opções aceitas em `-Agents`: `auto`, `all`, `antigravity`, `claude-code`, `codex`.

### Instalar Versão / Tag Específica
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Install -Version v0.1.0-beta.1
```

### Simulação Segura (`-DryRun`)
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Install -DryRun
```

---

## 5. Consulta, Atualização, Desinstalação e Recuperação

| Operação | Comando Exato |
|---|---|
| **Consultar versão instalada e modificações locais** | `powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Status` |
| **Consultar versões disponíveis no repositório** | `powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Versions` |
| **Atualizar para a versão mais recente apropriada** | `powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Update` |
| **Atualizar para versão específica** | `powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Update -Version v0.1.0-beta.1` |
| **Sobrescrever edições locais (gerando backup antes)** | Adicione `-Force` ao comando `-Action Update` |
| **Restaurar instalação a partir do backup mais recente** | `powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Recover` |
| **Restaurar backup específico** | `powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Recover -BackupId backup_YYYYMMDD_HHMMSS_...` |
| **Desinstalar seletivamente (preserva 3rd-party e MCPs)** | `powershell -NoProfile -ExecutionPolicy Bypass -File .\install\blender-skills.ps1 -Action Uninstall` |

### Proteção via Manifesto (`.blender-skills-manifest.json`)
Gravado em `<TargetDir>\.blender-skills-manifest.json`, registra:
- Versão instalada, `source_commit` e datas
- Diretórios gerenciados descobertos dinamicamente (`managed_dirs`)
- Hashes SHA-256 de todos os arquivos instalados (`file_hashes`) para impedir sobrescrita silenciosa de edições locais
- Lista de `junctions` criadas e propriedade da entrada no `skills.json`
- Histórico de backups criados sob `<PastaPai>\backups\blender-skills-installer\`

Se qualquer etapa de atualização falhar na validação pós-cópia, o rollback automático restaura o estado anterior integralmente.

---

## 6. Limitações do Skills CLI (`npx skills add`)

Verificação empírica em diretório temporário isolado:
```powershell
npx skills add Tsilveira1202/blender-skills -g -a claude-code -a codex -a antigravity
```
- **O que funciona:** O comando `--list` descobre corretamente as Skills com `SKILL.md`.
- **Limitação crítica comprovada:** Como `skills/references/` não possui `SKILL.md` (propositalmente, para não aparecer como Skill acionável), o `npx skills add` **não copia a pasta compartilhada `references/`**. Sem ela, faltam `profiles.json`, `blender_common_helpers.py`, checklists e referências `../references/...`, inviabilizando o funcionamento completo de scripts como `prepare_mcp_script.py`. Além disso, em repositórios privados exige autenticação Git prévia e não configura a exclusão de `references` no Antigravity.
- **Conclusão:** Utilize **`install/blender-skills.ps1`** como método oficial de instalação e manutenção.

---

## 7. Suporte Linux e macOS

Os scripts Python (`blender_common_helpers.py`, validadores, `run_qa_gate.py`, suítes de teste e `profiles.json`) são portáveis para Linux e macOS. Instaladores nativos em shell script ficam no backlog futuro; atualmente a instalação nesses sistemas pode ser feita manualmente copiando `skills/*` e criando symlinks simbólicos para cada agente.

---

## 8. Solução de Problemas Comuns

- **Erro de autenticação ao clonar repositório privado:** Execute `git ls-remote https://github.com/Tsilveira1202/blender-skills.git` para autenticar pelo Git Credential Manager.
- **`Update` recusado por modificações locais:** Revise os arquivos listados em `-Action Status`. Use `-Force` apenas se desejar criar backup automático e aplicar a nova versão sobre as edições locais.
- **Antigravity listando `references` como Skill:** Verifique se `%USERPROFILE%\.gemini\config\skills.json` possui `"exclude": ["references"]` ou reexecute `-Action Install -Agents antigravity`.
