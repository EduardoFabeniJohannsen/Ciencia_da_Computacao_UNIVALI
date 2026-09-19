# Estação de Monitoramento com Alerta — ESP32 + LDR

Projeto incremental de IoT desenvolvido para a disciplina **Internet das Coisas** (Escola Politécnica — UNIVALI), sob orientação do professor **Cesar Albenes Zeferino**.

O sistema realiza a leitura de luminosidade do ambiente com um sensor LDR, publica os dados em tempo real na nuvem via protocolo MQTT e dispara um alerta automático quando o ambiente fica escuro.

## Autores

- Eduardo Fabeni Johannsen
- Kauan David Leal

## Sobre o projeto

O trabalho foi desenvolvido em três etapas incrementais:

1. **Sensor + Serial** — leitura periódica do LDR e exibição no Serial Monitor.
2. **Conectividade e Nuvem** — conexão Wi-Fi e publicação dos dados via MQTT no Adafruit IO, com visualização em dashboard.
3. **Atuação e Regra de Alerta** — disparo automático de um alerta (via MQTT e Serial Monitor) quando a luminosidade cai abaixo de um limiar definido, indicando ambiente escuro.

## Arquitetura

```
[Sensor LDR] → [ESP32 - leitura ADC] → [Wi-Fi] → [Broker MQTT: Adafruit IO] → [Dashboard / Alerta]
```

## Hardware utilizado

| Componente          | Descrição                                              |
|---------------------|---------------------------------------------------------|
| Microcontrolador     | ESP32                                                   |
| Sensor               | LDR (Light Dependent Resistor)                          |
| Outros componentes   | Protoboard, jumpers, resistor de 10kΩ (divisor de tensão) |

## Tecnologias e serviços

- **Arduino IDE** (framework ESP32)
- **Bibliotecas:** `WiFi.h`, `PubSubClient`
- **Broker MQTT:** [Adafruit IO](https://io.adafruit.com)
- **Rede:** Wi-Fi institucional (UNIVALI IoT)

## Como funciona

1. O ESP32 conecta à rede Wi-Fi e ao broker MQTT (Adafruit IO), com reconexão automática em caso de queda.
2. A cada 2 segundos, o valor de luminosidade é lido via `analogRead()` e publicado no feed `luminosidade`.
3. Se a luminosidade ficar abaixo do limiar definido (`LIMIAR_ESCURO`), o sistema publica um alerta no feed `alerta` e imprime uma mensagem no Serial Monitor — sem repetir a publicação a cada ciclo, apenas quando o estado muda (de normal para escuro, ou vice-versa).

## Como reproduzir

1. Monte o circuito: LDR em divisor de tensão (com resistor de 10kΩ) ligado a uma entrada ADC do ESP32 (ex.: GPIO34).
2. Instale as bibliotecas `PubSubClient` (Nick O'Leary) pelo Gerenciador de Bibliotecas da Arduino IDE.
3. Configure no código:
   - SSID e senha da rede Wi-Fi;
   - usuário e chave (AIO Key) da sua conta no Adafruit IO.
4. Crie os feeds `luminosidade` e `alerta` na sua conta do Adafruit IO.
5. Compile e faça upload do sketch para o ESP32.
6. Abra o Monitor Serial (9600 baud) para acompanhar as leituras e o dashboard do Adafruit IO para visualizar os dados em tempo real.

> ⚠️ As credenciais de Wi-Fi e a chave do Adafruit IO usadas durante o desenvolvimento **não estão incluídas** neste repositório por segurança. Substitua pelos seus próprios dados antes de compilar.

## Estrutura do repositório

```
.
├── Trabalho_M1.ino                              # Código-fonte do projeto (ESP32)
├── Relatorio_Final_Estacao_Monitoramento.docx   # Relatório final do projeto
└── README.md                                    # Este arquivo
```

## Disciplina

Internet das Coisas — Escola Politécnica, UNIVALI
Professor: Cesar Albenes Zeferino
