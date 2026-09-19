// ============================================================
//  ESTAÇÃO DE MONITORAMENTO COM ALERTA
//  Sensor: LDR (luminosidade)
//  Rede: UNIVALI IoT | Broker: Adafruit IO
// ============================================================


// ---------------- BIBLIOTECAS ----------------
#include <WiFi.h>
#include <PubSubClient.h>


// ---------------- CONFIGURAÇÃO DO SENSOR ----------------
#define LDR_PIN 33
#define LIMIAR_ESCURO 1500


// ---------------- CONFIGURAÇÃO DE WI-FI ----------------
const char* ssid = "UNIVALI IoT";
const char* password = "rqx49ujw";


// ---------------- CONFIGURAÇÃO DO ADAFRUIT IO ----------------
#define AIO_SERVER      "io.adafruit.com"
#define AIO_SERVERPORT  1883
#define AIO_USERNAME    "eduardofabenijohannsen"
#define AIO_KEY         "aio_aMqZ75LKTZdZczYVfyD1aEN3ZCab"

const char* mqtt_topic_luz    = AIO_USERNAME "/feeds/luminosidade";
const char* mqtt_topic_alerta = AIO_USERNAME "/feeds/alerta";
const char* mqtt_client_id    = "ESP32_EstacaoMonitoramento";


// ---------------- OBJETOS GLOBAIS ----------------
WiFiClient espClient;
PubSubClient client(espClient);

unsigned long ultimoEnvio = 0;
const long intervalo = 2000;
bool estadoAlertaAnterior = false;


// ============================================================
//  DIAGNÓSTICO INICIAL DO LDR
//  Executado SOMENTE UMA VEZ ao iniciar
// ============================================================

void diagnosticoInicial() {

  Serial.println();
  Serial.println("========== DIAGNOSTICO INICIAL ==========");

  Serial.print("GPIO utilizado: ");
  Serial.println(LDR_PIN);

  // Faz uma leitura inicial
  int valor = analogRead(LDR_PIN);

  Serial.print("analogRead(): ");
  Serial.println(valor);

  // Calcula tensão aproximada
  float tensao = (valor / 4095.0) * 3.3;

  Serial.print("Tensao estimada: ");
  Serial.print(tensao, 2);
  Serial.println(" V");

  // Calcula percentual
  float percentual = (valor / 4095.0) * 100.0;

  Serial.print("ADC (%): ");
  Serial.print(percentual, 2);
  Serial.println("%");


  // Diagnóstico
  if (valor == 0) {

    Serial.println();
    Serial.println(">>> ATENCAO: leitura = 0");

    Serial.println("Possiveis causas:");
    Serial.println("1. GPIO 34 ligado ao GND");
    Serial.println("2. LDR ligado incorretamente");
    Serial.println("3. Resistor do divisor ausente/incorreto");
    Serial.println("4. Problema em algum fio");
    Serial.println("5. Problema na protoboard");

  } else if (valor >= 4095) {

    Serial.println();
    Serial.println(">>> ATENCAO: leitura = 4095");

    Serial.println("GPIO pode estar recebendo 3.3V diretamente.");
    Serial.println("Verifique o divisor de tensao.");

  } else {

    Serial.println();
    Serial.println(">>> GPIO 34 esta recebendo uma tensao.");
    Serial.println(">>> Leitura ADC funcionando.");

  }

  Serial.println("=========================================");
  Serial.println();
}


// ============================================================
//  FUNÇÕES DE CONEXÃO
// ============================================================

void conectarWiFi() {

  Serial.print("Conectando ao Wi-Fi: ");
  Serial.println(ssid);

  WiFi.begin(ssid, password);

  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }

  Serial.println();
  Serial.println("Wi-Fi conectado!");

  Serial.print("IP local: ");
  Serial.println(WiFi.localIP());
}


void reconectarMQTT() {

  while (!client.connected()) {

    Serial.print("Conectando ao Adafruit IO...");

    if (client.connect(mqtt_client_id, AIO_USERNAME, AIO_KEY)) {

      Serial.println(" conectado!");

    } else {

      Serial.print(" falhou, rc=");
      Serial.print(client.state());
      Serial.println(" — tentando novamente em 5s");

      delay(5000);
    }
  }
}


// ============================================================
//  LÓGICA DE ALERTA
// ============================================================

void verificarAlerta(int luminosidade) {

  bool alertaAtivo = (luminosidade < LIMIAR_ESCURO);

  if (alertaAtivo != estadoAlertaAnterior) {

    if (alertaAtivo) {

      Serial.println("!!! ALERTA: ambiente escuro !!!");

      client.publish(
        mqtt_topic_alerta,
        "ALERTA: ambiente escuro"
      );

    }

    estadoAlertaAnterior = alertaAtivo;
  }
}


// ============================================================
//  SETUP
// ============================================================

void setup() {

  Serial.begin(9600);
  delay(1000);

  Serial.println("Estacao de Monitoramento");
  Serial.println("LDR iniciado!");

  pinMode(LDR_PIN, INPUT);

  // ==========================================================
  // DIAGNÓSTICO EXECUTADO APENAS UMA VEZ
  // ==========================================================

  diagnosticoInicial();
  diagnosticoInicial();
  diagnosticoInicial();


  conectarWiFi();

  client.setServer(AIO_SERVER, AIO_SERVERPORT);
}


// ============================================================
//  LOOP PRINCIPAL
// ============================================================

void loop() {

  // --- Garante que Wi-Fi e MQTT estejam sempre ativos ---


  // 
   if (WiFi.status() != WL_CONNECTED) {
    conectarWiFi();
  }

  if (!client.connected()) {
    reconectarMQTT();
   }

  client.loop();


  // --- Leitura periódica da luminosidade ---

  unsigned long agora = millis();

  if (agora - ultimoEnvio >= intervalo) {

    ultimoEnvio = agora;

    int luminosidade = analogRead(LDR_PIN);

    // ÚNICA informação mostrada continuamente
    Serial.print("Luminosidade: ");
    Serial.println(luminosidade);

    // Verifica alerta
    verificarAlerta(luminosidade);

    // Publica no feed de luminosidade
    char msg[10];

    itoa(luminosidade, msg, 10);

    client.publish(mqtt_topic_luz, msg);


  }
}