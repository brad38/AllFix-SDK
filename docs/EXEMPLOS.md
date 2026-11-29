# Exemplos reproduzíveis

Cada pasta de exemplo contém um complemento declarativo independente. O áudio e os textos foram criados para estes exemplos. Valide e empacote cada um com o mesmo comando, alterando a origem e o nome do ZIP.

    python tools/allfix_addon.py build examples/interface --sdk 1.6.0 --out Exemplo-Interface-1.0.0.zip
    python tools/allfix_addon.py inspect Exemplo-Interface-1.0.0.zip
    python tools/allfix_addon.py test examples/provedor --cases examples/provedor-casos.json
    python -m unittest discover -s tests -v

Use uma instalação de teste do All-Fix com SDK 1.6.0 ou superior. Execute **Get-FileHash -Algorithm SHA256** no executável antes da instalação e depois da remoção dos exemplos. Confira que o SHA-256 permanece igual.

| Exemplo | Como conferir |
| --- | --- |
| [Interface](../examples/interface) | Instale e ative o complemento. Abra **Demonstração** na Loja, use **Abrir janela** e configure o modo pelo formulário ou nas configurações do complemento. Feche e reabra o aplicativo para conferir a persistência. Confira a ação também no submenu **Complementos** de um card em **Minha Biblioteca**. |
| [Atualização da interface](../examples/interface-atualizacao) | Instale a versão 1.1.0 de **exemplo.interface** com a versão 1.0.0 instalada. Confira a mensagem atualizada, o modo salvo e o SHA-256 do Desktop. Desative e remova para verificar que a página desaparece. |
| [Atividade](../examples/atividade) | Em um jogo de teste registrado e verificado pelo All-Fix, use **Consultar jogo** e abra o jogo pelo aplicativo. O evento grava a chave **iniciado-pelo-allfix** nos dados privados do complemento. A chave representa o lançamento que o aplicativo observou. |
| [Tradução](../examples/traducao) | Em uma cópia de teste registrada, crie **localizacao-teste.txt** dentro do jogo. Abra **Tradução**, aplique o recurso empacotado e confira o texto. Use **Restaurar original** e compare os bytes com o arquivo inicial. |
| [Som](../examples/sfx) | Abra **Sons** e use **Tocar som**. Com **Tocar som ao concluir downloads** ativado, conclua um download. Desative a configuração e repita. O som automático fica desativado e a ação manual continua disponível. |
| [Provedor](../examples/provedor) e [consumidor](../examples/consumidor) | Instale o consumidor e observe o diagnóstico de dependência ausente. Instale e ative o provedor. Abra **Integração** e consulte a capacidade. Desative o provedor para conferir que a contribuição deixa de estar disponível. |

A ação **Baixar e aplicar tradução** usa um arquivo original do SDK. Ela depende de a URL HTTPS declarada em **extension.json** servir o arquivo com o SHA-256 indicado. Use **Aplicar tradução** para repetir o teste com o recurso empacotado. Para publicar uma demonstração própria, sirva o recurso em URL HTTPS pública sem redirecionamento, prefira uma referência imutável e recalcule o SHA-256.

Os testes do CLI cobrem pacotes, contratos e respostas. Execute os passos no Desktop de teste para validar o ciclo de vida, seletores, consentimentos, áudio e modificações de arquivo.
## Exemplos do SDK 1.8.0

Empacote qualquer exemplo com `python tools/allfix_addon.py pack examples/NOME --out NOME.zip --sdk 1.8.0`. Instale o ZIP na Loja em **Complementos** e ative a revisão. Consulte o manifesto antes de conceder permissões.

| Pasta | Experimento |
| --- | --- |
| `calculo-programavel` | Calcular, salvar e reler 42. O comando `init --program` gera a mesma estrutura |
| `fonte-eventos` | Publicar um placar sintético de 73 pontos |
| `conquistas-programaveis` | Avaliar uma meta de 50 pontos, ajustar os indicadores, notificar e persistir o resultado |
| `sala-local` | Abrir uma sessão WebSocket autorizada, anunciar participantes, trocar mensagens e reconectar |
| `recurso-em-fluxo` | Selecionar o arquivo `recurso-de-teste.txt` fornecido no exemplo, importar com verificação SHA-256 e consultar seu tamanho |
| `traducao-remota` | Baixar um texto autoral por HTTPS, verificar sua integridade, aplicar com backup e restaurar |

Instale **Placar de teste** e **Conquistas por placar** juntos para testar a comunicação entre complementos. No painel da fonte, clique em **Publicar placar de teste**. No painel de conquistas, clique em **Ler placar persistido**, verifique 73 pontos e a indicação da meta atingida. A inscrição usa um filtro para a categoria `treino`. Na aba de conquistas de uma instalação verificada, é possível ler um arquivo autoral de teste `placar-allfix-teste.json` com conteúdo `{"score": 61}`. O Desktop pede autorização para o arquivo informado. Use uma instalação de teste que você controla e remova o recurso de exemplo ao terminar.

O relay de demonstração exige Python 3.11+ e a biblioteca `websockets`. O CLI e os pacotes continuam usando apenas as dependências documentadas na página inicial. A implementação do relay usa os contratos da versão 16.0 e escuta somente no loopback. [API do servidor WebSocket 16.0](https://websockets.readthedocs.io/en/16.0/reference/asyncio/server.html)

```powershell
python -m pip install websockets==16.0
python tools/demo_relay.py
```

Em **Conquistas por placar**, a ação **Consultar placar de teste** obtém 81 pontos do relay após consentimento. Para exercitar **Sala local de teste** com dois clientes no mesmo aplicativo, copie a pasta do exemplo para outra pasta, troque o ID em `addon.json` e a capacidade em `addon.json` e `responses.json`, e escolha outro nome para distinguir os clientes no menu. Empacote e instale ambos.

1. Clique em **Conectar ou reconectar** nos dois painéis e autorize o endereço local.
2. Envie um nome diferente em **Enviar nome e pedir participantes** de cada painel.
3. Clique em **Receber próxima mensagem** até ver a lista com os dois nomes. Em seguida, envie uma mensagem de um painel e receba no outro.
4. Use **Fechar conexão** em um cliente. Consulte o outro cliente para receber a lista atualizada. Abra uma nova sessão e anuncie o nome novamente para testar a reconexão.

O relay usa dados sintéticos, sem associação a protocolos de jogos comerciais.

Em uma instalação de teste que você controla, crie o arquivo UTF-8 `localizacao-teste.txt` com uma mensagem sua. Na seção **Tradução remota de teste** dos detalhes do jogo, use **Baixar tradução**, **Conferir arquivo de destino**, **Aplicar tradução** e **Restaurar arquivo original**. Verifique o conteúdo após aplicar e restaurar. Cada ação sensível exige autorização. Para simular um conflito, altere o arquivo depois da aplicação e tente restaurá-lo; a alteração concorrente impede a restauração. A URL fixa o commit do recurso autoral. [Recurso da tradução de teste](https://raw.githubusercontent.com/brad38/AllFix-SDK/dc2da096a4525a913846c7c4f00efeb39b49c538/examples/traducoes-avancadas/payload/traducao.txt)

Para SFX, use `sfx-avancado`, que associa áudio autorizado a eventos da interface e expõe seus controles nas configurações. [Exemplos de interface avançada](INTERFACE-AVANCADA.md)
