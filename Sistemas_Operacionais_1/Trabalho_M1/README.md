# Simulação de Banco de Dados com Concorrência (Threads e IPC)

Trabalho M1 da disciplina de Sistemas Operacionais — UNIVALI, Ciência da Computação.

- Professor: Michael Douglas Cabral Alves
- Autores: Eduardo Fabeni Johannsen e Kauan David Leal
- Relatório: [relatorio_entrega.pdf](relatorio_entrega.pdf)

## O que faz

Um servidor recebe comandos de um cliente por um pipe nomeado (FIFO) e executa as operações em um "banco" guardado em arquivo texto, usando um pool de threads.

| Arquivo | Função |
|---|---|
| `servidor.c` | Cria o FIFO `/tmp/pipe_db`, inicia 4 threads e coloca cada comando recebido em uma fila circular de 10 posições. As threads retiram os comandos da fila e executam as operações em `banco.txt`, protegidas por mutex. Cada alteração é registrada em `log.txt`. |
| `cliente.c` | Lê comandos do teclado e envia ao servidor pelo FIFO. `sair` encerra. |
| `cliente_teste.c` | Versão do cliente usada nos testes. |
| `banco.h` | Constantes (nome do pipe, tamanho do buffer, da fila e do pool) e a struct `Registro`. |

## Comandos

| Comando | Exemplo |
|---|---|
| `INSERT <id> <nome>` | `INSERT 1 Eduardo` |
| `SELECT <id>` | `SELECT 1` (o resultado aparece no terminal do servidor) |
| `UPDATE <id> <nome>` | `UPDATE 1 Kauan` |
| `DELETE <id>` | `DELETE 1` |

O nome deve ser uma palavra só, sem espaços.

## Como compilar e rodar (Linux ou WSL)

```bash
gcc servidor.c -o servidor -pthread
gcc cliente.c -o cliente
```

Terminal 1:

```bash
./servidor
```

Terminal 2:

```bash
./cliente
```

Os arquivos `banco.txt` e `log.txt` são criados na pasta de onde o servidor foi executado.
