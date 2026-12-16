/*
 * EROSIONE // OCCHIO — test anello LED WS2812
 *
 * Accende TUTTI i LED dell'anello con luce bianca, per verificare cablaggio,
 * pin dati e alimentazione. Non usa Wi-Fi né l'app: è solo una prova.
 *
 * Collegamenti:
 *     DIN  -> D4 (con resistenza 330 ohm in serie, se ce l'hai)
 *     5V   -> 5V (alimentatore esterno se l'anello ha più di 8 LED)
 *     GND  -> GND (GND in comune con la scheda)
 *
 * Scheda nell'IDE: "NodeMCU 1.0 (ESP-12E Module)" o "LOLIN(WEMOS) D1 R2 & mini".
 * Libreria richiesta: Adafruit NeoPixel.
 */

#include <Adafruit_NeoPixel.h>

// ---------------------------------------------------------------------------
// configurazione: deve combaciare con il cablaggio dell'anello
// ---------------------------------------------------------------------------

#define PIN_LED D4          // pin dati DIN dell'anello
#define NUM_LEDS 16         // 16 o 12 a seconda dell'anello
#define LUMINOSITA 80       // 0-255: tenuta bassa per non sovraccaricare la USB
#define ROSSO 255
#define VERDE 255
#define BLU 255

// ---------------------------------------------------------------------------

Adafruit_NeoPixel anello(NUM_LEDS, PIN_LED, NEO_GRB + NEO_KHZ800);

void setup() {
  Serial.begin(115200);
  anello.begin();
  anello.setBrightness(LUMINOSITA);
  anello.clear();
  anello.show();
  Serial.println("Test anello: controllo LED uno per uno");
}

void loop() {
  // accende un LED per volta: quelli spenti durante il proprio turno sono
  // guasti o non raggiunti dalla catena dati
  for (int i = 0; i < NUM_LEDS; i++) {
    anello.clear();
    anello.setPixelColor(i, anello.Color(ROSSO, VERDE, BLU));
    anello.show();
    Serial.print("LED ");
    Serial.println(i);
    delay(220);
  }

  // poi tutti insieme
  for (int i = 0; i < NUM_LEDS; i++) {
    anello.setPixelColor(i, anello.Color(ROSSO, VERDE, BLU));
  }
  anello.show();
  Serial.println("Tutti i LED accesi");
  delay(2500);
}
