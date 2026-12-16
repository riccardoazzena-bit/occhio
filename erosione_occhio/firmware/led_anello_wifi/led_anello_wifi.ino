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
// ---------------------------------------------------------------------------

#define WIFI_SSID "iPhone di Bianca "   // ATTENZIONE: l'hotspot ha uno spazio finale nel nome
#define WIFI_PASS "LA-TUA-PASSWORD"     // <-- inserisci la password dell'hotspot

#define APP_HOST "172.20.10.3"          // IP del computer (ipconfig -> Wi-Fi)
#define APP_PORT 8005

#define PIN_LED D4                      // pin dati dell'anello (cambia se è su un altro pin)
#define NUM_LEDS 16                     // 16 o 12 a seconda dell'anello
#define POLL_MS 2000                    // ogni quanto interrogare l'app

// ---------------------------------------------------------------------------

Adafruit_NeoPixel anello(NUM_LEDS, PIN_LED, NEO_GRB + NEO_KHZ800);

bool wifiOk = false;
bool appOk = false;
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
  if (!wifiOk && ora - ultimoTentativoWifi > 5000) {
    ultimoTentativoWifi = ora;
    WiFi.disconnect();
    WiFi.begin(WIFI_SSID, WIFI_PASS);
  }

  // ---- lettura del conteggio dall'app ----
  if (wifiOk && ora - ultimoPoll >= POLL_MS) {
    ultimoPoll = ora;
    int valore = leggiConteggio();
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
      Serial.println("App non raggiungibile su " APP_HOST ":" "8005");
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

  String url = String("http://") + APP_HOST + ":" + APP_PORT + "/api/status";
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
// coreografia dell'anello
// ---------------------------------------------------------------------------

void anima(unsigned long ora) {
  // fase del movimento continuo
  float t = ora / 1000.0f;
  float fase = t * 2.2f;
  if (lampo > 0) lampo = max(0.0f, lampo - 0.04f);

  if (!wifiOk) {
    // nessuna rete: un LED blu che pulsa lentamente
    uint8_t v = 30 + (uint8_t)(30 * sin(t * 2.0f));
    pulisciEImposta(1, anello.Color(0, 60, v));
    return;
  }

  if (!appOk) {
    // Wi-Fi ok ma app non raggiungibile: un LED ambra lampeggiante
    bool acceso = ((ora / 300) % 2) == 0;
    pulisciEImposta(1, acceso ? anello.Color(160, 90, 0) : 0);
    return;
  }

  int accesi = conteggio;
  if (accesi < 0) accesi = 0;
  if (accesi > NUM_LEDS) accesi = NUM_LEDS;

  // colore per fascia
  uint8_t r, g, b;
  if (accesi <= 4) {
    r = 0; g = 170; b = 255;        // ciano
  } else if (accesi <= 8) {
    r = 255; g = 140; b = 0;        // ambra
  } else {
    r = 255; g = 40; b = 20;        // rosso
  }

  for (int i = 0; i < NUM_LEDS; i++) {
    if (i < accesi) {
      // onda di luce che gira lungo i LED accesi
      float onda = 0.55f + 0.45f * sin(fase - i * 0.9f);
      if (lampo > 0) onda = min(1.0f, onda + lampo);
      anello.setPixelColor(i, anello.Color(
          (uint16_t)r * onda,
          (uint16_t)g * onda,
          (uint16_t)b * onda));
    } else {
      anello.setPixelColor(i, 0);
    }
  }
  anello.show();
}

void pulisciEImposta(int quanti, uint32_t colore) {
  for (int i = 0; i < NUM_LEDS; i++) {
    anello.setPixelColor(i, i < quanti ? colore : 0);
  }
  anello.show();
}
