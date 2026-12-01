# Relatório técnico · 0.1.0-alpha

A versão local oferece uma skill pública Router e uma distribuição Full com as 96 especialidades originais. O commit-base é `d8584b2ae2be95ed3003279a0f4d732f9c141380`. O histórico e a tag anotada foram preservados localmente. O GitHub confirmou que o destino existe, é público e estava vazio. O original exigiu autenticação. Nenhum push ou release foi publicado.

A comparação final conferiu HEAD, referências, índice, configuração, status Git e os hashes dos arquivos rastreados no checkout original. Os hashes das pastas globais amostradas também coincidiram. Os testes usaram diretórios locais isolados. A instalação global original, as configurações dos agentes, as configurações MCP e o plugin Unity foram preservados.

O [inventário](../audit/upstream.json) registra 324 arquivos, 299 sob `skills/`, três commits e 18 arquivos Python. Os 17 Python da biblioteca são idênticos em ambos os pacotes. O gerador Python original permanece no repositório. O Full corrige uma dependência opcional preexistente. O Router também ajusta caminhos explícitos em dois documentos para os especialistas renomeados. Os validadores, os perfis, as referências técnicas compartilhadas e os critérios do pipeline foram mantidos.

Os novos arquivos incluem o roteador e o catálogo, gerador, instalador portátil, testes, benchmark, CI multiplataforma, evidências e guias em dois idiomas. O [relatório detalhado em inglês](../technical-report.md) lista os caminhos principais. Os manifestos [Router](../../dist/using-blender/bundle-manifest.json) e [Full](../../dist/full/bundle-manifest.json) listam cada arquivo distribuído.

O [relatório de validação](validacao-universal.md) registra teste de descoberta Codex, cópia com Skills CLI, regressões Blender e o benchmark de 46 casos. O uso efetivo de tokens em sessão e a comparação comportamental Router/Full seguem pendentes. O teste estático mediu redução de 97,7% dos bytes iniciais de metadados. A falha do caso C de acessórios foi reproduzida no commit-base com Blender 5.3.0. A política de execução bloqueou leitura de arquivos na avaliação Codex CLI. A validação de sessão em outros clientes e a importação real nas engines permanecem pendentes.

A revisão independente encontrou diferenças de fim de linha no inventário, lacunas na detecção de skills conflitantes, geração de cache Python e validação insuficiente de caminhos. As correções correspondentes entraram no gerador e no instalador portátil. Para comandos de instalação, atualização e recuperação, consulte [instalação e manutenção](instalacao-universal.md). Para repetir a validação manual, siga o [benchmark](../../benchmarks/README.md).

## Roadmap

- **0.2.0-alpha** — Investigar a falha herdada de acessórios no Blender 5.3, reforçar segurança e QA e validar MCP e importações nas engines.
- **0.3.0-alpha** — Ampliar avaliações pareadas e integrações opcionais após testes em campo.
- **1.0.0** — Consolidar compatibilidade operacional com evidências de clientes, plataformas e entrega.
