# Interface avançada

A interface avançada usa o SDK 1.7.0, o manifesto v1 e o protocolo 1.0. Ela acrescenta **ui.json** como documento independente de revisão 1. **extension.json** continua responsável pelas ações autorizadas, configurações persistentes, dependências e inscrições. Os complementos existentes podem manter seus documentos e permissões.

## Iniciar e empacotar

```powershell
python tools/allfix_addon.py init meu-addon --id minha-conta.meu-addon --name "Meu complemento" --advanced
python tools/allfix_addon.py points
python tools/allfix_addon.py validate meu-addon --sdk 1.7.0
python tools/allfix_addon.py pack meu-addon --sdk 1.7.0 --out Meu-Complemento-1.0.0.zip
```

A opção **--theme** inclui uma paleta de demonstração no projeto avançado. Ligue **ui.json** no manifesto com **"ui": "ui.json"**, declare **"extension": "extension.json"**, **"min_sdk_version": "1.7.0"** e solicite **ui.contribute**. Regiões e vínculos com contexto de jogo ou projeto exigem **library.read**. Os recursos continuam sendo publicados com o ZIP.

## Contribuições e componentes

Cada contribuição tem **id**, **point**, **components** e, opcionalmente, **order** e **title**. Páginas de navegação e abas de detalhes exigem título. Cada componente tem **id**, **kind** e, conforme o tipo, **props**, **children** e **when**. Use identificadores estáveis no mesmo pacote. A ordem vai de **−100** a **100**. O host aplica os limites de cada região ao combinar contribuições de complementos ativos.

[Consulte todos os pontos, componentes e propriedades.](MATRIZ-INTERFACE.md)

### Ações e navegação

Um **button** usa uma destas propriedades:

- **action** chama uma ação de **extension.json**. O host controla formulários, validação, consentimento, progresso e cancelamento.
- **target** abre uma página, um modal ou uma notificação declarada no próprio complemento.
- **state** atualiza uma chave de estado transitória com **value**.

Uma página em **app.navigation.items** aparece na navegação do All-Fix. Use **tabs**, **menu**, **submenu** e **expandable** para organização interna. Modais e notificações declarados são exibidos quando uma ação do usuário abre o alvo. Ações e caminhos usam as permissões e os serviços do All-Fix.

### Tela grande e teclado

Com `min_sdk_version: "1.9.0"`, adicione a propriedade abaixo à contribuição de `app.navigation.items`. Cada página pode escolher o próprio layout, usando as grades, cartões, estados e controles do SDK. [Exemplo Tela grande](../examples/tela-grande)

```json
{
  "navigation": {
    "presentation": "fullscreen",
    "directional": true,
    "shortcuts": { "1": "visao-geral", "2": "controles", "PageDown": "preferencias" }
  }
}
```

- `presentation` aceita `dialog` (padrão) ou `fullscreen` (ocupa a área do aplicativo).
- `directional: true` move o foco para um controle na direção da seta. Tab e Shift+Tab seguem a ordem dos controles. Enter ou Espaço acionam botões, e Esc fecha a página.
- `shortcuts` aceita até 12 teclas. Use letras ASCII minúsculas, números, Home, End, PageUp ou PageDown. Cada valor referencia o ID de um botão da própria página, fora de repetições, modais e notificações. O host aciona somente botões visíveis e habilitados. O botão continua disponível por clique.
- O host lê esses atalhos enquanto a página tem foco. Atalhos com modificadores e eventos de composição são ignorados. Campos editáveis, seletores, menus e abas preservam a navegação própria. O complemento recebe a ação declarada do botão, sem receber texto digitado ou eventos globais.

O template `init --advanced` continua gerando uma página do SDK 1.7.0. Comece pelo exemplo **Tela grande** para reutilizar a navegação do SDK 1.9.0.

## Estado, contexto e vinculação de dados

**state** declara valores escalares iniciais para interação temporária. **collections** declara listas de valores escalares e registros pequenos. Ambos são privados ao complemento. O contexto de jogo separa valores locais de jogos diferentes. Para salvar preferências entre sessões, declare **settings** em **extension.json** e use **setting** em um controle compatível. **metadata** contém valores privados que uma operação **metadata.set** salvou para o jogo.

Uma propriedade compatível pode receber um literal ou um vínculo no formato abaixo. O formato é opcional e transforma a apresentação. **fallback** é opcional e cobre dados ainda indisponíveis.

```json
{
  "id": "situacao",
  "kind": "text",
  "props": {
    "text": { "bind": "settings.rotulo", "fallback": "Personalize o rótulo" }
  },
  "when": { "path": "state.mostrar", "op": "truthy" }
}
```

| Origem | Conteúdo |
| --- | --- |
| `settings.<id>` | Preferência persistente declarada pelo complemento |
| `state.<id>` | Estado local transitório do complemento e contexto |
| `collections.<id>` | Coleção declarada pelo próprio complemento |
| `context.gameId`, `context.projectId` | IDs disponíveis na região e autorizados por **library.read** |
| `metadata.<chave>` | Metadado do complemento no contexto de jogo |
| `result.<chave>` | Resultado estruturado da ação. Inclui respostas de capacidades autorizadas |
| `progress.percent` | Progresso informado pelo host para a operação atual |
| `event.name`, `event.pageId`, `event.gameId`, `event.projectId` | Nome e contexto autorizado do evento atual |
| `item.<chave>` | Registro atual dentro de **repeat** |

**when** aceita **eq**, **ne**, **gt**, **gte**, **lt**, **lte**, **truthy** e **falsy**. As comparações usam **value** escalar. **truthy** e **falsy** usam somente o valor encontrado no caminho. Os formatos disponíveis são **text**, **number**, **percent**, **count** e **date**. Use caminhos explícitos. O contrato de vínculo não executa expressões JavaScript.

### Coleções e controles

**repeat** e **table** leem **items** de uma lista literal ou um vínculo para **collections** ou **result**. **repeat** replica seus filhos sobre os registros, com **filter** de texto e **sort** por chave. **direction** controla a ordem **asc** ou **desc**. O renderer limita a quantidade de itens exibidos. Combine uma busca vinculada ao estado e um **repeat** para limitar a lista.

**textbox** usa estado textual ou configuração **text**. **checkbox** e **switch** usam estado booleano ou configuração **toggle**. **select** usa escolhas declaradas ou configuração **choice**. **slider** aceita estado numérico e limites constantes. Os exemplos mostram como reutilizar as mesmas propriedades em múltiplos pontos.

## Recursos visuais e temas

Declare imagens PNG empacotadas em **assets** com **id**, **path** e **sha256**. A propriedade **asset** de **image** referencia esse ID. Informe uma alternativa textual em **alt**. O limite por imagem é **256 KiB** e **512 × 512** pixels. Ícones usam a lista aprovada pelo host.

Um tema solicita **ui.theme** e declara **theme.tokens**. As cores usam **#RRGGBB**. **surface** e **panel** são fundos escuros. **radius** aceita inteiros de **6** a **24** e **density** aceita **compact** ou **comfortable**. O host controla onde cada token é aplicado e oferece retorno imediato ao tema original.

| Token | Uso |
| --- | --- |
| accent | Destaque de controles autorizados |
| surface | Fundo de superfície |
| panel | Fundo de painel |
| border | Borda de componente |
| radius | Arredondamento |
| density | Espaçamento de componentes |

Quando mais de um tema está ativo, o host resolve conflitos por ordem declarada, prioridade e identificador estável. As operações de segurança e as mensagens do sistema continuam sob controle do All-Fix.

## Eventos e limites

O complemento solicita **events.subscribe** e declara **subscriptions** em **extension.json**. **enabled_setting** pode apontar para uma opção de ativação do tipo **toggle**. As ações de evento aceitam apenas operações compatíveis com execução em segundo plano. As inscrições acompanham a ativação e o descarte da revisão.

| Evento | Origem |
| --- | --- |
| ui.page.opened / ui.page.closed | Abertura ou fechamento de página |
| ui.game.selected / ui.project.selected | Contexto selecionado no jogo ou projeto |
| ui.context.changed | Mudança de contexto da interface |
| ui.action.completed | Resposta a ação concluída |
| ui.form.submitted | Formulário submetido |
| ui.theme.changed | Mudança de tema efetivo |

Por pacote, a versão 1 aceita até **24 contribuições**, **144 componentes**, **6 níveis**, **24 filhos por nó**, **12 imagens**, **24 chaves de estado** e **12 coleções**. Cada coleção tem até **128 registros** e o renderer mostra até **24 itens de cada vez**. O documento tem até **256 KiB**. Consulte os limites por região e as escolhas de ícones em [ui-contract-v1.json](../schemas/ui-contract-v1.json).

O contrato de interface expõe componentes, fontes de dados e tokens CSS específicos. A VM do SDK 1.8.0 pode alimentar os vínculos com os resultados de suas ações. As instruções do programa operam sobre dados JSON e passam pelo mesmo contrato de serviços do complemento. [Programas e limites da VM](PROGRAMAS.md)
