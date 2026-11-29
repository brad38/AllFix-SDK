# Complementos programáveis

O SDK 1.8 aceita um programa JSON de instruções em pilha. Use-o para calcular, comparar, avaliar condições, percorrer coleções e produzir resultados para uma ação declarativa. O Desktop interpreta as instruções em uma VM gerenciada. A VM recebe apenas um objeto JSON explícito e devolve um objeto de resultados. Operações do sistema ocorrem em etapas separadas por meio dos serviços autorizados.

## Criar e instalar

```powershell
python tools/allfix_addon.py init meu-calculo --id minha-conta.calculo --name "Meu cálculo" --program
python tools/allfix_addon.py validate meu-calculo --sdk 1.8.0
python tools/allfix_addon.py pack meu-calculo --out Meu-Calculo-1.0.0.zip --sdk 1.8.0
```

Na Loja do All-Fix compatível com SDK 1.8.0, abra **Complementos**, instale o ZIP e ative o complemento. No painel **Meu cálculo**, clique em **Calcular e salvar** para obter 42. Reabra o aplicativo e clique em **Ler cálculo salvo** para consultar o valor persistido. O arquivo `program.json` contém a multiplicação. `extension.json` orquestra o cálculo e a gravação. `ui.json` exibe `result.value.score`.

Para testar uma atualização local, altere o primeiro literal de 6 para 8, incremente a versão em `addon.json`, empacote novamente e instale o novo ZIP com o mesmo ID. O botão calcula 56. Use o rollback no gerenciamento para voltar à revisão anterior e execute a ação novamente para obter 42.

## Instruções

Um documento possui `schema_version: 1` e um array `instructions`. Toda instrução tem `op`; o quadro indica quais também recebem um operando. Saltos contam a partir do índice zero.

| Instruções | Operando e efeito |
| --- | --- |
| `push` | `value`, um inteiro de 64 bits, booleano, nulo ou texto de até 512 unidades UTF-16 |
| `input` | `path`, array de até oito nomes de propriedades. Um array vazio carrega a entrada inteira |
| `get` | `key`, lê uma propriedade do objeto no topo. Chave ausente resulta em nulo |
| `at` | Consome o índice e o array. Um índice fora dos limites interrompe a avaliação |
| `length` | Comprimento de string, array ou objeto |
| `dup`, `pop` | Duplicam ou descartam o topo da pilha |
| `store`, `load` | `key`, gravam ou leem um valor local durante a avaliação |
| `add`, `sub`, `mul`, `div`, `mod` | Operam sobre dois inteiros. Divisão trunca para zero |
| `lt`, `lte`, `gt`, `gte` | Comparam dois inteiros e empilham um booleano |
| `eq`, `ne` | Comparam escalares pelo tipo e valor |
| `and`, `or`, `not` | Operam sobre booleanos |
| `concat` | Concatena dois textos, com limite de 512 unidades UTF-16 |
| `jump`, `jump_if` | `target`, índice de instrução válido. `jump_if` consome um booleano |
| `emit` | `key`, grava um escalar de saída e o retira da pilha |
| `halt` | Termina a avaliação e exige pilha vazia |

Programas de até 64 KiB podem conter até 512 instruções. Cada avaliação pode executar até 20.000 instruções, com orçamento de 100 ms verificado pelo interpretador. A pilha admite 64 valores. Existem até 32 variáveis locais e 32 saídas. A entrada tem até 32 KiB e a saída até 16 KiB. Erros de tipo, estouro aritmético, divisão por zero ou orçamento excedido encerram a avaliação. O host observa cancelamento a cada instrução. A memória do programa é composta de valores JSON limitados, sem referências de objetos ou handles do núcleo.

## Formato e isolamento

| Alternativa | Propriedades relevantes para a escolha |
| --- | --- |
| VM declarativa gerenciada | Distribuição em JSON, sem dependência nativa. Conjunto pequeno de instruções, buffers limitados e interrupção entre instruções. Uma linguagem de uso geral exigiria uma ferramenta adicional para emitir esse formato |
| WebAssembly | Formato portátil com ecossistema amplo. Requer empacotamento, configuração de memória e interrupção no runtime, além de uma interface de host cuidadosamente limitada |
| JavaScript ou Lua | Ferramentas familiares. Exigem isolar objetos nativos, desabilitar módulos ambientados e provar limites e interrupção em toda execução |
| Processo isolado | Permite ferramentas independentes. Precisa de uma barreira do sistema operacional, contrato IPC, validação das mensagens e distribuição da dependência |

O formato escolhido é deliberadamente pequeno. Uma ação pode chamar um serviço, enviar o JSON resultante para o programa e gravar ou exibir suas saídas. O programa não importa módulos, abre processos, manipula a interface diretamente nem chama APIs do sistema. Dados, arquivos e rede passam pelos contratos do Desktop. Extensões de linguagem ou execução nativa exigem uma fronteira de isolamento própria e permanecem fora deste ABI. [Serviços e permissões](SERVICOS.md)
