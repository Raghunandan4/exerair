// ============================================================================
// ExerAir core unit firmware  v0.3
// ESP32-C6 SuperMini, arduino-esp32 3.x
// BLE (Nordic UART) <-> app. Skips LEDs, DETECT and the display-unit UART.
// v0.2: 4-button D-pad on the core, sent to the app as  BTN,<UP|DOWN|LEFT|RIGHT>,<1|0>
// v0.3: ESP-NOW link to the display unit (ESP32-S3), paired by MAC address.
//       The display speaks the same text commands as the app (CAL,I  TRAIN,E,35  SET,E,55  STOP ...)
//       and gets every reply line too, plus P,<cmH2O> at 50 Hz and ST once a second.
//       Whoever started CAL / BASE / TRAIN (app or display) owns it: if that side drops, valves open.
//       BASE,I / BASE,E: one-breath baseline. The valve shuts (leak hole only) and the user makes
//       BASE_EFFORTS maximal efforts; each scores the highest pressure held for a full second,
//       the usual way MIP / MEP are measured. The display's Baseline page uses it. (CAL, the
//       step-by-step ladder, is still there for the app.)
// ============================================================================
#include <Wire.h>
#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLEUtils.h>
#include <BLE2902.h>
#include <WiFi.h>
#include <esp_now.h>
#include <esp_wifi.h>

#define HSC_P_MIN        -400.0f   // HSCDRRN400MD2A3: ±400 mbar differential
#define HSC_P_MAX         400.0f
#define HSC_UNIT_TO_CMH2O 1.0197f  // mbar -> cmH2O

#define FW_VERSION      "0.3"
#define DEVICE_NAME     "ExerAir-Core"

// ---------------------------------------------------------------- display link (ESP-NOW)
// The display unit's ESP32-S3 MAC. Its Serial Monitor prints "My MAC" at boot, and the Arduino
// upload log shows it too ("MAC: ..."). This core prints its own MAC at boot: put that one in the
// display's config.h (CORE_MAC). All zeros = not paired: the link stays off.
static const uint8_t DISPLAY_MAC[6] = { 0x84, 0xFC, 0xE6, 0x73, 0xDA, 0x84 };   // display ESP32-S3
#define NOW_CHANNEL     1          // Wi-Fi channel, must match ESPNOW_CHANNEL on the display
#define NOW_STREAM_MS   20         // P,<cmH2O> to the display at 50 Hz (the game ticks at 60 Hz)
#define NOW_STATUS_MS   1000       // ST to the display once a second (mode, targets, battery)
#define NOW_TIMEOUT_MS  1500       // nothing from the display this long = it is gone

// ---------------------------------------------------------------- pins
#define PIN_SERVO_MEP   5      // exhalation valve
#define PIN_SERVO_MIP   14     // inhalation valve
#define PIN_SDA         6
#define PIN_SCL         7
#define PIN_BOOST_EN    18     // 4.0 V boost for servos (R12 holds it off)
#define PIN_VBAT_ADC    0      // battery / 2 (R5 / R6 divider)

// ---------------------------------------------------------------- D-pad
// Each key goes between its pin and GND; the D-pad board's common pin goes to GND.
// Internal pull-ups, pressed = LOW. GPIO1-4 sit next to each other on the TX/RX/0..7 header.
// (GPIO4 is a strapping pin, but it only matters if the JTAG eFuse is burned, so a key there is fine.)
#define PIN_BTN_UP       1
#define PIN_BTN_DOWN     2
#define PIN_BTN_LEFT     3
#define PIN_BTN_RIGHT    4
#define BTN_SAMPLE_MS    4        // 3 equal samples in a row (12 ms) = debounced

// ---------------------------------------------------------------- HSC sensor
// SET THESE FROM YOUR SENSOR'S PART NUMBER (HSC... D = differential, G = gauge)
#define HSC_ADDR        0x28
// Sensor range: HSC_P_MIN / HSC_P_MAX / HSC_UNIT_TO_CMH2O are set at the top of this file
// (HSCDRRN400MD2A3 = +-400 mbar). A second, +-5 psi copy used to sit here and silently won.
#define SENSOR_SIGN     +1         // make exhalation read POSITIVE; flip to -1 if not
#define HSC_OUT_MIN     1638.0f    // 10% of 2^14
#define HSC_OUT_MAX     14745.0f   // 90% of 2^14

// ---------------------------------------------------------------- servos
#define SERVO_MIN_US    500
#define SERVO_MAX_US    2500
#define SERVO_RANGE     270
#define PWM_FREQ        50
#define PWM_BITS        14
#define MOVE_MS_PER_DEG 8
#define SETTLE_MS       500        // ignore breaths this long after a valve move

// ---------------------------------------------------------------- targets
const float TARGET[]  = {  5,  15,  35,  55,  75,  90, 120, 150, 175, 190 };
const int   N_LEVELS  = sizeof(TARGET) / sizeof(TARGET[0]);
// valve angle for each target. ONLY MEP 5 cmH2O = 18 deg is measured. CALIBRATE.
const int   MEP_ANGLE[] = { 18,  36,  54,  72,  90, 108, 126, 144, 162, 180 };
const int   MIP_ANGLE[] = { 18,  36,  54,  72,  90, 108, 126, 144, 162, 180 };
#define MEP_OPEN_DEG    0          // fully open (no resistance). CHECK on the valve
#define MIP_OPEN_DEG    0

// ---------------------------------------------------------------- breath detection
#define BREATH_START    3.0f       // |cmH2O| that starts a breath
#define BREATH_END      1.5f       // |cmH2O| that ends it ...
#define BREATH_END_MS   150        // ... after staying below for this long
#define BREATH_MIN_MS   250        // shorter blips are ignored
#define CAL_ATTEMPTS    3          // tries per target during calibration
#define CAL_TIMEOUT_MS  60000      // no breath for this long -> calibration aborted
#define LIVE_PERIOD_MS  100        // 10 Hz live stream

// ---------------------------------------------------------------- one-breath baseline (BASE,E / BASE,I)
#define MEP_SEAL_DEG     180       // valve shut except for its leak hole (~2 mm). CHECK on the valve
#define MIP_SEAL_DEG     180
#define BASE_EFFORTS     3         // best of this many maximal efforts
#define BASE_WINDOW_MS   1000      // an effort scores its highest average over this long ...
#define BASE_WIN_SAMPLES 200       // ... (200 sensor samples at 200 Hz)
#define BASE_MAX_HOLD_MS 4000      // an effort longer than this: the valve opens (safety)
#define BASE_REST_MS     4000      // rest between efforts
#define BASE_TIMEOUT_MS  60000     // no effort for this long -> test stopped, valves open

// ---------------------------------------------------------------- BLE UUIDs
#define NUS_SERVICE  "6E400001-B5A3-F393-E0A9-E50E24DCCA9E"
#define NUS_RX       "6E400002-B5A3-F393-E0A9-E50E24DCCA9E"
#define NUS_TX       "6E400003-B5A3-F393-E0A9-E50E24DCCA9E"

// ============================================================================
// state
// ============================================================================
enum Mode { M_IDLE, M_CAL, M_TRAIN, M_BASE };
Mode mode = M_IDLE;
bool dirE = false, dirI = false;          // active directions
int  levelE = 0, levelI = 0;              // current target index per direction

struct Servo { int pin; int cur; int target; uint32_t last; };
Servo sMEP = { PIN_SERVO_MEP, MEP_OPEN_DEG, MEP_OPEN_DEG, 0 };
Servo sMIP = { PIN_SERVO_MIP, MIP_OPEN_DEG, MIP_OPEN_DEG, 0 };
uint32_t settleUntil = 0;

// sensor
float pressure = 0, zeroOffset = 0;
int   sensorFails = 0;
bool  sensorOK = false;

// breath machine
bool  inBreath = false;
int   breathSign = 0;                     // +1 exhale, -1 inhale
float breathPeak = 0;
uint32_t breathStart = 0, belowSince = 0;

// calibration
char  calDirs[2]; int calN = 0, calIdx = 0;
int   calLevel = 0, calTries = 0;
float calMax = 0;
int   calResult[2] = { -1, -1 };
float calMaxRes[2] = { 0, 0 };
uint32_t calLastBreath = 0;

// one-breath baseline
enum BaseState { B_PREP, B_GO, B_EFFORT, B_REST };
BaseState baseState = B_PREP;
int   baseSign = 1;                       // +1 exhale (MEP), -1 inhale (MIP)
int   baseTry = 0;                        // efforts scored so far
float baseBest = 0;                       // best score, cmH2O
bool  baseValveOpen = false;              // opened after an over-long effort, shut again for the next
uint32_t baseSince = 0;                   // start of the current wait / effort / rest
uint32_t baseBelow = 0;                   // effort: when the pressure dropped below BREATH_END
float baseWin[BASE_WIN_SAMPLES]; int baseWinN = 0, baseWinI = 0;
float baseWinSum = 0, baseEffortBest = 0, baseEffortPeak = 0;

// BLE
BLECharacteristic *txChar;
volatile bool connected = false;
bool wasConnected = false;
bool liveOn = false;
uint32_t lastLive = 0;

// display link (ESP-NOW)
bool nowReady = false;                    // ESP-NOW up and the display's MAC is set
volatile bool dispSeen = false;           // something arrived from the display since boot
volatile uint32_t lastDispRx = 0;         // millis() of the last packet from the display
bool dispAlive = false;                   // heard from the display in the last NOW_TIMEOUT_MS
uint32_t lastStream = 0, lastDispStatus = 0;

// who started the current CAL / TRAIN: 'A' = app (BLE), 'D' = display, 0 = nobody (idle)
char owner = 0;

// command queue: the BLE and ESP-NOW callbacks run in different tasks, so they hand
// lines over through a FreeRTOS queue; loop() executes them.
#define CMDQ 16
struct CmdItem { char src; char line[64]; };   // src: 'A' app, 'D' display
QueueHandle_t cmdQueue;
String rxBuf;                             // BLE task only

void enqueueCmd(char src, const char *s, int n) {
  CmdItem it;
  it.src = src;
  if (n > (int)sizeof(it.line) - 1) n = sizeof(it.line) - 1;
  memcpy(it.line, s, n);
  it.line[n] = 0;
  xQueueSend(cmdQueue, &it, 0);           // full: dropped
}

// ============================================================================
// output
// ============================================================================
enum { TO_SERIAL = 1, TO_APP = 2, TO_DISP = 4, TO_ALL = 7 };

void sendTo(uint8_t to, const String &s) {  // newline-terminated lines
  const char *p = s.c_str();
  int n = s.length();
  if (to & TO_SERIAL) Serial.print(s);
  if ((to & TO_DISP) && nowReady && dispAlive) {   // one ESP-NOW packet (max 250 bytes) per piece
    for (int i = 0; i < n; i += 250)
      esp_now_send(DISPLAY_MAC, (const uint8_t *)(p + i), min(250, n - i));
  }
  if ((to & TO_APP) && connected) {                // BLE: 20-byte chunks
    for (int i = 0; i < n; i += 20) {
      txChar->setValue((uint8_t *)(p + i), min(20, n - i));
      txChar->notify();
      delay(4);
    }
  }
}

void send(const String &s) { sendTo(TO_ALL, s); }   // events go to the app and the display

void printMac(const char *label, const uint8_t *m) {
  Serial.printf("%s %02X:%02X:%02X:%02X:%02X:%02X\n", label, m[0], m[1], m[2], m[3], m[4], m[5]);
}

float batteryV() { return analogReadMilliVolts(PIN_VBAT_ADC) * 2 / 1000.0f; }

const char *modeName() {
  return mode == M_IDLE ? "IDLE" : mode == M_CAL ? "CAL" : mode == M_BASE ? "BASE" : "TRAIN";
}
String dirName() { return dirE && dirI ? "B" : dirE ? "E" : dirI ? "I" : "-"; }

void sendStatus(uint8_t to) {
  sendTo(to, "ST," + String(modeName()) + "," + dirName() +
       ",E" + String(TARGET[levelE], 0) + ",I" + String(TARGET[levelI], 0) +
       "," + String(batteryV(), 2) + "V," + (sensorOK ? "SENS_OK" : "SENS_ERR") + "\n");
}

// ============================================================================
// servos / valves
// ============================================================================
void servoWrite(int pin, int deg) {
  deg = constrain(deg, 0, SERVO_RANGE);
  uint32_t us = SERVO_MIN_US + (uint32_t)(SERVO_MAX_US - SERVO_MIN_US) * deg / SERVO_RANGE;
  ledcWrite(pin, us * ((1UL << PWM_BITS) - 1) / (1000000UL / PWM_FREQ));
}

void servoTick(Servo &s) {
  if (s.cur != s.target && millis() - s.last >= MOVE_MS_PER_DEG) {
    s.last = millis();
    s.cur += (s.target > s.cur) ? 1 : -1;
    servoWrite(s.pin, s.cur);
    settleUntil = millis() + SETTLE_MS;
  }
}

void applyValves() {                       // set servo targets from mode + levels
  if (mode == M_BASE) {                    // the tested direction shut, the other one open
    sMEP.target = dirE && !baseValveOpen ? MEP_SEAL_DEG : MEP_OPEN_DEG;
    sMIP.target = dirI && !baseValveOpen ? MIP_SEAL_DEG : MIP_OPEN_DEG;
    return;
  }
  bool useE = (mode != M_IDLE) && dirE;
  bool useI = (mode != M_IDLE) && dirI;
  if (mode == M_CAL) {                     // only the direction being tested
    useE = calDirs[calIdx] == 'E';
    useI = calDirs[calIdx] == 'I';
  }
  sMEP.target = useE ? MEP_ANGLE[mode == M_CAL ? calLevel : levelE] : MEP_OPEN_DEG;
  sMIP.target = useI ? MIP_ANGLE[mode == M_CAL ? calLevel : levelI] : MIP_OPEN_DEG;
}

void openAll(const char *why) {
  mode = M_IDLE; dirE = dirI = false;
  applyValves();
  send(String("IDLE,") + why + "\n");
}

// ============================================================================
// sensor
// ============================================================================
bool readHSC(float &cm) {
  if (Wire.requestFrom((uint8_t)HSC_ADDR, (uint8_t)2) != 2) return false;
  uint8_t b1 = Wire.read(), b2 = Wire.read();
  uint8_t st = b1 >> 6;                    // 0 ok, 2 stale, 3 diagnostic fault
  if (st == 3) return false;
  if (st == 2) { cm = pressure; return true; }
  uint16_t c = ((uint16_t)(b1 & 0x3F) << 8) | b2;
  float p = (c - HSC_OUT_MIN) * (HSC_P_MAX - HSC_P_MIN) / (HSC_OUT_MAX - HSC_OUT_MIN) + HSC_P_MIN;
  cm = SENSOR_SIGN * p * HSC_UNIT_TO_CMH2O;
  return true;
}

void tare() {                              // zero with the mouthpiece open to air
  float sum = 0; int n = 0;
  for (int i = 0; i < 100; i++) {
    float v;
    if (readHSC(v)) { sum += v; n++; }
    delay(5);
  }
  if (n > 50) { zeroOffset = sum / n; sensorOK = true; send("TARE," + String(zeroOffset, 2) + "\n"); }
  else { sensorOK = false; send("ERR,SENSOR\n"); }
}

void baseSample();                         // one-breath baseline, below

void sensorTick() {
  static uint32_t last = 0;
  if (millis() - last < 5) return;         // 200 Hz
  last = millis();
  float raw;
  if (readHSC(raw)) {
    sensorFails = 0; sensorOK = true;
    pressure = 0.7f * pressure + 0.3f * (raw - zeroOffset);   // light smoothing
    if (mode == M_BASE) baseSample();
  } else if (++sensorFails == 20) {
    sensorOK = false;
    send("ERR,SENSOR\n");
    if (mode != M_IDLE) openAll("SENSOR_FAULT");
  }
}

// ============================================================================
// breath detection
// ============================================================================
void onBreath(int sign, float peak);

void breathTick() {
  if (!sensorOK) return;
  float a = fabsf(pressure);
  uint32_t now = millis();
  if (!inBreath) {
    if (a >= BREATH_START && now >= settleUntil) {
      inBreath = true; breathSign = pressure > 0 ? 1 : -1;
      breathPeak = a; breathStart = now; belowSince = 0;
    }
    return;
  }
  // a breath ends if pressure flips sign or stays low
  if ((pressure > 0 ? 1 : -1) == breathSign) breathPeak = max(breathPeak, a);
  if (a < BREATH_END || (pressure > 0 ? 1 : -1) != breathSign) {
    if (!belowSince) belowSince = now;
    if (now - belowSince >= BREATH_END_MS) {
      inBreath = false;
      if (belowSince - breathStart >= BREATH_MIN_MS) onBreath(breathSign, breathPeak);
    }
  } else belowSince = 0;
}

// ============================================================================
// calibration
// ============================================================================
void calStartDir() {
  calLevel = 0; calTries = 0; calMax = 0;
  calLastBreath = millis();
  applyValves();
  send(String("CAL,") + calDirs[calIdx] + ",TEST," + String(TARGET[0], 0) + "\n");
}

void calFinishDir(int startLevel) {
  char d = calDirs[calIdx];
  calResult[calIdx] = startLevel;
  calMaxRes[calIdx] = calMax;
  if (d == 'E') levelE = startLevel; else levelI = startLevel;
  send(String("CAL,") + d + ",RESULT," + String(TARGET[startLevel], 0) +
       ",MAX," + String(calMax, 1) + "\n");
  if (++calIdx < calN) { calStartDir(); return; }
  String done = "CAL,DONE";
  for (int i = 0; i < calN; i++)
    done += String(",") + calDirs[i] + String(TARGET[calResult[i]], 0);
  send(done + "\n");
  mode = M_IDLE; dirE = dirI = false; applyValves();
}

void calOnBreath(int sign, float peak) {
  char d = calDirs[calIdx];
  if ((d == 'E') != (sign > 0)) return;      // wrong direction, ignore
  calLastBreath = millis();
  calMax = max(calMax, peak);
  float t = TARGET[calLevel];
  if (peak >= t) {
    send(String("CAL,") + d + ",PASS," + String(t, 0) + "," + String(peak, 1) + "\n");
    if (calLevel == N_LEVELS - 1) { calFinishDir(N_LEVELS - 1); return; }   // passed all
    calLevel++; calTries = 0; applyValves();
    send(String("CAL,") + d + ",TEST," + String(TARGET[calLevel], 0) + "\n");
  } else {
    calTries++;
    send(String("CAL,") + d + ",MISS," + String(t, 0) + "," + String(peak, 1) +
         "," + String(calTries) + "/" + String(CAL_ATTEMPTS) + "\n");
    if (calTries >= CAL_ATTEMPTS) calFinishDir(calLevel);   // first target not reached
  }
}

// ============================================================================
// one-breath baseline: runs on every sensor sample (200 Hz) while mode == M_BASE
// ============================================================================
//   BASE,<d>,PREP            accepted, valve shutting
//   BASE,<d>,GO,<n>,<of>     breathe now: effort n of <of>
//   BASE,<d>,SHORT,<peak>    let go before a full second: same effort again
//   BASE,<d>,TRY,<n>,<score>,<peak>   effort n scored (rest, then GO for the next)
//   BASE,<d>,RESULT,<best>   done: the best score is the baseline
//   IDLE,BASE_TIMEOUT        no effort for a minute
char baseDirChar() { return baseSign > 0 ? 'E' : 'I'; }

void baseFinish() {
  send(String("BASE,") + baseDirChar() + ",RESULT," + String(baseBest, 1) + "\n");
  mode = M_IDLE; dirE = dirI = false; baseValveOpen = false;
  applyValves();
}

void baseEndEffort(bool tooLong, uint32_t now) {
  uint32_t held = (baseBelow ? baseBelow : now) - baseSince;
  char d = baseDirChar();
  if (tooLong) { baseValveOpen = true; applyValves(); }   // let the air go
  if (held < BASE_WINDOW_MS) {                           // too short to score
    send(String("BASE,") + d + ",SHORT," + String(baseEffortPeak, 1) + "\n");
    baseState = B_GO; baseSince = now;
    return;
  }
  baseTry++;
  baseBest = max(baseBest, baseEffortBest);
  send(String("BASE,") + d + ",TRY," + String(baseTry) + "," + String(baseEffortBest, 1) +
       "," + String(baseEffortPeak, 1) + "\n");
  if (baseTry >= BASE_EFFORTS) { baseFinish(); return; }
  baseState = B_REST; baseSince = now;
}

void baseSample() {
  uint32_t now = millis();
  float p = pressure * baseSign;           // + = the direction being tested
  switch (baseState) {
    case B_PREP:                           // wait for the valve to shut and settle
      if (sMEP.cur == sMEP.target && sMIP.cur == sMIP.target && now >= settleUntil) {
        baseState = B_GO; baseSince = now;
        send(String("BASE,") + baseDirChar() + ",GO," + String(baseTry + 1) + "," + String(BASE_EFFORTS) + "\n");
      }
      break;
    case B_GO:
      if (p >= BREATH_START) {
        baseState = B_EFFORT; baseSince = now; baseBelow = 0;
        baseWinN = baseWinI = 0; baseWinSum = 0; baseEffortBest = 0; baseEffortPeak = 0;
      } else if (now - baseSince > BASE_TIMEOUT_MS) {
        openAll("BASE_TIMEOUT");
      }
      break;
    case B_EFFORT: {
      if (baseWinN == BASE_WIN_SAMPLES) baseWinSum -= baseWin[baseWinI]; else baseWinN++;
      baseWin[baseWinI] = p; baseWinSum += p;
      baseWinI = (baseWinI + 1) % BASE_WIN_SAMPLES;
      baseEffortPeak = max(baseEffortPeak, p);
      if (now - baseSince >= BASE_WINDOW_MS)                 // held a full second so far
        baseEffortBest = max(baseEffortBest, baseWinSum / baseWinN);
      if (p < BREATH_END) { if (!baseBelow) baseBelow = now; }
      else baseBelow = 0;
      bool tooLong = now - baseSince >= BASE_MAX_HOLD_MS;
      if ((baseBelow && now - baseBelow >= BREATH_END_MS) || tooLong) baseEndEffort(tooLong, now);
      break;
    }
    case B_REST:
      if (now - baseSince >= BASE_REST_MS) {
        baseState = B_PREP;
        baseValveOpen = false; applyValves();   // shut again if it opened
      }
      break;
  }
}

void calTick() {
  if (mode == M_CAL && millis() - calLastBreath > CAL_TIMEOUT_MS) {
    send("CAL,TIMEOUT\n");
    openAll("CAL_TIMEOUT");
  }
}

// ============================================================================
// breath handler
// ============================================================================
void onBreath(int sign, float peak) {
  char d = sign > 0 ? 'E' : 'I';
  if (mode == M_CAL) { calOnBreath(sign, peak); return; }
  if (mode == M_TRAIN && ((d == 'E' && dirE) || (d == 'I' && dirI))) {
    float t = TARGET[d == 'E' ? levelE : levelI];
    send(String("BR,") + d + "," + String(peak, 1) + "," + String(t, 0) + "," +
         (peak >= t ? "HIT" : "MISS") + "\n");
  }
}

// ============================================================================
// D-pad -> app:  BTN,UP,1 when pressed, BTN,UP,0 when released
// ============================================================================
struct DpadKey { int pin; const char *name; uint8_t hist; bool down; };
DpadKey buttons[] = {
  { PIN_BTN_UP, "UP", 0, false },     { PIN_BTN_DOWN, "DOWN", 0, false },
  { PIN_BTN_LEFT, "LEFT", 0, false }, { PIN_BTN_RIGHT, "RIGHT", 0, false },
};
const int N_BUTTONS = sizeof(buttons) / sizeof(buttons[0]);

void buttonsSetup() {
  for (int i = 0; i < N_BUTTONS; i++) pinMode(buttons[i].pin, INPUT_PULLUP);
}

void buttonsTick() {
  static uint32_t last = 0;
  if (millis() - last < BTN_SAMPLE_MS) return;
  last = millis();
  for (int i = 0; i < N_BUTTONS; i++) {
    DpadKey &b = buttons[i];
    b.hist = (uint8_t)((b.hist << 1) | (digitalRead(b.pin) == LOW ? 1 : 0));
    bool now = b.down;
    if ((b.hist & 7) == 7) now = true;
    else if ((b.hist & 7) == 0) now = false;
    if (now != b.down) {
      b.down = now;
      send(String("BTN,") + b.name + "," + (now ? "1" : "0") + "\n");
    }
  }
}

String buttonMask() {                         // BTNS,<UP><DOWN><LEFT><RIGHT> as 0/1, e.g. BTNS,1000
  String m = "BTNS,";
  for (int i = 0; i < N_BUTTONS; i++) m += buttons[i].down ? '1' : '0';
  return m + "\n";
}

// ============================================================================
// commands from the app
// ============================================================================
int nearestLevel(float v) {
  int best = 0;
  for (int i = 1; i < N_LEVELS; i++)
    if (fabsf(TARGET[i] - v) < fabsf(TARGET[best] - v)) best = i;
  return best;
}

bool parseDir(const String &s, bool &e, bool &i) {
  e = (s == "E" || s == "B"); i = (s == "I" || s == "B");
  return e || i;
}

void sendTarget(char d) {
  int l = d == 'E' ? levelE : levelI;
  send(String("TGT,") + d + "," + String(TARGET[l], 0) + "," +
       String(d == 'E' ? MEP_ANGLE[l] : MIP_ANGLE[l]) + "\n");
}

// src: 'A' = app (BLE), 'D' = display (ESP-NOW), 'S' = Serial Monitor
void runCommand(String c, char src) {
  c.trim(); c.toUpperCase();
  if (!c.length()) return;
  int p1 = c.indexOf(','), p2 = p1 < 0 ? -1 : c.indexOf(',', p1 + 1);
  String cmd = p1 < 0 ? c : c.substring(0, p1);
  String a1  = p1 < 0 ? "" : (p2 < 0 ? c.substring(p1 + 1) : c.substring(p1 + 1, p2));
  String a2  = p2 < 0 ? "" : c.substring(p2 + 1);
  bool e, i;

  // display link housekeeping (any packet from the display already counts as a keep-alive)
  if (cmd == "PING") return;
  if (cmd == "MAC") {                                   // Serial Monitor helper
    uint8_t m[6];
    esp_wifi_get_mac(WIFI_IF_STA, m);
    printMac("My MAC:", m);
    printMac("DISPLAY_MAC:", DISPLAY_MAC);
    Serial.println(dispAlive ? "Display link: up" : "Display link: down");
    return;
  }
  if (cmd == "HELLO") {                                 // display (re)starting: tell it where we are
    sendTo(TO_DISP, "READY," FW_VERSION "\n");
    sendStatus(TO_DISP);
    return;
  }
  // a finished BreathYaw level, from the display: GAME,<level>,<score>,<seconds>,<peak>,<jumps>
  if (cmd == "GAME") { sendTo(TO_SERIAL | TO_APP, c + "\n"); return; }

  if (cmd == "?" || cmd == "STATUS") { sendStatus(TO_ALL); return; }
  if (cmd == "BTNS") { send(buttonMask()); return; }   // which D-pad keys are held right now
  if (cmd == "STOP" || cmd == "IDLE") { openAll("STOP"); return; }
  if (cmd == "TARE") {
    if (mode != M_IDLE) { send("ERR,TARE_ONLY_IN_IDLE\n"); return; }
    tare(); return;
  }
  if (cmd == "LIVE") { liveOn = (a1 == "ON" || a1 == "1"); send(String("LIVE,") + (liveOn ? "ON" : "OFF") + "\n"); return; }

  if (cmd == "BASE") {                                  // BASE,E | BASE,I: one-breath baseline
    if (!sensorOK) { send("ERR,SENSOR\n"); return; }
    if (a1 != "E" && a1 != "I") { send("ERR,DIR\n"); return; }
    mode = M_BASE; dirE = a1 == "E"; dirI = !dirE;
    baseSign = dirE ? 1 : -1;
    baseTry = 0; baseBest = 0; baseValveOpen = false;
    baseState = B_PREP; baseSince = millis();
    owner = src;
    applyValves();
    send("BASE," + a1 + ",PREP\n");
    return;
  }

  if (cmd == "CAL") {                                   // CAL,E | CAL,I | CAL,B
    if (!sensorOK) { send("ERR,SENSOR\n"); return; }
    if (!parseDir(a1, e, i)) { send("ERR,DIR\n"); return; }
    calN = 0;
    if (e) calDirs[calN++] = 'E';
    if (i) calDirs[calN++] = 'I';
    calIdx = 0; mode = M_CAL; dirE = e; dirI = i;
    owner = src;
    calStartDir();
    return;
  }

  if (cmd == "TRAIN") {                                 // TRAIN,E | TRAIN,I | TRAIN,B  [,cmH2O]
    if (!sensorOK) { send("ERR,SENSOR\n"); return; }
    if (!parseDir(a1, e, i)) { send("ERR,DIR\n"); return; }
    if (a2.length()) {                                  // the display passes the game level's target
      int l = nearestLevel(a2.toFloat());
      if (e) levelE = l;
      if (i) levelI = l;
    }
    mode = M_TRAIN; dirE = e; dirI = i;
    owner = src;
    applyValves();
    send("TRAIN," + dirName() + "\n");
    if (dirE) sendTarget('E');
    if (dirI) sendTarget('I');
    return;
  }

  if (cmd == "SET" || cmd == "UP" || cmd == "DOWN") {   // SET,E,35  UP,I  DOWN,B
    if (!parseDir(a1, e, i)) { send("ERR,DIR\n"); return; }
    int delta = cmd == "UP" ? 1 : cmd == "DOWN" ? -1 : 0;
    if (cmd == "SET" && !a2.length()) { send("ERR,VALUE\n"); return; }
    if (e) levelE = constrain(delta ? levelE + delta : nearestLevel(a2.toFloat()), 0, N_LEVELS - 1);
    if (i) levelI = constrain(delta ? levelI + delta : nearestLevel(a2.toFloat()), 0, N_LEVELS - 1);
    if (mode == M_CAL) { send("ERR,BUSY_CAL\n"); return; }
    applyValves();
    if (e) sendTarget('E');
    if (i) sendTarget('I');
    return;
  }
  send("ERR,UNKNOWN," + cmd + "\n");
}

// ============================================================================
// BLE
// ============================================================================
class ServerCB : public BLEServerCallbacks {
  void onConnect(BLEServer *s) override { connected = true; }
  void onDisconnect(BLEServer *s) override { connected = false; }
};

class RxCB : public BLECharacteristicCallbacks {
  void onWrite(BLECharacteristic *ch) override {
    rxBuf += ch->getValue();
    int nl;
    // a command ends with a newline; a write without one is also taken as a command
    while ((nl = rxBuf.indexOf('\n')) >= 0 || (rxBuf.length() && rxBuf.indexOf('\n') < 0)) {
      String line = nl >= 0 ? rxBuf.substring(0, nl) : rxBuf;
      rxBuf = nl >= 0 ? rxBuf.substring(nl + 1) : "";
      enqueueCmd('A', line.c_str(), line.length());
      if (nl < 0) break;
    }
  }
};

// ============================================================================
// ESP-NOW (display unit)
// ============================================================================
// Runs in the Wi-Fi task: only packets from DISPLAY_MAC count. Each packet holds one or
// more newline-separated commands (a last line without a newline counts too).
void onNowRecv(const esp_now_recv_info_t *info, const uint8_t *data, int len) {
  if (memcmp(info->src_addr, DISPLAY_MAC, 6) != 0) return;
  lastDispRx = millis();
  dispSeen = true;
  const char *p = (const char *)data;
  int start = 0;
  for (int k = 0; k <= len; k++) {
    if (k == len || p[k] == '\n') {
      if (k > start) enqueueCmd('D', p + start, k - start);
      start = k + 1;
    }
  }
}

void nowSetup() {
  WiFi.mode(WIFI_STA);                     // ESP-NOW only: never joins a network
  WiFi.disconnect();
  esp_wifi_set_channel(NOW_CHANNEL, WIFI_SECOND_CHAN_NONE);
  uint8_t mine[6];
  esp_wifi_get_mac(WIFI_IF_STA, mine);
  printMac("My MAC (put this in the display's config.h, CORE_MAC):", mine);

  static const uint8_t zero[6] = { 0 };
  if (memcmp(DISPLAY_MAC, zero, 6) == 0) {
    Serial.println("DISPLAY_MAC not set: display link off");
    return;
  }
  if (esp_now_init() != ESP_OK) { Serial.println("ESP-NOW init failed: display link off"); return; }
  esp_now_register_recv_cb(onNowRecv);
  esp_now_peer_info_t peer = {};
  memcpy(peer.peer_addr, DISPLAY_MAC, 6);
  peer.channel = 0;                        // the current channel (NOW_CHANNEL)
  peer.ifidx = WIFI_IF_STA;
  peer.encrypt = false;
  if (esp_now_add_peer(&peer) != ESP_OK) { Serial.println("ESP-NOW add peer failed: display link off"); return; }
  nowReady = true;
  printMac("Display link: waiting for", DISPLAY_MAC);
}

void bleSetup() {
  BLEDevice::init(DEVICE_NAME);
  BLEServer *server = BLEDevice::createServer();
  server->setCallbacks(new ServerCB());
  BLEService *svc = server->createService(NUS_SERVICE);
  txChar = svc->createCharacteristic(NUS_TX, BLECharacteristic::PROPERTY_NOTIFY);
  txChar->addDescriptor(new BLE2902());
  BLECharacteristic *rx = svc->createCharacteristic(
      NUS_RX, BLECharacteristic::PROPERTY_WRITE | BLECharacteristic::PROPERTY_WRITE_NR);
  rx->setCallbacks(new RxCB());
  svc->start();
  BLEAdvertising *adv = BLEDevice::getAdvertising();
  adv->addServiceUUID(NUS_SERVICE);
  adv->setScanResponse(true);
  BLEDevice::startAdvertising();
}

// ============================================================================
// setup / loop
// ============================================================================
void setup() {
  Serial.begin(115200);
  cmdQueue = xQueueCreate(CMDQ, sizeof(CmdItem));
  analogSetPinAttenuation(PIN_VBAT_ADC, ADC_11db);

  // valves to fully open before the servos get power
  ledcAttach(PIN_SERVO_MEP, PWM_FREQ, PWM_BITS);
  ledcAttach(PIN_SERVO_MIP, PWM_FREQ, PWM_BITS);
  servoWrite(PIN_SERVO_MEP, MEP_OPEN_DEG);
  servoWrite(PIN_SERVO_MIP, MIP_OPEN_DEG);
  pinMode(PIN_BOOST_EN, OUTPUT);
  digitalWrite(PIN_BOOST_EN, HIGH);          // servo supply on

  buttonsSetup();

  Wire.begin(PIN_SDA, PIN_SCL);
  Wire.setClock(400000);
  delay(50);
  tare();                                    // keep the mouthpiece open at power-up

  bleSetup();
  nowSetup();                                // BLE and Wi-Fi share the C6 radio (coexistence)
  Serial.println("ExerAir core " FW_VERSION " ready");
}

void loop() {
  CmdItem it;
  while (xQueueReceive(cmdQueue, &it, 0) == pdTRUE)   // commands from the app and the display
    runCommand(String(it.line), it.src);

  // Serial Monitor: type a command (CAL,I  TRAIN,E,35  STOP ...) or MAC to print both MACs
  static String serBuf;
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == '\n' || ch == '\r') {
      if (serBuf.length()) runCommand(serBuf, 'S');
      serBuf = "";
    } else if (serBuf.length() < 63) serBuf += ch;
  }

  // ---- display link: alive while it keeps talking (it sends PING every 400 ms)
  uint32_t lastRx = lastDispRx;              // read before millis(): the Wi-Fi task may update it
  bool alive = nowReady && dispSeen && millis() - lastRx < NOW_TIMEOUT_MS;
  if (alive && !dispAlive) {
    dispAlive = true;
    sendTo(TO_DISP, "READY," FW_VERSION "\n");
    sendStatus(TO_DISP);
    sendTo(TO_SERIAL | TO_APP, "LINK,DISPLAY,ON\n");
  } else if (!alive && dispAlive) {
    dispAlive = false;
    sendTo(TO_SERIAL | TO_APP, "LINK,DISPLAY,OFF\n");
    if (mode != M_IDLE && owner == 'D') openAll("DISPLAY_LOST");   // its session: valves open
  }
  if (mode == M_IDLE) owner = 0;
  if (dispAlive && millis() - lastStream >= NOW_STREAM_MS) {
    lastStream = millis();
    sendTo(TO_DISP, "P," + String(pressure, 1) + "\n");
  }
  if (dispAlive && millis() - lastDispStatus >= NOW_STATUS_MS) {
    lastDispStatus = millis();
    sendStatus(TO_DISP);
  }

  sensorTick();
  buttonsTick();
  breathTick();
  calTick();
  servoTick(sMEP);
  servoTick(sMIP);

  if (liveOn && connected && millis() - lastLive >= LIVE_PERIOD_MS) {
    lastLive = millis();
    sendTo(TO_SERIAL | TO_APP, "P," + String(pressure, 1) + "\n");   // the display has its own stream
  }

  if (connected && !wasConnected) {
    sendTo(TO_SERIAL | TO_APP, "READY," FW_VERSION "\n");
    sendStatus(TO_SERIAL | TO_APP);
  }
  if (!connected && wasConnected) {          // lost link: valves open (F14) if the app started it
    liveOn = false;
    if (mode != M_IDLE && owner == 'A') openAll("DISCONNECTED");
    delay(300);
    BLEDevice::startAdvertising();
  }
  wasConnected = connected;
}