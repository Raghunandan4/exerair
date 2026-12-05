// App state, input and navigation. Nothing here is stored: stats last until the unit powers off.
#pragma once
#include <ctype.h>
#include "gfx.h"

// ---------------- easing ----------------
inline float clamp01(float t) { return t < 0 ? 0 : (t > 1 ? 1 : t); }
inline float easeOutCubic(float t) { t = clamp01(t); float u = 1 - t; return 1 - u * u * u; }
inline float easeInOut(float t) { t = clamp01(t); return t < 0.5f ? 4 * t * t * t : 1 - powf(-2 * t + 2, 3) / 2; }
inline float easeIn(float t) { t = clamp01(t); return t * t * t; }
inline float easeOutBack(float t) {
  t = clamp01(t);
  const float c1 = 1.70158f, c3 = c1 + 1;
  return 1 + c3 * powf(t - 1, 3) + c1 * powf(t - 1, 2);
}
inline float bounceOut(float t) {
  t = clamp01(t);
  const float n1 = 7.5625f, d1 = 2.75f;
  if (t < 1 / d1) return n1 * t * t;
  if (t < 2 / d1) { t -= 1.5f / d1; return n1 * t * t + 0.75f; }
  if (t < 2.5f / d1) { t -= 2.25f / d1; return n1 * t * t + 0.9375f; }
  t -= 2.625f / d1;
  return n1 * t * t + 0.984375f;
}

// A value that animates from `from` to `to` over `dur` ms
struct Tween {
  float from = 0, to = 0;
  uint32_t start = 0, dur = 0;
  uint8_t ease = 0;   // 0 linear, 1 ease-out, 2 ease-in, 3 ease-in-out, 4 back-out
  void set(float v) { from = to = v; dur = 0; }
  void go(float target, uint32_t ms, uint8_t e, uint32_t now) {
    from = value(now); to = target; start = now; dur = ms; ease = e;
  }
  float value(uint32_t now) const {
    if (dur == 0 || now >= start + dur) return to;
    float t = (float)(now - start) / dur;
    switch (ease) {
      case 1: t = easeOutCubic(t); break;
      case 2: t = easeIn(t); break;
      case 3: t = easeInOut(t); break;
      case 4: t = easeOutBack(t); break;
      default: break;
    }
    return from + (to - from) * t;
  }
  bool moving(uint32_t now) const { return dur && now < start + dur; }
};

// ---------------- input ----------------
enum Key : uint8_t { K_NONE, K_UP, K_DOWN, K_LEFT, K_RIGHT, K_A, K_B, K_X, K_Y };

// Buttons are sampled every 4 ms in their own task, so presses are not missed while a frame is
// being sent to the screen. `down` is the debounced state, `latch` marks a new press.
struct Btn { uint8_t pin; Key key; uint8_t hist; volatile bool down; volatile bool latch; };
static Btn g_btns[] = {
  {BTN_UP_PIN, K_UP, 0, false, false},     {BTN_DOWN_PIN, K_DOWN, 0, false, false},
  {BTN_LEFT_PIN, K_LEFT, 0, false, false}, {BTN_RIGHT_PIN, K_RIGHT, 0, false, false},
  {BTN_A_PIN, K_A, 0, false, false},       {BTN_B_PIN, K_B, 0, false, false},
  {BTN_X_PIN, K_X, 0, false, false},       {BTN_Y_PIN, K_Y, 0, false, false},
};
inline bool btnDown(Key k) {
  for (auto& b : g_btns) if (b.key == k) return b.down;
  return false;
}
static void buttonTask(void*) {
  for (;;) {
    for (auto& b : g_btns) {
      b.hist = (uint8_t)((b.hist << 1) | (digitalRead(b.pin) == LOW ? 1 : 0));
      if ((b.hist & 7) == 7 && !b.down) { b.down = true; b.latch = true; }
      else if ((b.hist & 7) == 0) b.down = false;
    }
    vTaskDelay(pdMS_TO_TICKS(4));
  }
}
static Key g_keyQ[8];
static uint8_t g_keyHead = 0, g_keyTail = 0;

inline void pushKey(Key k) {
  uint8_t n = (g_keyTail + 1) & 7;
  if (n != g_keyHead) { g_keyQ[g_keyTail] = k; g_keyTail = n; }
}
inline Key popKey() {
  if (g_keyHead == g_keyTail) return K_NONE;
  Key k = g_keyQ[g_keyHead];
  g_keyHead = (g_keyHead + 1) & 7;
  return k;
}

// ---- touch: a tap is reported once when the finger goes down ----
static bool g_touchDown = false;
static uint8_t g_touchUpCount = 0;
static uint32_t g_touchPollT = 0;
static bool g_tap = false;
static bool g_recalibrate = false;
static bool g_printMac = false;   // Serial Monitor "m": print this unit's and the core's MAC
static int g_tapX = 0, g_tapY = 0;

inline bool inR(int x, int y, int rx, int ry, int rw, int rh) {
  return x >= rx && x < rx + rw && y >= ry && y < ry + rh;
}

inline void touchPoll(uint32_t now) {
#if USE_TOUCH
  if (now - g_touchPollT < 20) return;
  g_touchPollT = now;
  uint16_t x, y;
  bool down = tft.getTouch(&x, &y) > 0;
  if (down) {
    g_touchUpCount = 0;
    if (!g_touchDown) { g_tap = true; g_tapX = x; g_tapY = y; }
    g_touchDown = true;
  } else if (g_touchDown && ++g_touchUpCount >= 3) {   // 60 ms of no touch = released
    g_touchDown = false;
  }
#endif
}

inline void inputBegin() {
#if USE_GPIO_BUTTONS
  for (auto& b : g_btns) pinMode(b.pin, INPUT_PULLUP);
  xTaskCreatePinnedToCore(buttonTask, "buttons", 2048, nullptr, 3, nullptr, 0);
#endif
}

// Serial Monitor keys (type and press Send): w a s d = D-pad, e = A, q = B, x = X, y = Y,
// c = redo touch calibration, m = print the MAC addresses for the core link
inline void inputPoll(uint32_t now) {
  while (Serial.available()) {
    int c = tolower(Serial.read());
    switch (c) {
      case 'w': pushKey(K_UP); break;
      case 's': pushKey(K_DOWN); break;
      case 'a': pushKey(K_LEFT); break;
      case 'd': pushKey(K_RIGHT); break;
      case 'e': pushKey(K_A); break;
      case 'q': pushKey(K_B); break;
      case 'x': pushKey(K_X); break;
      case 'y': pushKey(K_Y); break;
      case 'c': g_recalibrate = true; break;
      case 'm': g_printMac = true; break;
      default: break;
    }
  }
  touchPoll(now);
#if USE_GPIO_BUTTONS
  for (auto& b : g_btns)
    if (b.latch) { b.latch = false; pushKey(b.key); }
#endif
}

// ---------------- state for this power-on ----------------
struct ModeStats {
  int reps = 0;          // reps today (since power-on)
  int best = 0;          // best cmH2O since power-on
  bool hasLast = false;
  int lastReps = 0, lastPeak = 0;
};

struct AppState {
  Band band = BAND_ADULT;
  bool dark = true;
  int brightness = 100;   // %
  uint8_t mode = 0;       // 0 = inhale (MIP), 1 = exhale (MEP)
  ModeStats st[2];
  // Baseline page reading per mode (index = mode: 0 MIP, 1 MEP), cmH2O. -1 = not taken: the game starts at 5.
  int baseline[2] = {-1, -1};
  bool linkConnected = false;
  int linkAttempts = 0;
} app;

inline const Profile& P() { return PROFILES[app.band][app.dark ? 1 : 0]; }
// the reading BreathYaw's level 1 is worked out from (BASELINE_START_PERCENT of the baseline)
inline int gameBaseline(uint8_t mode) {
  return app.baseline[mode] < 0 ? -1 : app.baseline[mode] * BASELINE_START_PERCENT / 100;
}
inline bool isMip() { return app.mode == 0; }
inline uint16_t arcadeAccent() { return isMip() ? MIP_ARCADE : MEP_ARCADE; }
inline const char* modeWord() { return isMip() ? "INHALE" : "EXHALE"; }
inline const char* modeShort() { return isMip() ? "MIP" : "MEP"; }

// Hooks for the game (BreathYaw), kept in RAM only.
// recordRep: every full jump, live, so the dashboard's reps and best follow along while playing.
inline void recordRep(uint8_t mode, int cmH2O) {
  ModeStats& m = app.st[mode];
  m.reps++;
  if (cmH2O > m.best) m.best = cmH2O;
}
// recordLastSession: when a level ends, for the "last session" highlights on the intro screen.
// The reps were already counted by recordRep.
inline void recordLastSession(uint8_t mode, int reps, int peakCmH2O) {
  if (reps <= 0) return;
  ModeStats& m = app.st[mode];
  m.hasLast = true;
  m.lastReps = reps;
  m.lastPeak = peakCmH2O;
}

// ---------------- backlight + battery ----------------
inline void backlightSet(int pct) {
  int duty = pct * 255 / 100;
#if BL_ACTIVE_LOW
  duty = 255 - duty;
#endif
#if defined(ESP_ARDUINO_VERSION_MAJOR) && ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcWrite(TFT_BL, duty);
#else
  ledcWrite(0, duty);
#endif
}
inline void backlightBegin() {
#if defined(ESP_ARDUINO_VERSION_MAJOR) && ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcAttach(TFT_BL, 5000, 8);
#else
  ledcSetup(0, 5000, 8);
  ledcAttachPin(TFT_BL, 0);
#endif
  backlightSet(0);
}

// Resting LiFePO4 cell voltage -> charge. The curve is flat between 20% and 90%, so the value is
// a guide, and it reads high while charging or right after.
inline int lifepo4Percent(int mv) {
  static const int16_t mvT[] = {2500, 3000, 3200, 3220, 3250, 3260, 3270, 3300, 3320, 3350, 3400};
  static const int8_t pctT[] = {   0,   10,   20,   30,   40,   50,   60,   70,   80,   90,  100};
  const int n = sizeof mvT / sizeof mvT[0];
  if (mv <= mvT[0]) return 0;
  for (int i = 1; i < n; i++)
    if (mv < mvT[i]) return pctT[i - 1] + (pctT[i] - pctT[i - 1]) * (mv - mvT[i - 1]) / (mvT[i] - mvT[i - 1]);
  return 100;
}

// Battery charge in 5% steps, or -1 with no reading (HAS_BATTERY_SENSE 0, or the switch is off and
// the unit runs on USB). Rev E: the switched battery goes through the R4/R5 divider onto GPIO1.
// Sampled every 250 ms into a slow average (about 12 s). The shown value is only worked out again
// when that average moves 15 mV, so ADC noise on the flat LiFePO4 curve doesn't redraw the dashboard.
inline int batteryPercent() {
#if HAS_BATTERY_SENSE
  static uint32_t lastSample = 0;
  static float avgMv = -1, shownMv = -1000;
  static int shown = -1;
  uint32_t now = millis();
  if (avgMv < 0 || now - lastSample >= 250) {
    lastSample = now;
    float mv = analogReadMilliVolts(BATTERY_ADC_PIN) * BATTERY_DIVIDER;
    avgMv = avgMv < 0 ? mv : avgMv + (mv - avgMv) * 0.02f;
    if (mv < 1000) avgMv = mv;   // switched off: drop straight away
  }
  if (avgMv < 2000) {   // nothing on the battery line
    shown = -1;
    shownMv = -1000;
    return -1;
  }
  if (fabsf(avgMv - shownMv) >= 15) {
    shownMv = avgMv;
    shown = (lifepo4Percent((int)avgMv) + 2) / 5 * 5;
  }
  return shown;
#else
  return -1;
#endif
}

// ---------------- screens + navigation ----------------
struct Screen {
  virtual void enter(uint32_t now) {}
  virtual void onKey(Key k, uint32_t now) {}
  virtual void onTap(int x, int y, uint32_t now) {}
  // true = runs its own frame pacing and drawing (the game): no 30 fps cap, no canvas push
  virtual bool realtime() const { return false; }
  // return true when something changed and the screen must be drawn
  virtual bool update(uint32_t now) { return false; }
  virtual void draw(uint32_t now) = 0;
};

enum ScreenId : uint8_t { S_SPLASH, S_HOME, S_SETTINGS, S_CONNECT, S_INTRO, S_GAME, S_BASELINE, S_COUNT };
static Screen* g_screens[S_COUNT];
static Screen* g_cur = nullptr;
static int g_next = -1;

inline void go(ScreenId id) { g_next = id; }

// ---------------- shared drawing ----------------
inline void arcadeBg() { vgradient(0, 0, SW, SH, A_BG_TOP, A_BG_BOT); }
inline void profileBg() { vgradient(0, 0, SW, SH, P().bgTop, P().bgBot); }
inline uint16_t profileBgAt(int y) { return mix565(P().bgTop, P().bgBot, (float)y / SH); }
inline uint16_t focusColor() { return app.dark || app.band == BAND_CHILD ? GOLD : MAROON; }
