# Exemplos Práticos de Prompts (Português)

Utilize linguagem natural com **Google Antigravity**, **Claude Code** ou **OpenAI Codex**. Não é necessário citar manualmente todas as Skills especializadas — o orquestrador `blender-director` coordena automaticamente as etapas de modelagem, rigging, encaixe, animação, otimização, QA e exportação.

> **Dica:** Informe o caminho do arquivo ou pasta de trabalho, a engine de destino e o estilo visual desejado. Todos os exemplos abaixo utilizam assets fictícios genéricos.

---

### 1. Importação e Auditoria de Modelos 3D
> *"Importe `./assets/drone_explorador.fbx` no Blender, audite geometria, escala, normais, mapas UV, materiais e topologia non-manifold usando o perfil `standard_prop`, listando todos os bloqueadores antes de qualquer edição."*

### 2. Preparação Completa de Personagem para Jogos
> *"Prepare a malha humanoide em `./personagens/batedor_base.glb` para um jogo de ação em PC (`pc_hero_character`). Execute limpeza geométrica com coleção de backup, crie rig com boa deformação, otimize materiais e passe pelo QA Gate independente."*

### 3. Rigging e Skinning
> *"Crie um esqueleto humanoide pronto para jogos com ossos individuais para todos os dedos e controles IK/FK em `./personagens/guardiao.blend`. Valide contenção dos ossos, máximo de 4 influências por vértice, zero vazamento cruzado de pesos e deformação em poses extremas."*

### 4. Encaixe de Acessórios (Armas, Capacetes e Equipamentos)
> *"Encaixe `./props/carabina_plasma.fbx` na mão direita do personagem estilizado no Blender utilizando ponto de ancoragem reutilizável, ajuste a empunhadura dos dedos de forma natural, verifique a mão de apoio e audite interpenetrações BVH e cobertura de contato em idle e mira."*

### 5. Criação de Animações
> *"Crie um ciclo de corrida leve em loop (30 frames) e um idle de combate (24 frames) para o personagem atualmente aberto no Blender, mantendo movimento de raiz limpo, zero curvas F de escala (`.scale`) e pés firmes acima do piso (`Z >= 0`)."*

### 6. Validação Temporal de Animações
> *"Execute a auditoria temporal quadro a quadro da ação `Ciclo_Corrida` (`frames 1..60`), verificando afundamento dos pés no solo, deslizamento excessivo, deriva de posição/rotação do acessório acoplado e picos bruscos de velocidade angular."*

### 7. Otimização de Assets
> *"Otimize `./props/gerador_modular.blend` para respeitar o orçamento de triângulos e memória de textura do perfil `hero_weapon_prop`, gere cadeia `LOD0–LOD2` e colisores `UCX_`, garantindo zero excesso de draw calls."*

### 8. Preparação de Ambientes
> *"Monte um kit modular estilizado de muralha e piso medieval no Blender alinhado ao grid de 2 m (`environment_module`), padronize a densidade de texel em atlas compartilhado, valide silhueta e iluminação e crie LODs e proxies convexos de colisão."*

### 9. Exportação para Unity
> *"Valide e exporte o personagem rigado com as animações `Idle` e `Walk` do Blender para `./export/batedor_unity.fbx` no perfil `unity_humanoid` (escala aplicada, eixos compatíveis com Unity e limite de 4 pesos por vértice), registrando o estado de maturidade de exportação."*

### 10. Exportação para Godot 4
> *"Prepare e exporte nosso kit de masmorra estilizada para `./export/godot_dungeon.glb` usando o perfil `godot4_glb`, com nomenclatura limpa de nós/materiais, geometrias de colisão organizadas e texturas PBR corretamente empacotadas para o Godot 4."*

### 11. Exportação para Unreal Engine 5
> *"Audite e exporte o container sci-fi `./props/SM_ContainerSciFi.fbx` com níveis `LOD0..LOD2` e colisores convexos `UCX_` para Unreal Engine 5 (`unreal5_fbx`), validando escala métrica/centímetros, grupos de suavização e o QA Gate dos estágios 8 e 9."*

### 12. Exportação para Roblox Studio
- **Criatura ou Chefe Customizado para Experiência:**
  > *"Prepare nosso golem estilizado (`roblox_custom_rig_character` / `roblox_experience`) para Roblox Studio: valide limite de `<= 20.000` triângulos por `MeshPart`, proporção `1 stud = 0,28 m`, texturas `SurfaceAppearance` PBR, zero peso no osso raiz e exportação FBX limpa."*
- **Acessório R15 / Roupas em Camadas para Marketplace:**
  > *"Encaixe `./acessorios/visor_cyber.fbx` em uma cabeça padrão R15 (`roblox_rigid_accessory_marketplace`), configure o ponto `_Att` correspondente (ou pares `_InnerCage`/`_OuterCage` em caso deformável) e valide limites do Marketplace de triângulos, 1 material e UV em `[0,1]`."*

### 13. Auditoria Independente de Qualidade (QA Gate)
> *"Execute uma auditoria independente do Estágio 8 (`qa-review`) em `./trabalho/cena_final.blend` utilizando os artefatos persistidos e capturas multiângulo. Não aprove apenas por métricas numéricas — avalie qualidade visual, anatomia das mãos e classifique honestamente como PASS, PASS WITH NOTES, PARTIAL ou FAIL."*
