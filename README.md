# All-Fix SDK

Desenvolva complementos declarativos ou programáveis para o All-Fix. O aplicativo interpreta os contratos JSON e usa os próprios componentes de interface. Um complemento pode incluir páginas, cards, formulários, notificações, configurações, operações autorizadas e comunicação com outros complementos.

O **All-Fix 3.6.0** inclui o **SDK 1.8.0**. O desenvolvimento de complementos usa este repositório e uma instalação do All-Fix para testar o ZIP. A criação, a validação e o empacotamento funcionam com Python 3.11 ou superior.

A **prévia do SDK 1.9.0** acrescenta páginas de tela grande e atalhos focados. Use um Desktop que declare suporte ao SDK 1.9.0 para carregar esses complementos. [Guia de navegação por teclado](docs/INTERFACE-AVANCADA.md#tela-grande-e-teclado)

## Primeiro complemento

Clone este repositório ou baixe o código da branch `main` e execute os comandos na pasta do SDK. O CLI usa apenas a biblioteca padrão do Python.

    python tools/allfix_addon.py init meu-addon --id minha-conta.exemplo --name "Meu complemento"
    python tools/allfix_addon.py validate meu-addon --sdk 1.8.0
    python tools/allfix_addon.py pack meu-addon --sdk 1.8.0 --out Meu-Complemento-1.0.0.zip
    python tools/allfix_addon.py inspect Meu-Complemento-1.0.0.zip

Abra **Loja de jogos → Complementos → Adicionar complemento** no All-Fix. Selecione o ZIP local, revise as permissões e ative o complemento. Abra **Meu complemento** no menu da Loja e selecione **Saudar**.

Para atualizar, mantenha o ID, incremente a versão em `addon.json` e empacote um novo ZIP. Instale-o pelo mesmo gerenciador ou distribua-o pelo fluxo de atualização via GitHub Releases. [Guia de atualização](docs/DESENVOLVIMENTO.md#publicação-e-atualizações)

## Capacidades e limites

| SDK mínimo | Capacidades |
| --- | --- |
| 1.6.0 | Extensões declarativas, ações, preferências, eventos e comunicação por capacidades. |
| 1.7.0 | Interface declarativa avançada com `ui.json`, componentes, vínculos de dados e temas controlados. Use `init --advanced` e `points` no CLI. |
| 1.8.0 | VM com `program.json`, dados persistentes, eventos personalizados e serviços autorizados de arquivos, jogos e rede JSON. Use `init --program` e `services` no CLI. |
| 1.9.0 (prévia) | Páginas em tela cheia do aplicativo, navegação direcional e atalhos para botões da página ativa. |

O All-Fix 3.6.0 também aceita complementos dos contratos anteriores. A VM executa instruções limitadas com entrada e saída JSON. Arquivos e rede passam por serviços com escopo e permissões. Execução de processos arbitrários, acesso direto ao DOM, TCP/UDP direto, P2P e armazenamento de credenciais estão fora do contrato. Integrações com jogos dependem dos dados ou protocolos que cada projeto fornece.

- [Programas, instruções e limites da VM](docs/PROGRAMAS.md)
- [Serviços, eventos e permissões](docs/SERVICOS.md)
- [Pontos de extensão, componentes e propriedades](docs/MATRIZ-INTERFACE.md)
- [Bindings, eventos, temas e exemplos avançados](docs/INTERFACE-AVANCADA.md)
- [Desenvolvimento, empacotamento, publicação e atualização](docs/DESENVOLVIMENTO.md)
- [Referência de contratos, eventos, permissões e operações](docs/REFERENCIA.md)
- [Exemplos e reprodução das verificações](docs/EXEMPLOS.md)
- [Compatibilidade, segurança e manutenção](docs/MANUTENCAO.md)
- [Changelog](CHANGELOG.md)

| Pasta | Conteúdo |
| --- | --- |
| sdk/ | Contratos públicos C# versionados |
| schemas/ | Contratos JSON para editores e CI |
| templates/ | Projeto mínimo para copiar e adaptar |
| examples/ | Extensões instaláveis de demonstração |
| tools/ | CLI de desenvolvimento |
| tests/ | Testes de pacotes e contratos |

## Licenciamento

Este repositório disponibiliza o código de referência do SDK. A licença de reutilização e redistribuição ainda não foi definida pelo proprietário do All-Fix.
