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
