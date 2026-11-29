# Desenvolver e distribuir um complemento

## Arquivos

- **addon.json** identifica o complemento, sua versão, a API, as capacidades e as permissões solicitadas.
- **responses.json** contém respostas declarativas para as capacidades anunciadas. A primeira regra correspondente fornece o resultado.
- **extension.json** declara interface, ações, configurações, eventos e dependências. O manifesto aponta para este arquivo pelo campo **extension** e declara **min_sdk_version** de pelo menos **1.6.0**.
- **program.json** contém instruções opcionais para a VM do SDK 1.8.0. Declare o arquivo e a permissão **runtime.program** no manifesto. [Instruções de programa](PROGRAMAS.md)
- **payload/** é uma convenção para os recursos do complemento, como texto e áudio. Fixe o SHA-256 nas operações que consumirem esses recursos.

Use um ID estável em minúsculas, sob um namespace que você controla. As capacidades fornecidas começam pelo ID do próprio complemento seguido de um ponto. IDs reservados pelo All-Fix e pelo GetAll pertencem aos respectivos projetos.

O primeiro argumento de **init** é uma pasta nova dentro de um diretório existente. O CLI gera um manifesto, uma resposta simples e uma extensão com página e ação. Você também pode copiar [o template](../templates/declarativo) e alterar os IDs, nomes e conteúdo. Use **init --advanced** ou copie [o template avançado](../templates/interface-avancada) para criar contribuições com o SDK 1.7.0.

## Ferramentas

Execute o comando com **python tools/allfix_addon.py**.

| Comando | Resultado |
| --- | --- |
| init PASTA --id ID --name NOME | Cria três documentos iniciais |
| init PASTA --advanced --id ID --name NOME | Gera uma página própria e contribuições para pontos de extensão |
| init PASTA --program --id ID --name NOME | Gera uma extensão programável com cálculo, persistência e interface |
| points | Mostra o catálogo versionado de pontos e componentes em JSON |
| services | Mostra o catálogo versionado de serviços, operações e permissões em JSON |
| validate PASTA_OU_ZIP [--sdk X.Y.Z] | Verifica arquivos, contratos, referências e versão-alvo |
| build PASTA --out PACOTE.zip [--sdk X.Y.Z] | Valida e gera o ZIP repetível, com SHA-256 na saída |
| pack PASTA --out PACOTE.zip [--sdk X.Y.Z] | Equivale a build |
| inspect PASTA_OU_ZIP [--sdk X.Y.Z] | Mostra manifesto, conteúdo, tamanhos e SHA-256 do ZIP |
| test PASTA_OU_ZIP --cases CASOS.json [--sdk X.Y.Z] | Valida o pacote e compara respostas com os casos esperados |

Grave o ZIP fora da origem, em um destino que ainda não existe. O empacotador inclui todos os arquivos da pasta do complemento. Confira o conteúdo com **inspect** antes de publicar.

O arquivo de testes de respostas contém **cases**. Cada caso contém **capability**, **payload** e **expected**. Use uma lista vazia quando nenhuma regra deve responder e uma lista com um objeto quando deve haver um resultado. As ações do aplicativo são exercitadas no Desktop. [Casos de exemplo](../examples/provedor-casos.json).

## Publicação e atualizações

No manifesto, informe o repositório GitHub que você controla e o nome exato do ZIP anexado a cada release. O marcador opcional **{version}** é substituído pela versão da release.

    "update": {
      "repository": "minha-conta/meu-complemento",
      "asset_name": "Meu-Complemento-{version}.zip",
      "include_prereleases": false
    }

Publique o ZIP validado em **GitHub Releases** no seu repositório. Para este exemplo, use a tag **v1.0.0**, a versão **1.0.0** no manifesto e o anexo **Meu-Complemento-1.0.0.zip**. Preserve a correspondência entre tag, versão e pacote para que o aplicativo encontre a atualização.

Para atualizar, preserve o ID e incremente o campo **version** em **addon.json**. Valide para o menor SDK suportado, gere um ZIP novo e teste a atualização sobre uma instalação anterior. Use o fluxo de atualização em **Complementos** ou instale o ZIP atualizado pelo mesmo gerenciador. O usuário deve autorizar permissões adicionais no Desktop.

Mantenha os IDs e tipos de configurações persistentes durante atualizações compatíveis. Se um valor salvo for incompatível com o tipo atual, o aplicativo carrega o padrão declarado.
