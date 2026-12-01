# Instalação e manutenção

O instalador portátil usa Python 3.11 ou posterior. Comece pelo Router. Use Full para comparar arquiteturas ou atender um cliente que precise descobrir cada especialidade individualmente.

## Instalação global universal (comando único)

Para instalar globalmente em todos os agentes compatíveis detectados de forma não interativa (modo Router `using-blender` como padrão, usando o diretório compartilhado `~/.agents/skills` quando suportado e evitando registros duplicados):

```text
python -B install/portable.py install
```

Comandos equivalentes de manutenção global automática:

```text
python -B install/portable.py status
python -B install/portable.py update
python -B install/portable.py uninstall
```

## Instalação isolada por projeto ou destino explícito

```text
python -B install/portable.py detect
python -B install/portable.py install --mode router --target .test_tmp/blender-demo/.agents/skills --dry-run
python -B install/portable.py install --mode router --target .test_tmp/blender-demo/.agents/skills
python -B install/portable.py status --target .test_tmp/blender-demo/.agents/skills
```

Execute a partir do checkout ou use o instalador interno do pacote. No Router, o script é `scripts/installer/portable.py`. No Full, use `references/installer/portable.py` com `--mode full`. Em ambos os casos, passe o diretório completo do pacote por `--bundle`. Use `--agent codex --project CAMINHO` para resolver um diretório conhecido ou `--scope global` para o caminho global do agente. Confira os caminhos com `detect` e a [pesquisa de descoberta](../audit/research.md). O parâmetro `--target` verifica somente o diretório especificado.

## Skills CLI

A cópia local foi testada no Windows com Skills CLI 1.9.1 e Node.js 24.18.0. Execute no projeto de destino e use o caminho absoluto de `dist/using-blender`.

```text
npx skills@1.9.1 add CAMINHO_DO_ROUTER --list
npx skills@1.9.1 add CAMINHO_DO_ROUTER --skill using-blender -a codex --copy -y
npx skills@1.9.1 list -a codex
```

Para o teste local, a telemetria foi desativada com `DISABLE_TELEMETRY=1`. Mantenha cópias feitas pelo Skills CLI com a própria ferramenta. Para instalações feitas pelo Python, use os comandos abaixo. A instalação por URL no GitHub depende da publicação do destino.

## Atualização, troca de modo, remoção e recuperação

```text
python -B install/portable.py update --target .test_tmp/blender-demo/.agents/skills --bundle CAMINHO_DO_NOVO_ROUTER
python -B install/portable.py update --target .test_tmp/blender-demo/.agents/skills --mode full
python -B install/portable.py update --target .test_tmp/blender-demo/.agents/skills --mode router
python -B install/portable.py uninstall --target .test_tmp/blender-demo/.agents/skills
python -B install/portable.py rollback --target .test_tmp/blender-demo/.agents/skills --transaction ID_DA_TRANSACAO
python -B install/portable.py recover --target .test_tmp/blender-demo/.agents/skills --dry-run
python -B install/portable.py recover --target .test_tmp/blender-demo/.agents/skills
```

Preserve a pasta de estado `.<nome do diretório>.blender-agent-skills` ao lado do diretório de destino. Ela contém o manifesto instalado, os backups e o registro das transações. Guarde os IDs apresentados. O rollback aplica-se ao resultado ainda instalado da transação escolhida. O recover reverte uma troca interrompida ou finaliza seu manifesto se a troca já foi confirmada pelo instalador. Se um arquivo gerenciado tiver sido editado, preserve a edição antes de reconciliar a instalação.

## Migração de uma instalação original

Teste Router em um escopo isolado. Se o instalador informar conflito, registre os caminhos apontados e use o manifesto da instalação original para planejar uma migração ou remoção seletiva autorizada. Depois de liberar a descoberta desse escopo, instale Router e reabra o projeto no cliente. A documentação e o instalador PowerShell originais ficam disponíveis para comparação histórica.
