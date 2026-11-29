# Serviços e permissões do SDK 1.8

Use `python tools/allfix_addon.py services` para consultar a versão, as operações, os argumentos, as permissões e os prazos de cada serviço. O catálogo público exporta o mesmo documento consumido pelo Desktop. Em execução, `host.services/list` retorna esse documento. A disponibilidade de uma operação depende da versão do SDK, das permissões do complemento e do contexto da ação.

## Invocação

Declare `extension.json`, `min_sdk_version: "1.8.0"` e as permissões necessárias no manifesto. Cada etapa de serviço fixa a versão exata do contrato.

```json
{
  "kind": "service.invoke",
  "service": "addon.data",
  "version": "1.0.0",
  "operation": "set",
  "arguments": {
    "key": "placar",
    "scope": "addon",
    "value": {"bind": "result"}
  }
}
```

`result` contém a última saída estruturada da ação. `fields.nome` lê um campo declarado na ação. `event.payload.campo` lê os dados de uma inscrição em evento. Essas referências podem alimentar valores JSON e identificadores de sessão. Caminhos, origens, tópicos, hashes, chaves de persistência, nomes de serviços e versões são declarados diretamente. Uma referência ausente interrompe a etapa com um erro. Os componentes de interface podem ler `result`, `progress` e `event` pelos bindings da interface avançada. [Matriz de interface](MATRIZ-INTERFACE.md)

## Operações disponíveis

| Serviço | Operação e resultado | Autorizações e contexto |
| --- | --- | --- |
| `host.services` | `list` retorna este catálogo em JSON | Ação de um complemento ativo |
| `addon.data` | `get` e `set` retornam `{found,value}`. Escopo `addon` por padrão, ou `game` | `addon.data.read` ou `addon.data.write`. Escopo `game` também exige `library.read` e instalação verificada |
| `runtime.program` | `evaluate` recebe `input` e retorna as saídas `emit` em um objeto | `runtime.program` e arquivo `program.json` declarado |
| `game.process` | `status` retorna `running`, `active_processes`, `started_utc` e `runtime_seconds` | `library.read` e `game.process.read`. Contexto do jogo. A contagem inclui processos acompanhados pelo All-Fix |
| `game.files` | `read_json` retorna `{size,data}`, `read_log` retorna `{size,text}`, `stat` retorna `{exists,size}`, `watch` retorna `{change,size}` | `library.read`, `game.files.read`, ação interativa e confirmação do caminho exato na instalação verificada |
| `network.json` | `request` retorna `{status,body}`. Métodos GET, POST, PUT, PATCH e DELETE | `network.request`, origem declarada e confirmação por requisição. Loopback também exige `network.loopback` |
| `network.session` | `open` obtém `{session_id,state}`. `send`, `receive`, `status` e `close` recebem esse identificador. `receive` pode retornar `message` | `network.request`, origem declarada e confirmação ao abrir. Loopback também exige `network.loopback` |
| `events.custom` | `publish` envia `topic` e `payload` aos complementos inscritos | `events.publish`, tópico próprio e ação iniciada na interface |
| `addon.files` | `import` retorna `{path,size,sha256}`. `stat` retorna `{path,exists,size}` | `addon.files.write` com seletor nativo para importar. `addon.files.read` para consultar |

As dez permissões indicadas em `revocable_permissions` podem ser revogadas no gerenciamento do complemento. Revogar cancela ações do proprietário e fecha as sessões desse complemento. Desativar, atualizar ou remover também encerra suas sessões. A origem declarada no manifesto limita os destinos possíveis. Confirme o destino apresentado pelo Desktop antes de conectar. A instalação pede consentimento pelas permissões declaradas, e atualizações com novos privilégios exigem confirmação.

### Arquivos e dados

O armazenamento de dados é privado por complemento. Cada complemento pode salvar até 64 valores. Cada valor persistido tem limite de 16.384 unidades UTF-16 e o documento completo tem limite de 192 KiB. A gravação usa substituição atômica. O escopo por jogo inclui somente jogos instalados e verificados.

A leitura e a consulta de recursos aceitam caminhos relativos explícitos em instalações locais verificadas. Use `.json` para dados estruturados e `.log` ou `.txt` para texto UTF-8. Instantâneos de leitura têm até 32 KiB. `watch` observa somente um recurso durante 1 a 20 segundos e termina na primeira alteração. Use `change` para distinguir criação, modificação, remoção ou tempo esgotado.

`addon.files/import` copia um arquivo autorizado para o armazenamento privado. A cópia é feita em fluxo, com progresso, cancelamento, verificação de SHA-256 e publicação atômica. A importação aceita até 64 MiB por recurso e 128 MiB por complemento. Um conflito de nome interrompe a importação. As operações de texto `file.apply` e `file.restore` continuam disponíveis para alterações autorizadas em jogos e mantêm o fluxo de backup e restauração. [Referência das operações declarativas](REFERENCIA.md)

### Rede

Declare até oito autoridades canônicas em `service_origins`, entre elas `https://api.example.org` e `wss://relay.example.org`. A origem usa esquema e autoridade sem caminho. Endpoints podem incluir caminho fixo. A rede pública usa HTTPS ou WSS com a porta padrão. Para testes locais, use `http://127.0.0.1:8765` ou `ws://127.0.0.1:8765` com a permissão separada de loopback.

Cada mensagem JSON tem até 32 KiB. Os identificadores de sessão pertencem ao complemento e à revisão que os criou. O limite é de duas sessões por complemento e oito por aplicativo, com duração de até dez minutos. A conexão pode ser aberta novamente em uma ação explícita após encerrar ou expirar. Um serviço indisponível, um timeout ou uma permissão revogada pode interromper uma ação. Mantenha ações de status, conexão e encerramento acessíveis na interface.

O broker restringe cabeçalhos, credenciais, redirecionamentos e acesso à rede privada. A configuração atual atende APIs JSON e relays de demonstração. TCP e UDP brutos, escuta de portas pelo complemento, LAN, autenticação de terceiros, cofres de tokens, P2P e parâmetros de execução arbitrários ainda exigem contratos próprios.

## Eventos

| Evento | Origem e dados | Permissões |
| --- | --- | --- |
| `custom.<id>.<tópico>` | Outro complemento publica em um tópico próprio declarado em `event_topics`. Os dados chegam em `event.payload` | O emissor precisa de `events.publish`. Quem se inscreve precisa de `events.subscribe` e `addons.invoke` |
| `file.changed` | Um `game.files/watch` interativo encontrou uma alteração. Payload `{path,change,size}` | `events.subscribe` e `game.files.read` |
| `network.message` | Um `network.session/receive` interativo recebeu JSON. Payload `{session_id,state,message}` | `events.subscribe` e `network.request` |

Os eventos de serviço são encaminhados ao complemento responsável pela operação. Uma inscrição liga um evento a uma ação sem campos ou etapas interativas. O campo opcional `filter` exige igualdade dos valores indicados no nível superior do payload. A fila é limitada. Trate eventos como atualizações, pois um complemento desativado ou ocupado pode deixar de receber um evento. Para integração com um jogo, use uma fonte que o próprio projeto publique e documente seu formato. A aplicação não infere eventos internos de jogos.

## Compatibilidade e segurança

Os serviços novos mantêm os contratos declarativos anteriores e a API de pacotes 1.0. Os exemplos de interface avançada continuam usando o SDK mínimo de suas próprias contribuições. A CLI valida contratos e pacotes; a autorização efetiva, a validação do caminho aberto, os limites de runtime e a conectividade são aplicados no Desktop.

As operações aprovadas aparecem no log do Desktop com o ID do complemento e o nome do serviço. Use o resultado e os eventos de progresso para apresentar a origem de uma falha. Campos de sessão são identificadores locais; mantenha segredos ou dados sensíveis fora dos formulários, eventos e estados dos exemplos. Use os nomes de chaves normalizados do contrato e valide qualquer dado recebido antes de gravar ou exibir.
