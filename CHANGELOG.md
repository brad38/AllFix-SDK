# Changelog

## SDK 1.9.1

- O schema v9 aceita novos formatos de mídia em perfis existentes de preparação. As receitas anteriores continuam compatíveis.
- Incluído no All-Fix Desktop 3.6.2. A API de complementos continua na versão 1.0.

## SDK 1.9.0 — prévia

- Páginas de complemento em tela cheia do aplicativo, foco pelas setas e atalhos para botões da página ativa.
- Contratos, schemas e validação CLI atualizados. Exemplo **Tela grande** demonstra como trocar seções e salvar preferências.

## SDK 1.8.0

- Execução de programas isolados com orçamento de instruções, tempo e memória delimitada pelos valores do contrato.
- Invocação de serviços versionados, acesso autorizado a dados, recursos de jogos, JSON HTTP e sessões WebSocket.
- Eventos personalizados entre complementos e eventos de operações de arquivos e rede.
- Importação em fluxo de recursos com verificação SHA-256, publicação atômica e progresso.
- Manifesto com origens declaradas, permissões revogáveis e confirmação de privilégios adicionais em atualizações.
- CLI com `init --program` e `services`, schemas e exemplos para testar o runtime e os serviços.

## SDK 1.7.0

- Documento opcional `ui.json` v1 com 17 pontos de extensão, componentes compostos, bindings, coleções, filtros e eventos.
- Páginas de complemento disponíveis na Loja e na Experiência All-Fix.
- Personalização por tokens com autorização e restauração imediata.
- CLI com `init --advanced`, catálogo de pontos, schema gerado e cinco exemplos adicionais.
- Compatibilidade mantida para complementos 1.6.0 e receitas GetAll.

## SDK 1.6.0

- Contrato declarativo de extensões no manifesto v1 e API 1.0, com compatibilidade para pacotes existentes.
- Páginas, cards, ações, formulários, configurações, eventos e metadados de jogo por complemento.
- Comunicação entre complementos por capacidades declaradas e versionadas.
- Operações controladas de importação, download HTTPS, extração, aplicação de recursos de texto, backup, restauração e áudio.
- Schemas, template, exemplos e CLI para inicializar, validar, empacotar, inspecionar e testar respostas.
