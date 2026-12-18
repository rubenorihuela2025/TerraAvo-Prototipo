/*
  TerraAvo Scout - prototipo de aula
  Arduino UNO + sensor shield

  Qué hace:
    1. Sigue la cinta negra con 3 line trackers.
    2. Para si el HC-SR04 ve algo a menos de 30 cm y sigue cuando se retira.
    3. Lee los chips RFID del suelo: cada chip es una estación.
    4. En cada estación se para, mide humedad de suelo y DHT11, manda los datos
       a la Raspberry Pi por el USB serie y espera a que la Pi haga la foto.
    5. Tras la última estación se detiene (o en el chip de "salida", ver abajo).

  Bibliotecas (Arduino IDE > Administrar bibliotecas):
    - MFRC522 (GithubCommunity)
    - DHT sensor library (Adafruit) + Adafruit Unified Sensor

  Comandos por el puerto serie (115200 baudios), una letra:
    S  empezar la misión          X  parar en seco
    T  modo prueba (imprime todos los sensores, motores parados)
    F, B, I, D  prueba de motores: adelante, atrás, izquierda, derecha (0,8 s)
    K  la Pi avisa de que ya hizo la foto

  Mensajes que manda (una línea cada uno, separados por comas):
    EVT,READY | EVT,START | EVT,OBSTACLE,<cm> | EVT,CLEAR
    EVT,STATION,<n>,<uid> | DATA,<n>,<humedad%>,<humedad_raw>,<T>,<HR>,<DPV>
    EVT,LEAVE,<n> | EVT,DONE
*/

#include <SPI.h>
#include <MFRC522.h>
#include <DHT.h>

void handleSerial();   // declaración adelantada

// ======================= PINES (tal como están cableados) =======================
const uint8_t ENA = 9;   // L298N ENA (PWM)
const uint8_t IN1 = 8;   // L298N IN1
const uint8_t IN2 = 7;   // L298N IN2
const uint8_t IN3 = 6;   // L298N IN3
const uint8_t IN4 = 5;   // L298N IN4
const uint8_t ENB = 3;   // L298N ENB (PWM)

const uint8_t ECHO_PIN = 2;   // HC-SR04 Echo
const uint8_t TRIG_PIN = 4;   // HC-SR04 Trig

const uint8_t RFID_SS  = 10;  // RC522 SDA (MOSI=11, MISO=12, SCK=13 fijos por SPI)
const uint8_t RFID_RST = A2;  // RC522 RST

const uint8_t SOIL_PIN = A0;  // Humedad de suelo, salida AO
const uint8_t DHT_PIN  = A5;  // DHT11, señal S

const uint8_t LINE_L = A1;    // line tracker izquierdo
const uint8_t LINE_C = A4;    // line tracker central
const uint8_t LINE_R = A3;    // line tracker derecho

// ======================= AJUSTES (tocad aquí) =======================
// Motores: si un lado gira al revés, cambiad INVERT_A / INVERT_B.
// Si el giro sale al revés (izquierda y derecha cambiadas), poned SWAP_SIDES = true.
const bool INVERT_A = false;   // motor del canal A (ENA, IN1, IN2)
const bool INVERT_B = false;   // motor del canal B (ENB, IN3, IN4)
const bool SWAP_SIDES = true; // false: A = izquierda, B = derecha

const int BASE_SPEED  = 100;   // PWM (0-255) en recto [100]
const int TURN_FAST   = 170;   // rueda exterior en las curvas [170]
const int TURN_SLOW   = 0;    // rueda interior en las curvas [0]
const int SEARCH_SPEED = 110;  // giro en el sitio al perder la línea [110]
const int TEST_SPEED  = 130;   // pruebas de motores (comandos F, B, I, D)
const unsigned long STATION_PAUSE_MS = 3000;  // tiempo extra parado en cada estación (ms)

// Line trackers: true si el módulo da HIGH sobre la cinta negra. Se ve con el comando T.
const bool BLACK_IS_HIGH = true;
const unsigned long LOST_STOP_MS = 2500;  // si pierde la línea tanto tiempo, se para

// Obstáculos
const int STOP_CM = 30;                    // umbral de la E2
const unsigned long CLEAR_MS = 800;        // tiempo despejado antes de seguir

// Humedad de suelo (calibrad con el comando T: valor en seco y en tierra húmeda)
const int SOIL_RAW_DRY = 1000;   // lectura con la sonda al aire / tierra seca
const int SOIL_RAW_WET = 350;    // lectura con la sonda en tierra muy húmeda

// Estaciones y chips RFID
const uint8_t N_STATIONS = 2;          // estaciones de la demo
const uint8_t MAX_TAGS   = 3;          // 2 estaciones + 1 chip de "salida" (opcional)
const bool ACCEPT_ANY_TAG = true;      // true: el 1.º chip nuevo es la estación 1, el 2.º la 2, el 3.º la salida
// Si queréis fijar qué chip es cuál, poned aquí sus UID (los imprime el comando T), p. ej. "04A1B2C3".
const char* KNOWN_UIDS[MAX_TAGS] = { "", "", "" };
const bool STOP_AFTER_LAST_STATION = true;  // false: sigue hasta el chip 3 (salida)
const unsigned long REREAD_MS = 6000;       // ignora el mismo chip tras leerlo
const unsigned long SETTLE_MS = 600;        // pausa para que el coche se asiente antes de medir
const unsigned long PHOTO_TIMEOUT_MS = 4000;// espera máxima a la 'K' de la Pi

const unsigned long AUTO_START_MS = 0;      // 0: espera el comando S; >0: arranca solo tras ese tiempo
const unsigned long SERIAL_BAUD = 115200;

// ======================= OBJETOS Y ESTADO =======================
MFRC522 rfid(RFID_SS, RFID_RST);
DHT dht(DHT_PIN, DHT11);

enum State { WAIT_START, RUN, AVOID, DONE };
State state = WAIT_START;

bool testMode = false;
bool photoAck = false;
uint8_t stationsDone = 0;
bool visited[MAX_TAGS + 1];
char tagUid[MAX_TAGS][21];
char lastUid[21] = "";
unsigned long lastUidMs = 0;

int lastDir = 0;                 // -1 la línea quedó a la izquierda, 1 a la derecha
unsigned long lostSince = 0;
unsigned long lastDistMs = 0;
int closeCount = 0;
unsigned long clearSince = 0;
unsigned long bootMs = 0;
unsigned long lastRfidMs = 0;

// ======================= MOTORES =======================
void setMotor(uint8_t en, uint8_t a, uint8_t b, int speed) {
  if (speed > 0) { digitalWrite(a, HIGH); digitalWrite(b, LOW); }
  else if (speed < 0) { digitalWrite(a, LOW); digitalWrite(b, HIGH); speed = -speed; }
  else { digitalWrite(a, LOW); digitalWrite(b, LOW); }
  analogWrite(en, constrain(speed, 0, 255));
}

// left y right entre -255 y 255 (negativo = marcha atrás)
void drive(int left, int right) {
  if (SWAP_SIDES) { int t = left; left = right; right = t; }
  if (INVERT_A) left = -left;
  if (INVERT_B) right = -right;
  setMotor(ENA, IN1, IN2, left);
  setMotor(ENB, IN3, IN4, right);
}

void stopMotors() { drive(0, 0); }

void motorTest(char c) {
  int s = TEST_SPEED;
  if (c == 'F') drive(s, s);
  else if (c == 'B') drive(-s, -s);
  else if (c == 'I') drive(-s, s);
  else if (c == 'D') drive(s, -s);
  delay(800);
  stopMotors();
}

// ======================= SENSORES =======================
bool onLine(uint8_t pin) {
  bool v = digitalRead(pin);
  return BLACK_IS_HIGH ? v : !v;
}

long readDistanceCm() {
  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(2);
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG_PIN, LOW);
  unsigned long d = pulseIn(ECHO_PIN, HIGH, 25000UL);
  if (d == 0) return 999;                       // sin eco: nada delante
  return (long)(d * 0.0343 / 2.0);
}

int readSoilRaw() {
  long sum = 0;
  for (int i = 0; i < 8; i++) { sum += analogRead(SOIL_PIN); delay(10); }
  return (int)(sum / 8);
}

int soilPct(int raw) {
  long p = (long)(SOIL_RAW_DRY - raw) * 100L / (SOIL_RAW_DRY - SOIL_RAW_WET);
  return (int)constrain(p, 0, 100);
}

void readDht(float &t, float &h) {
  for (int i = 0; i < 3; i++) {
    h = dht.readHumidity();
    t = dht.readTemperature();
    if (!isnan(t) && !isnan(h)) return;
    delay(1100);   // el DHT11 no admite lecturas más rápidas
  }
}

float dpvKpa(float t, float rh) {
  float svp = 0.6108 * exp(17.27 * t / (t + 237.3));
  return svp * (1.0 - rh / 100.0);
}

// ======================= RFID =======================
// Devuelve true y rellena uid (hex en mayúsculas) si hay un chip nuevo.
bool readTag(char *uid) {
  if (!rfid.PICC_IsNewCardPresent()) return false;
  if (!rfid.PICC_ReadCardSerial()) return false;
  uid[0] = 0;
  for (byte i = 0; i < rfid.uid.size && i < 10; i++) {
    char b[3];
    sprintf(b, "%02X", rfid.uid.uidByte[i]);
    strcat(uid, b);
  }
  rfid.PICC_HaltA();
  rfid.PCD_StopCrypto1();
  return true;
}

// Devuelve el nº de chip (1..MAX_TAGS) o 0 si no es de la demo.
uint8_t identifyTag(const char *uid) {
  for (uint8_t i = 0; i < MAX_TAGS; i++)
    if (tagUid[i][0] && strcmp(tagUid[i], uid) == 0) return i + 1;
  if (ACCEPT_ANY_TAG)
    for (uint8_t i = 0; i < MAX_TAGS; i++)
      if (!tagUid[i][0]) { strcpy(tagUid[i], uid); return i + 1; }
  return 0;
}

// ======================= MISIÓN =======================
void startMission() {
  stationsDone = 0;
  for (uint8_t i = 0; i <= MAX_TAGS; i++) visited[i] = false;
  lastUid[0] = 0;
  lostSince = 0; lastDir = 0; closeCount = 0;
  state = RUN;
  Serial.println(F("EVT,START"));
}

void finishMission() {
  stopMotors();
  state = DONE;
  Serial.println(F("EVT,DONE"));
}

// Espera a que la Pi mande 'K' (foto hecha) o se agote el tiempo.
void waitPhoto() {
  photoAck = false;
  unsigned long t0 = millis();
  while (!photoAck && state == RUN && millis() - t0 < PHOTO_TIMEOUT_MS) handleSerial();
}

void doStation(uint8_t n, const char *uid) {
  stopMotors();
  Serial.print(F("EVT,STATION,")); Serial.print(n); Serial.print(','); Serial.println(uid);
  delay(SETTLE_MS);

  int raw = readSoilRaw();
  int pct = soilPct(raw);
  float t = NAN, h = NAN;
  readDht(t, h);
  float dpv = (isnan(t) || isnan(h)) ? NAN : dpvKpa(t, h);

  Serial.print(F("DATA,")); Serial.print(n);
  Serial.print(','); Serial.print(pct);
  Serial.print(','); Serial.print(raw);
  Serial.print(','); Serial.print(t, 1);
  Serial.print(','); Serial.print(h, 0);
  Serial.print(','); Serial.println(dpv, 2);

  waitPhoto();
  if (state != RUN) return;       // alguien mandó X mientras esperaba
    unsigned long t0 = millis();
  while (state == RUN && millis() - t0 < STATION_PAUSE_MS) handleSerial();  // pausa, pero atiende la X
  if (state != RUN) return;

  Serial.print(F("EVT,LEAVE,")); Serial.println(n);
  stationsDone++;
  if (stationsDone >= N_STATIONS && STOP_AFTER_LAST_STATION) { finishMission(); return; }
  drive(BASE_SPEED, BASE_SPEED);  // salir del chip
  delay(300);
}

void checkRfid() {
  if (millis() - lastRfidMs < 80) return;
  lastRfidMs = millis();
  char uid[21];
  if (!readTag(uid)) return;
  if (strcmp(uid, lastUid) == 0 && millis() - lastUidMs < REREAD_MS) return;
  strcpy(lastUid, uid);
  lastUidMs = millis();
  uint8_t n = identifyTag(uid);
  if (n == 0 || visited[n]) return;
  visited[n] = true;
  if (n <= N_STATIONS) doStation(n, uid);
  else {                                  // chip de salida
    Serial.print(F("EVT,EXIT,")); Serial.println(uid);
    finishMission();
  }
}

// ======================= LÍNEA Y OBSTÁCULOS =======================
void followLine() {
  bool l = onLine(LINE_L), c = onLine(LINE_C), r = onLine(LINE_R);
  if (c && !l && !r)      { drive(BASE_SPEED, BASE_SPEED); lastDir = 0; lostSince = 0; }
  else if (l && !r)       { drive(TURN_SLOW, TURN_FAST);   lastDir = -1; lostSince = 0; }
  else if (r && !l)       { drive(TURN_FAST, TURN_SLOW);   lastDir = 1;  lostSince = 0; }
  else if (l && r)        { drive(BASE_SPEED, BASE_SPEED); lostSince = 0; }   // cruce o cinta ancha
  else {                                                                       // línea perdida
    if (lostSince == 0) lostSince = millis();
    if (millis() - lostSince > LOST_STOP_MS) {
      stopMotors();
      Serial.println(F("EVT,LOST"));
      state = WAIT_START;
    } else if (lastDir < 0) drive(-SEARCH_SPEED, SEARCH_SPEED);
    else if (lastDir > 0)   drive(SEARCH_SPEED, -SEARCH_SPEED);
    else                    drive(SEARCH_SPEED, SEARCH_SPEED);
  }
}

// true si hay obstáculo a menos de STOP_CM (dos lecturas seguidas)
bool obstacleAhead(long &cm) {
  if (millis() - lastDistMs < 60) return closeCount >= 2;
  lastDistMs = millis();
  cm = readDistanceCm();
  if (cm > 0 && cm <= STOP_CM) closeCount++; else closeCount = 0;
  return closeCount >= 2;
}

// ======================= SERIE Y PRUEBAS =======================
void handleSerial() {
  while (Serial.available()) {
    char c = toupper(Serial.read());
    if (c == 'S') { if (state == WAIT_START || state == DONE) startMission(); }
    else if (c == 'X') { stopMotors(); state = WAIT_START; Serial.println(F("EVT,STOP")); }
    else if (c == 'K') photoAck = true;
    else if (c == 'T') {
      testMode = !testMode; stopMotors();
      Serial.println(testMode ? F("EVT,TEST_ON") : F("EVT,TEST_OFF"));
    }
        else if (c == '1' && state != RUN) {   // solo canal A (MOTOR A), sin INVERT ni SWAP
      setMotor(ENA, IN1, IN2, TEST_SPEED); delay(800); stopMotors();
    }
    else if (c == '2' && state != RUN) {   // solo canal B (MOTOR B), sin INVERT ni SWAP
      setMotor(ENB, IN3, IN4, TEST_SPEED); delay(800); stopMotors();
    }
    else if ((c == 'F' || c == 'B' || c == 'I' || c == 'D') && state != RUN) motorTest(c);
  }
}

void runTest() {
  static unsigned long lastPrint = 0, lastDht = 0;
  static float t = NAN, h = NAN;
  char uid[21];
  if (readTag(uid)) { Serial.print(F("TEST,UID,")); Serial.println(uid); }
  if (millis() - lastDht > 2000) { lastDht = millis(); h = dht.readHumidity(); t = dht.readTemperature(); }
  if (millis() - lastPrint < 300) return;
  lastPrint = millis();
  int raw = analogRead(SOIL_PIN);
  Serial.print(F("TEST,L=")); Serial.print(onLine(LINE_L));
  Serial.print(F(",C="));    Serial.print(onLine(LINE_C));
  Serial.print(F(",R="));    Serial.print(onLine(LINE_R));
  Serial.print(F(",DIST=")); Serial.print(readDistanceCm());
  Serial.print(F(",SOIL_RAW=")); Serial.print(raw);
  Serial.print(F(",SOIL="));     Serial.print(soilPct(raw));
  Serial.print(F(",T="));  Serial.print(t, 1);
  Serial.print(F(",RH=")); Serial.println(h, 0);
}

// ======================= SETUP / LOOP =======================
void setup() {
  Serial.begin(SERIAL_BAUD);
  pinMode(ENA, OUTPUT); pinMode(IN1, OUTPUT); pinMode(IN2, OUTPUT);
  pinMode(ENB, OUTPUT); pinMode(IN3, OUTPUT); pinMode(IN4, OUTPUT);
  stopMotors();
  pinMode(TRIG_PIN, OUTPUT); pinMode(ECHO_PIN, INPUT);
  pinMode(LINE_L, INPUT); pinMode(LINE_C, INPUT); pinMode(LINE_R, INPUT);
  SPI.begin();
  rfid.PCD_Init();
  byte ver = rfid.PCD_ReadRegister(MFRC522::VersionReg);   // 0x91 o 0x92 = lector OK; 0x00 o 0xFF = no responde
  Serial.print(F("EVT,RFID_VERSION,0x")); Serial.print(ver, HEX);
  Serial.println((ver == 0x00 || ver == 0xFF) ? F(",ERROR_CABLEADO") : F(",OK"));
  dht.begin();
  for (uint8_t i = 0; i < MAX_TAGS; i++) {
    strncpy(tagUid[i], KNOWN_UIDS[i], 20);
    tagUid[i][20] = 0;
  }
  bootMs = millis();
  Serial.println(F("EVT,READY"));
  Serial.println(F("EVT,HELP,S=start X=stop T=test F/B/I/D=motores K=foto_ok"));
}

void loop() {
  handleSerial();
  if (testMode) { runTest(); return; }

  switch (state) {
    case WAIT_START:
      stopMotors();
      if (AUTO_START_MS > 0 && millis() - bootMs > AUTO_START_MS) startMission();
      break;

    case RUN: {
      long cm = 999;
      if (obstacleAhead(cm)) {
        stopMotors();
        Serial.print(F("EVT,OBSTACLE,")); Serial.println(cm);
        clearSince = 0;
        state = AVOID;
      } else {
        followLine();
        if (state == RUN) checkRfid();
      }
      break;
    }

    case AVOID: {
      long cm = 999;
      if (obstacleAhead(cm)) clearSince = 0;
      else {
        if (clearSince == 0) clearSince = millis();
        if (millis() - clearSince > CLEAR_MS) {
          Serial.println(F("EVT,CLEAR"));
          state = RUN;
        }
      }
      break;
    }

    case DONE:
      stopMotors();
      break;
  }
}