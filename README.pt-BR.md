# Blender Agent Skills

Blender Agent Skills reúne 96 especialidades para produção 3D assistida por agentes no Blender. O projeto preserva o pipeline original de nove etapas, os validadores executáveis, os perfis de assets e engines e as evidências persistentes de QA.

**A versão 0.2.0-alpha está apta para testes em campo controlados.** Use `python -B install/portable.py install` para instalação global universal no modo Router ou comece em um projeto descartável e confira quais skills Blender o cliente descobre antes de executar uma tarefa. [Escopo anterior da 0.1.0-alpha](docs/release/0.1.0-alpha.md#português-brasileiro).

- **Router** registra uma skill, `using-blender`. O agente consulta índices, especialidades e recursos conforme a tarefa avança.
- **Full** registra as 96 especialidades individualmente e mantém a hierarquia original de diretórios.

Comece pelo [guia de instalação e manutenção](docs/pt-BR/instalacao-universal.md). Consulte a [matriz de compatibilidade](docs/pt-BR/compatibilidade-universal.md) e as [evidências de validação](docs/pt-BR/validacao-universal.md).

Use o [pacote Router](dist/using-blender) ou o [pacote Full](dist/full). O desenvolvimento usa [Python e PyYAML](requirements-build.txt). O instalador usa Python 3.11 ou posterior. Os validadores de cena precisam de um Blender MCP autorizado ou de um executável Blender compatível.

[Arquitetura e desenvolvimento](docs/pt-BR/arquitetura-universal.md) · [Relatório técnico](docs/pt-BR/relatorio-tecnico.md) · [Changelog](CHANGELOG.md) · [English](README.md)

Licença MIT. A [licença](LICENSE) e os [créditos](THIRD_PARTY_NOTICES.md) registram a atribuição do trabalho original.
