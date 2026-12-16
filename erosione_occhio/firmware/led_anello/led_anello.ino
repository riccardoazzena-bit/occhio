/*
 * EROSIONE // OCCHIO — anello LED WS2812
 *
 * Accende un LED dell'anello per ogni dispositivo collegato alla rete,
 * come nel progetto "radio LED". Riceve il conteggio dalla seriale USB
 * (una riga per volta):
 *
 *     C:3\n
 *
 * Il ponte sul computer è `erosione_occhio/led_bridge.py`.
 *
 * Collegamenti (anello WS2812 5V):
 *     DIN  -> D6 (con resistenza 330 ohm in serie)
 *     5V   -> 5V (alimentatore esterno se l'anello ha più di 8 LED)
 *     GND  -> GND (GND comune con Arduino)
 *
 * Libreria richiesta: Adafruit NeoPixel (Gestione librerie dell'IDE Arduino).
 */

#include <Adafruit_NeoPixel.h>

// ---------------------------------------------------------------------------
// configurazione: cambia qui se l'anello è diverso
// ---------------------------------------------------------------------------

#define PIN_LED 6      // pin dati dell'anello
#define NUM_LEDS 16    // numero di LED dell'anello (12 o 16)
#define BAUD 115200    // deve combaciare con led_bridge.py

// ---------------------------------------------------------------------------

struct Colore {
  uint8_t r, g, b;
};

Adafruit_NeoPixel anello(NUM_LEDS, PIN_LED, NEO_GRB + NEO_KHZ800);

int conteggio = 0;          // ultimo valore ricevuto
int conteggioStabile = 0;   // valore dopo l'isteresi
unsigned long ultimoCambio = 0;
const unsigned long ISTERESI_MS = 400;  // evita sfarfallio tra un valore e l'altro

Colore colore[NUM_LEDS];      // colore di ciascun LED (0,0,0 = spento)
uint8_t livello[NUM_LEDS];    // luminosità attuale 0-255
uint8_t obiettivo[NUM_LEDS];  // luminosità desiderata 0 o 255

char riga[16];
uint8_t lunghezza = 0;

// ---------------------------------------------------------------------------

void setup() {
  Serial.begin(BAUD);
  anello.begin();
  anello.setBrightness(110);  // corrente contenuta (16 LED al massimo = ~1 A)
  anello.clear();
  anello.show();
}

void loop() {
  leggiSeriale();

  // isteresi: il conteggio diventa stabile solo dopo un breve silenzio
  if (conteggio != conteggioStabile && millis() - ultimoCambio > ISTERESI_MS) {
    conteggioStabile = conteggio;
  }

  calcolaColori();
  anima();
  delay(15);
}

// ---------------------------------------------------------------------------
// lettura seriale: accetta "C:3", "C:3\n" oppure solo "3"
// ---------------------------------------------------------------------------

void leggiSeriale() {
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\n' || c == '\r') {
      if (lunghezza > 0) {
        riga[lunghezza] = '\0';
        int valore;
        if (riga[0] == 'C' && riga[1] == ':') valore = atoi(riga + 2);
        else valore = atoi(riga);
        if (valore >= 0) {
          conteggio = valore;
          ultimoCambio = millis();
        }
        lunghezza = 0;
      }
    } else if (lunghezza < sizeof(riga) - 1) {
      riga[lunghezza++] = c;
    }
  }
}

// ---------------------------------------------------------------------------
// un LED per dispositivo, colore in base al numero di dispositivi
// ---------------------------------------------------------------------------

void calcolaColori() {
  int accesi = conteggioStabile;
  if (accesi < 0) accesi = 0;
  if (accesi > NUM_LEDS) accesi = NUM_LEDS;

  Colore c;
  if (accesi <= 4) {          // pochi dispositivi: ciano
    c = {0, 170, 255};
  } else if (accesi <= 8) {   // presenza media: ambra
    c = {255, 140, 0};
  } else {                    // affollamento: rosso
    c = {255, 40, 20};
  }

  for (int i = 0; i < NUM_LEDS; i++) {
    bool acceso = (i < accesi);
    colore[i] = acceso ? c : Colore{0, 0, 0};
    obiettivo[i] = acceso ? 255 : 0;
  }
}

// ---------------------------------------------------------------------------
// dissolvenza morbida verso l'obiettivo
// ---------------------------------------------------------------------------

void anima() {
  bool cambiato = false;
  for (int i = 0; i < NUM_LEDS; i++) {
    if (livello[i] < obiettivo[i]) {
      livello[i] = min((int)livello[i] + 20, (int)obiettivo[i]);
      cambiato = true;
    } else if (livello[i] > obiettivo[i]) {
      livello[i] = max((int)livello[i] - 20, (int)obiettivo[i]);
      cambiato = true;
    }
    if (cambiato) {
      anello.setPixelColor(i, anello.Color(
          (uint16_t)colore[i].r * livello[i] / 255,
          (uint16_t)colore[i].g * livello[i] / 255,
          (uint16_t)colore[i].b * livello[i] / 255));
    }
  }
  if (cambiato) anello.show();
}
