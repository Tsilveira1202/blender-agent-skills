# Arquitetura e desenvolvimento

A biblioteca canônica fica em `skills/`. A entrada pública, a configuração de roteamento e o guia operacional ficam em `router/`. O gerador monta os dois formatos. Full conserva o layout original. Router coloca a mesma hierarquia em `references/library/` e passa a usar `specialist.md` para cada especialidade. O diretório de referências compartilhadas continua sob a raiz da biblioteca. Scripts com `Path(__file__).parents[2]` resolvem o mesmo caminho relativo nos dois modos.

Router expõe os metadados de uma skill. Após ativar a entrada principal, o agente lê os índices da fase atual, abre os especialistas relevantes e consulta recursos técnicos conforme necessário. Dependências obrigatórias formam um grafo sem ciclos. Relações opcionais podem ser recíprocas. Blender Director orienta o pipeline, incluindo a retomada por Pipeline State e os gates originais. Use Blender MCP autorizado para o estado interativo ou Blender CLI/bpy para arquivos salvos quando o gate permitir.

## Adicionar uma especialidade

1. Escreva `skills/<nome>/SKILL.md` com frontmatter Agent Skills, nome igual ao diretório, descrição objetiva e atribuição aplicável.
2. Coloque scripts e referências no diretório da skill ou sob `skills/references/` quando compartilhados. Use caminhos relativos.
3. Defina `metadata.routing-category` para classificação explícita. Nomes `genre-*`, `*-worlds`, `*-style`, `*-mood` e `*-export` têm regras automáticas. Sem regra específica, a skill entra em produção. Use `routing-required` para dependências obrigatórias e `related-skills` para opções, como listas separadas por vírgulas. `triggers` e `routing-exclude` ajudam a selecionar a especialidade.
4. Regenere, valide o [catálogo](../../dist/using-blender/references/catalog.json) e execute os testes. Acrescente cenário ao benchmark quando houver uma regra de roteamento distinta.

```text
python -m pip install -r requirements-build.txt
python -B tools/build_distribution.py
python -B tools/build_distribution.py --check
python -B install/generate_skills_guide.py
python -B -m unittest discover -s tests -v
```

O manifesto SHA-256 verifica a integridade dos arquivos de um pacote obtido de fonte confiável. A instalação rejeita redirecionamentos e conflitos, e guarda cópias anteriores fora da descoberta. O mecanismo de transações e o AST Safe Mode complementam as permissões do ambiente. A execução requer um backend compatível e autorizado. Os testes legados que dependem de nomes `SKILL.md` rodam no layout Full. Os validadores de cena e as etapas de persistência também podem rodar a partir do Router.
