# Catálogo de interface declarativa

O registro [ui-contract-v1.json](../schemas/ui-contract-v1.json) é a referência de máquina exportada do Desktop. Use **python tools/allfix_addon.py points** para examinar essa versão. Os pontos abaixo requerem **ui.contribute** e SDK **1.7.0**. Pontos com contexto de jogo ou projeto também exigem **library.read**.

## Pontos de extensão

| ID | Região | Contexto | Limite | Componentes no nível superior |
| --- | --- | --- | --- | --- |
| app.header.actions | Cabeçalho do aplicativo | App | 3 | Botão, ícone, badge, contador, status, tooltip |
| app.navigation.items | Navegação e página própria | App | 8 | Composição completa com título |
| app.sidebar.sections | Seções do menu lateral | App | 4 | Composição completa |
| app.footer.status | Rodapé e estado | App | 3 | Ícone, badge, contador, status, texto, tooltip |
| library.toolbar.actions | Barra de ferramentas da biblioteca | App | 4 | Barra de ações |
| library.game.card.actions | Ações do card da biblioteca | Jogo | 2 | Botão, ícone, badge, contador, status, tooltip |
| library.game.card.badges | Indicadores do card da biblioteca | Jogo | 2 | Badge, contador, status |
| library.game.card.content | Conteúdo do card da biblioteca | Jogo | 2 | Texto, progresso, contador, status, badge, container, linha, coluna, repetição |
| library.game.contextmenu | Menu de contexto da biblioteca | Jogo | 3 | Barra de ações |
| library.game.details.sections | Detalhes do item da biblioteca | Jogo | 4 | Composição completa |
| store.toolbar.actions | Barra de ferramentas da Loja | App | 4 | Barra de ações |
| store.game.card.actions | Ações do card da Loja | Jogo | 2 | Botão, ícone, badge, contador, status, tooltip |
| store.game.card.badges | Indicadores do card da Loja | Jogo | 2 | Badge, contador, status |
| store.game.details.tabs | Abas dos detalhes da Loja | Jogo | 4 | Composição completa com título |
| store.game.details.sections | Seções dos detalhes da Loja | Jogo | 4 | Composição completa |
| store.project.actions | Ações do projeto selecionado | Projeto | 3 | Barra de ações |
| settings.sections | Seções de ajustes | App | 4 | Composição completa |

A barra de ações aceita **button**, **icon**, **badge**, **counter**, **status**, **tooltip**, **menu**, **submenu**, **progress** e **text**. Os limites de espaço são compartilhados pelas contribuições em cada região. A composição completa aceita as famílias de componentes abaixo. **tab** pertence a **tabs**.

## Componentes e propriedades

| Componente | Propriedades | Composição |
| --- | --- | --- |
| text | text | Folha |
| heading | text, level | Folha |
| icon | icon, label | Folha |
| image | asset, alt | Folha |
| button | label, icon, action, target, state, value, disabled, variant | Folha com uma ação |
| badge | text, tone | Folha |
| card | title | Filhos |
| container, row, column, list | — | Filhos |
| grid | columns | Filhos |
| table | items, columns | Linhas a partir de dados |
| tabs | — | Filhos do tipo tab |
| tab | label | Filhos |
| menu, submenu | label | Botões, submenus, divisores e textos |
| divider | — | Folha |
| progress | value, max, label | Folha |
| counter | value, label | Folha |
| status | text, tone | Folha |
| textbox | label, placeholder, state, setting | Controle textual |
| checkbox, switch | label, state, setting | Controle booleano |
| select | label, choices, state, setting | Controle de escolha |
| slider | label, state, min, max, step | Controle numérico |
| tooltip | text | Filhos |
| expandable | label, open | Filhos |
| modal | title | Filhos, alvo de botão |
| notification | title, text | Folha, alvo de botão |
| loading, empty, error | text | Estados de interface |
| repeat | items, filter, sort, direction | Filhos usados como modelo |

O schema [ui-document-v1.schema.json](../schemas/ui-document-v1.schema.json) define propriedades obrigatórias, tipos e valores aceitos. O [CLI](DESENVOLVIMENTO.md) também verifica permissões, referências, visibilidade e limites da composição.
