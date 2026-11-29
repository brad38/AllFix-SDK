# Referência da API declarativa

## Manifesto, interface e dados

| Contrato | Schema |
| --- | --- |
| Manifesto e atualização | [addon-manifest-v1](../schemas/addon-manifest-v1.schema.json) |
| Respostas declarativas | [addon-responses-v1](../schemas/addon-responses-v1.schema.json) |
| Interface, operações, eventos e dependências | [addon-extension-v1](../schemas/addon-extension-v1.schema.json) |
| Serviços do SDK 1.8.0 | [service-contract-v1](../schemas/service-contract-v1.json) |
| Programa da VM do SDK 1.8.0 | [program-v1](../schemas/program-v1.schema.json) |

O manifesto usa versão **1** e API **1.0**. Extensões usam **schema_version** igual a **1**. As listas **pages** e **actions** são obrigatórias e podem estar vazias. Os demais blocos são opcionais.

As etapas **service.invoke**, as permissões de rede e arquivos, os eventos personalizados e a VM têm referências próprias. [Serviços e permissões](SERVICOS.md), [programas](PROGRAMAS.md)

**placement** aceita **sidebar** para o menu da Loja, **game** para a página de um jogo e **library** para Minha Biblioteca. Uma página agrupa cards, e cada card referencia ações por ID. Campos de formulário aceitam **text**, **toggle** e **choice**. No tipo **choice**, informe uma lista de textos distintos em **choices**. O All-Fix usa seus componentes e tema para renderizar o conteúdo declarado.

**settings** declara opções persistentes por complemento, com **id**, **label**, **type** e **default**. Os valores podem ser editados na interface ou por **setting.set**. Para usar uma entrada de formulário em **setting.set** ou **metadata.set**, declare o campo na ação e use **"value": {"field": "id-do-campo"}**.

**library.get** retorna a identidade do jogo com uma única instalação verificada no contexto atual, incluindo nome, ID, projeto, tag, disponibilidade de inicialização e estado do processo acompanhado pelo All-Fix. **metadata.set** grava texto de até 500 caracteres, booleano ou número finito para o jogo, nos dados privados do complemento. Alteração de recursos de texto tem escopo próprio em **files.modify**.

A contribuição **game** aparece em uma aba do jogo. **library** aparece no submenu **Complementos** do card, que também pode ser aberto pelo menu de contexto. O contrato oferece esse ponto de integração e ainda não oferece submenus em profundidade ou menus globais livres.

## Permissões

| Permissão | Escopo |
| --- | --- |
| ui.contribute | Páginas, cards, configurações, notificações e modais |
| library.read | Identidade do jogo associado a uma instalação verificada |
| library.metadata.write | Metadados próprios associados ao jogo no contexto |
| events.subscribe | Inscrição em eventos do aplicativo |
| storage.own | Configurações e arquivos no armazenamento próprio |
| addons.invoke | Consultas a uma capacidade declarada de provedor |
| network.download | Download autorizado de recurso por HTTPS e SHA-256 |
| files.modify | Alteração e restauração autorizadas de recurso de texto do jogo |
| audio.play | Reprodução de WAV PCM do próprio pacote |

O host concede as permissões aprovadas. Operações que combinam escopos exigem todas as permissões da tabela seguinte. Páginas **game** e **library** também exigem **library.read**. Configurações exigem **ui.contribute** e **storage.own**.

## Operações

| kind | Campos | Permissões |
| --- | --- | --- |
| notify, modal | text e title opcional | ui.contribute |
| setting.set | key, value | storage.own |
| metadata.set | key, value | storage.own, library.read, library.metadata.write |
| library.get | Somente kind | library.read |
| capability.invoke | capability, version exata e provider opcional | addons.invoke |
| file.import | path de destino no armazenamento próprio. O aplicativo abre o seletor | storage.own |
| file.download | source HTTPS público, sha256, path de destino | network.download, storage.own |
| file.extract | source ZIP no armazenamento próprio, sha256, path de pasta nova | storage.own |
| file.apply | source no armazenamento próprio ou package:caminho, sha256, path no jogo | files.modify, library.read, storage.own |
| file.restore | path do mesmo recurso de texto do jogo | files.modify, library.read, storage.own |
| audio.play | source WAV do pacote, sha256 | audio.play |

O download aceita URLs sem credenciais, consulta, fragmento ou redirecionamento. Importação, download, aplicação e restauração requerem interação. A aplicação exige um arquivo existente de até 1 MiB em **.txt**, **.lang**, **.lng**, **.loc**, **.po** ou **.csv**. O recurso que vai substituir o arquivo deve estar em UTF-8. A restauração verifica o backup e o conteúdo presente antes de trocar o arquivo.

Recursos importados, downloads individuais e áudio têm limite de 1 MiB. A extração aceita até 128 entradas comuns, cada uma com até 1 MiB e até 4 MiB expandidos no total. A área de arquivos próprios tem cota de 16 MiB. O áudio aceita WAV PCM de até cinco segundos em mono ou estéreo, com 8 ou 16 bits, a 8–48 kHz.

As operações seguem a ordem declarada e a primeira falha interrompe a ação. O host sinaliza o cancelamento ao desativar, cancelar ou fechar o aplicativo. As operações de arquivos mantêm seus mecanismos de staging e backup.

## Eventos

| Evento | Origem |
| --- | --- |
| app.started, app.stopping | Inicialização e encerramento do runtime de complementos |
| download.started, download.completed | Início e conclusão do download na Loja |
| installation.started, installation.completed | Início e conclusão da instalação na Loja |
| game.added, game.removed | Inclusão e remoção de uma instalação na biblioteca gerenciada |
| game.started | Comando de lançamento bem-sucedido pelo All-Fix |
| game.stopped | Saída do processo iniciado diretamente e acompanhado pelo All-Fix |
| settings.changed | Alteração registrada nas configurações |
| addon.enabled, addon.disabled | Alteração de ativação observada pelo registro |

Uma inscrição fornece **event** e **action**. Para que o usuário controle a inscrição, informe **enabled_setting** com o ID de uma configuração **toggle**. A ação precisa funcionar sem campos e sem operações interativas. Um evento da Loja pode fornecer o ID de um jogo. Operações sobre a biblioteca exigem uma instalação verificada e inequívoca. Eventos internos de gameplay e desbloqueio de conquistas ainda estão pendentes.

## Comunicação

Um provedor registra **provides** com **id** e **version**. O ID da capacidade tem o ID do provedor, um ponto e um nome simples sem pontos adicionais. O provedor declara a capacidade em **addon.json** e fornece regras em **responses.json**. O consumidor declara **dependencies** com **capability**, **version**, **provider** opcional e **optional** opcional. A versão da capacidade é independente da versão do pacote e deve corresponder à versão solicitada. Informe **provider** para vincular a origem explicitamente.

Quando um provedor obrigatório está indisponível, as contribuições do consumidor aguardam a resolução da dependência. Uma dependência opcional permite a ativação do consumidor. A consulta pode continuar indisponível nessa situação. As respostas são JSON estruturado. O host fornece o contexto permitido e rejeita ciclos.
