# All-Fix SDK

Desenvolva complementos declarativos ou programáveis para o All-Fix. O aplicativo interpreta os contratos JSON e usa os próprios componentes de interface. Um complemento pode incluir páginas, cards, formulários, notificações, configurações, operações autorizadas e comunicação com outros complementos.

## Primeiro complemento

Use Python 3.11 ou superior. O CLI usa apenas a biblioteca padrão. O All-Fix precisa incluir o SDK 1.6.0 ou superior para carregar extensões declarativas.

    python tools/allfix_addon.py init meu-addon --id minha-conta.exemplo --name "Meu complemento"
    python tools/allfix_addon.py validate meu-addon --sdk 1.6.0
    python tools/allfix_addon.py pack meu-addon --out Meu-Complemento-1.0.0.zip
    python tools/allfix_addon.py inspect Meu-Complemento-1.0.0.zip

Abra **Loja de jogos → Complementos** no All-Fix. Carregue o ZIP local, revise as permissões e ative o complemento. Abra **Meu complemento** no menu da Loja e selecione **Saudar**.

Com um Desktop compatível com o SDK 1.7.0, acrescente `--advanced` ao comando `init` para criar um `ui.json`. Use `python tools/allfix_addon.py points` para consultar o registro da interface.

Com SDK 1.8.0, `init --program` também cria um `program.json` e demonstra cálculo e persistência. Use `python tools/allfix_addon.py services` para consultar as operações e permissões disponíveis.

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
