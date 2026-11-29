# Manutenção e segurança

## Versionamento e compatibilidade

| Componente | Versão independente |
| --- | --- |
| Desktop | Versão de distribuição do All-Fix |
| SDK | SemVer do conjunto de capacidades do host |
| Protocolo | **api_version** no manifesto, atualmente 1.0 |
| Contratos JSON | **manifest_version** ou **schema_version** de cada documento |
| Complementos | **version** do pacote e versão de cada capacidade fornecida |

A extensão é opcional no manifesto v1. Um complemento existente sem extensão continua com **permissions** vazio. IDs, origens e contratos de instalação do GetAll mantêm suas versões próprias. Declare **min_sdk_version** para usar novas capacidades e use **max_sdk_version** quando houver limite de compatibilidade verificado. A interface avançada exige SDK 1.7.0. Os serviços e a VM exigem SDK 1.8.0. Os complementos de 1.6.0 e 1.7.0 continuam aceitos pelo host.

Uma capacidade nova exige aumento da versão do SDK. Mudanças incompatíveis nos documentos exigem revisão do contrato. Atualize a referência, o schema, os exemplos e os testes junto com o contrato. Use a opção **--sdk** do validador para verificar as versões declaradas. O CLI também valida referências entre arquivos, permissões e regras que não são expressáveis pelo JSON Schema.

## Fonte canônica

O projeto **AddonSdk** do Desktop mantém os contratos C#, os schemas e os registros de serviços e interface. Use a exportação desse projeto para sincronizar o SDK e registrar o commit de origem. O CLI, a documentação e os exemplos são mantidos neste repositório. Valide os mesmos pacotes com o CLI e o parser do Desktop para verificar a compatibilidade entre as duas ferramentas.

O SDK compila a partir dos contratos exportados e de dependências públicas. Seu projeto em **sdk/** declara os requisitos de .NET. O desenvolvimento declarativo com Python 3.11 ou superior funciona com os schemas e o CLI.

## Segurança

- Solicite as permissões que o complemento usa. As operações sensíveis informam ao usuário o complemento, a origem ou o destino antes de executar.
- Use caminhos relativos com barras **/** e até 240 caracteres. O host verifica travessia de pasta, links, junções, nomes reservados, colisões e limites.
- O ZIP aceita até 256 arquivos, 32 MiB compactados, 32 MiB expandidos e 2 MiB por documento JSON. Use Deflate ou Store, arquivos comuns e SHA-256 nos recursos consumidos pelas operações.
- Dados e arquivos de cada complemento ficam em armazenamento próprio. O host separa configurações e metadados por ID. Operações sobre jogos exigem o contexto de uma instalação verificada.
- Verifique a procedência do ZIP e compare o SHA-256 com o valor divulgado por uma fonte confiável. A procedência do valor importa tanto quanto a correspondência dos bytes.
- Revise permissões novas ao atualizar. A desativação revoga o acesso em execução e retira as contribuições da Loja.
- Consulte os diagnósticos do gerenciador, os logs do aplicativo e a saída de **inspect**. Preserve o backup de um recurso alterado enquanto houver necessidade de restauração.
- A VM do SDK 1.8 interpreta programas JSON com limites próprios. Mantenha a lógica de cálculo no programa e declare suas operações autorizadas na extensão. A VM recebe somente dados explícitos e devolve um resultado JSON. [Programas e isolamento](PROGRAMAS.md)

Inclua no seu próprio projeto apenas código e recursos que você tenha direito de distribuir. A licença do SDK depende de decisão do proprietário.
