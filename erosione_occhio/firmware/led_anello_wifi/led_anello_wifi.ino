/*
 * EROSIONE // OCCHIO — anello LED WS2812 via Wi-Fi (ESP8266)
 *
 * Versione senza cavo USB: la scheda si collega alla stessa rete Wi-Fi del
 * computer, interroga l'app ogni 2 secondi e accende un LED per ogni
 * dispositivo collegato alla rete.
 *
 *     ESP8266 -> Wi-Fi -> http://<IP-del-computer>:8005/api/status
 *
 * Configurazione: modifica le costanti qui sotto prima di caricare.
 * Libreria richiesta: Adafruit NeoPixel (Gestione librerie dell'IDE Arduino).
 * Scheda consigliata nell'IDE: "NodeMCU 1.0 (ESP-12E Module)" oppure
 * "LOLIN(WEMOS) D1 R2 & mini".
 */

#include <ESP8266WiFi.h>
#include <ESP8266HTTPClient.h>
#include <WiFiClient.h>
#include <Adafruit_NeoPixel.h>

// ---------------------------------------------------------------------------
// configurazione
//
// Se nella stessa cartella esiste `secrets.h` (ignorato da git, non finisce su
// GitHub) i valori definiti lì hanno la precedenza su questi.
// ---------------------------------------------------------------------------

#if defined(__has_include)
#  if __has_include("secrets.h")
#    include "secrets.h"
#  endif
#endif

#ifndef WIFI_SSID
#define WIFI_SSID "iPhone di Bianca "   // ATTENZIONE: l'hotspot ha uno spazio finale nel nome
#endif
#ifndef WIFI_PASS
#define WIFI_PASS "LA-TUA-PASSWORD"     // <-- inserisci la password dell'hotspot (o in secrets.h)
#endif

#ifndef APP_HOST
#define APP_HOST "172.20.10.2"          // IP del computer (ipconfig -> Wi-Fi)
#endif
#ifndef APP_PORT
#define APP_PORT 8005
#endif

#ifndef PIN_LED
#define PIN_LED D4                      // pin dati dell'anello (cambia se è su un altro pin)
#endif
#ifndef NUM_LEDS
#define NUM_LEDS 16                     // 16 o 12 a seconda dell'anello
#endif
#ifndef POLL_MS
#define POLL_MS 2000                    // ogni quanto interrogare l'app
#endif

// ---------------------------------------------------------------------------

Adafruit_NeoPixel anello(NUM_LEDS, PIN_LED, NEO_GRB + NEO_KHZ800);

// IP corrente del computer: parte da APP_HOST e, se non risponde, viene
// cercato automaticamente nella subnet dell'hotspot iPhone (172.20.10.2-14)
String hostApp = APP_HOST;

bool wifiOk = false;
bool appOk = false;
bool ipStampato = false;
int conteggio = 0;
int conteggioPrec = 0;
unsigned long ultimoPoll = 0;
unsigned long ultimoTentativoWifi = 0;
unsigned long ultimoCambio = 0;
float lampo = 0.0f;  // 1.0 -> 0.0 quando cambia il numero di dispositivi

// ---------------------------------------------------------------------------

void setup() {
  Serial.begin(115200);
  anello.begin();
  anello.setBrightness(110);
  anello.clear();
  anello.show();

  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  Serial.println("Connessione Wi-Fi a \"" + String(WIFI_SSID) + "\"...");
}

void loop() {
  unsigned long ora = millis();

  // ---- Wi-Fi ----
  wifiOk = (WiFi.status() == WL_CONNECTED);
  if (!wifiOk) {
    ipStampato = false;
    if (ora - ultimoTentativoWifi > 5000) {
      ultimoTentativoWifi = ora;
      WiFi.disconnect();
      WiFi.begin(WIFI_SSID, WIFI_PASS);
    }
  } else if (!ipStampato) {
    ipStampato = true;
    Serial.print("Wi-Fi connesso, IP ");
    Serial.println(WiFi.localIP());
  }

  // ---- lettura del conteggio dall'app ----
  if (wifiOk && ora - ultimoPoll >= POLL_MS) {
    ultimoPoll = ora;
    int valore = leggiConteggio();
    if (valore < 0) {
      // l'hotspot iPhone assegna IP dinamici: se il computer ha cambiato
      // indirizzo, lo si cerca nella subnet 172.20.10.0/28
      String nuovo = cercaApp();
      if (nuovo.length() > 0) {
        hostApp = nuovo;
        Serial.print("App trovata su ");
        Serial.println(hostApp);
        valore = leggiConteggio();
      }
    }
    if (valore >= 0) {
      appOk = true;
      if (valore != conteggio) {
        conteggioPrec = conteggio;
        conteggio = valore;
        ultimoCambio = ora;
        if (valore > conteggioPrec) lampo = 1.0f;  // nuova presenza: lampo
      }
    } else {
      appOk = false;
      Serial.println("App non raggiungibile");
    }
  }

  if (!wifiOk) appOk = false;

  anima(ora);
  delay(20);
}

// ---------------------------------------------------------------------------
// GET /api/status -> campo "count"
// ---------------------------------------------------------------------------

int leggiConteggio() {
  WiFiClient client;
  HTTPClient http;
  http.setTimeout(1500);

  String url = String("http://") + hostApp + ":" + APP_PORT + "/api/status";
  if (!http.begin(client, url)) return -1;

  int codice = http.GET();
  if (codice != 200) {
    http.end();
    return -1;
  }

  String corpo = http.getString();
  http.end();

  int pos = corpo.indexOf("\"count\":");
  if (pos < 0) return -1;
  return corpo.substring(pos + 8).toInt();
}

// ---------------------------------------------------------------------------
// ricerca automatica del computer nella subnet dell'hotspot iPhone
// ---------------------------------------------------------------------------

bool rispondeApp(const String &host) {
  WiFiClient client;
  HTTPClient http;
  http.setTimeout(400);
  String url = String("http://") + host + ":" + APP_PORT + "/api/ping";
  if (!http.begin(client, url)) return false;
  int codice = http.GET();
  http.end();
  return codice == 200;
}

String cercaApp() {
  String mioIp = WiFi.localIP().toString();
  for (int ultimo = 2; ultimo <= 14; ultimo++) {
    String candidato = String("172.20.10.") + ultimo;
    if (candidato == hostApp || candidato == mioIp) continue;
    if (rispondeApp(candidato)) return candidato;
  }
  return "";
}

// ---------------------------------------------------------------------------
// coreografia dell'anello
// ---------------------------------------------------------------------------

const uint8_t BIANCO = 160;        // luminosità fissa dei LED non assegnati (0-255)
const unsigned long ROT_MS = 120;  // ogni quanto il gruppo rosso avanza di un LED

void anima(unsigned long ora) {
  // fase del movimento continuo
  float t = ora / 1000.0f;
  float fase = t * 2.2f;
  if (lampo > 0) lampo = max(0.0f, lampo - 0.04f);

  if (!wifiOk) {
    // nessuna rete: LED 0 blu pulsante, gli altri restano bianchi
    bool acceso = ((ora / 1500) % 2) == 0;
    statoConUnLed(acceso ? anello.Color(0, 60, 200) : anello.Color(BIANCO, BIANCO, BIANCO));
    return;
  }

  if (!appOk) {
    // Wi-Fi ok ma app non raggiungibile: LED 0 ambra lampeggiante, gli altri bianchi
    bool acceso = ((ora / 300) % 2) == 0;
    statoConUnLed(acceso ? anello.Color(160, 90, 0) : anello.Color(BIANCO, BIANCO, BIANCO));
    return;
  }

  // Ogni persona/dispositivo collegato = un LED ROSSO; il gruppo di LED rossi
  // gira lungo l'anello (un LED ogni ROT_MS). Tutti gli altri LED restano
  // accesi BIANCHI. Lampo sui nuovi arrivi e leggera onda dentro il gruppo.
  int accesi = conteggio;
  if (accesi < 0) accesi = 0;
  if (accesi > NUM_LEDS) accesi = NUM_LEDS;

  int passo = (int)((ora / ROT_MS) % NUM_LEDS);  // posizione del primo LED rosso

  for (int i = 0; i < NUM_LEDS; i++) {
    int rel = (i - passo + NUM_LEDS) % NUM_LEDS;  // 0..accesi-1 = LED rosso
    if (rel < accesi) {
      float onda = 0.75f + 0.25f * sin(fase - rel * 1.1f);
      if (lampo > 0) onda = min(1.0f, onda + lampo);
      anello.setPixelColor(i, anello.Color(
          (uint16_t)(255 * onda), 0, 0));
    } else {
      anello.setPixelColor(i, anello.Color(BIANCO, BIANCO, BIANCO));
    }
  }
  anello.show();
}

void statoConUnLed(uint32_t colore) {
  for (int i = 0; i < NUM_LEDS; i++) {
    anello.setPixelColor(i, i == 0 ? colore : anello.Color(BIANCO, BIANCO, BIANCO));
  }
  anello.show();
}
