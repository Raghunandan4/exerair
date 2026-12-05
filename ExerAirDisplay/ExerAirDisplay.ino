// ExerAir display unit firmware - on-device UI ported from the ExerAir mobile app (Flet)
//
// Board: ESP32-S3-DevKitC-1 N16R8 (Tools: ESP32S3 Dev Module, Flash 16MB, PSRAM "OPI PSRAM",
//        USB CDC On Boot "Enabled") on the display main board rev E. Pins: config.h.
// Library: LovyanGFX (Library Manager, by lovyan03)
//
// Screens: dashboard -> inhale / exhale training (connect core -> loading intro -> BreathYaw),
//          baseline (one-breath MIP / MEP test on the core) and display settings.
//          BreathYaw's game core is in src/breathyaw.
// Not on the display: accounts, History, Consult a clinic. Nothing is stored; stats reset at power-off.
//
// Controls (dashboard): tap the screen, or D-pad = move, A = select, B = back.
//                       Confirmation pop-ups: Y = yes, X = cancel.
// Core link:            ESP-NOW to the core's ESP32-C6, paired by MAC address (config.h: CORE_MAC;
//                       the core needs this unit's MAC in its DISPLAY_MAC). Protocol: core_link.h.
// Controls (Baseline):  pick Breathe in (MIP) or Breathe out (MEP) with the D-pad + A (or tap).
//                       With the core linked it runs a one-breath baseline (BASE,I / BASE,E): the
//                       valve shuts (leak hole only), 3 maximal efforts held over a second each,
//                       each scored by the pressure held for a full second; the best is the
//                       reading. B stops it. Result: A = test again, B = back.
//                       No core: demo readings, DOWN 5-35, LEFT 36-75, RIGHT 76-150, UP 151-160
//                       (random in each band).
//                       BreathYaw's level 1 target is the next step up the ladder
//                       5 15 35 55 75 90 120 150 175 190 above the reading (BASELINE_START_PERCENT
//                       of it, config.h; 5 if no baseline was taken).
//                       The next level's target is the step above the lowest reading that beat
//                       the target in the level just cleared. Every full jump adds a rep and its
//                       reading to the dashboard (MIP for inhale training, MEP for exhale).
//                       The core's valve follows the level: TRAIN,<I|E>,<target> when the game
//                       starts, SET on each new level, STOP when you leave the game.
// Controls (BreathYaw): title: A = start, B = back to the dashboard.
//                       Playing: A = jump (stands in for a breath), UP = small hop (too small to
//                       clear anything), LEFT / RIGHT = move, B = pause.
//                       Pause menu: UP / DOWN = move, A = select (Continue / New game / Exit),
//                       B = continue. Other prompts (try again, next level, skip rest): A.
//                       On screen: II (pause) under the score.
// No buttons wired yet? Open Serial Monitor (115200) and send: w a s d (D-pad), e (A), q (B),
// y (Y), x (X). m prints this unit's MAC and the core link state.
// Touch calibration runs on first boot and is kept in flash. To redo it, hold a finger on the
// screen while the unit powers on, or send "c" in Serial Monitor.

#include <Preferences.h>
#include "config.h"
#include "gfx.h"
#include "app.h"
#include "core_link.h"
#include "screens_home.h"
#include "screens_arcade.h"
#include "screen_breathyaw.h"

static SplashScreen s_splash;
static HomeScreen s_home;
static SettingsScreen s_settings;
static BaselineScreen s_baseline;
static ConnectScreen s_connect;
static IntroScreen s_intro;
static BreathYawScreen s_game;

static uint32_t g_lastFrame = 0;

// ---- touch calibration (4 corner taps, saved in flash so it is only done once) ----
static void calibrateTouch() {
#if USE_TOUCH
  uint16_t cal[8];
  tft.fillScreen(TFT_BLACK);
  tft.setTextColor(TFT_WHITE);
  tft.setTextDatum(textdatum_t::middle_center);
  tft.setFont(&fonts::FreeSansBold9pt7b);
  tft.drawString("Touch calibration", SW / 2, SH / 2 - 14);
  tft.setFont(&fonts::Font2);
  tft.drawString("Tap each corner marker as it appears", SW / 2, SH / 2 + 12);
  tft.calibrateTouch(cal, TFT_WHITE, TFT_BLACK, 20);
  tft.setTouchCalibrate(cal);
  Preferences prefs;
  prefs.begin("exerair", false);
  prefs.putBytes("tcal", cal, sizeof cal);
  prefs.end();
  tft.setTextDatum(textdatum_t::top_left);
  Serial.println("Touch calibrated and saved");
#endif
}

static void touchBegin() {
#if USE_TOUCH
  uint16_t cal[8];
  Preferences prefs;
  prefs.begin("exerair", true);
  bool have = prefs.getBytes("tcal", cal, sizeof cal) == sizeof cal;
  prefs.end();
  if (have) {
    tft.setTouchCalibrate(cal);
    uint16_t x, y;
    if (tft.getTouch(&x, &y)) have = false;   // finger held at power-on: calibrate again
  }
  if (!have) calibrateTouch();
#endif
}

void setup() {
  Serial.begin(115200);
  delay(300);
  Serial.println("\nExerAir display unit");

#if RGB_LED_OFF
  // the dev board's RGB LED: GPIO48 on most boards, GPIO38 on DevKitC-1 v1.1. Send both "off"
  // before soundBegin() hands them to I2S (rev E: BCLK 48, LRCK 38); see config.h.
  {
    const uint8_t rgbPins[] = {48, 38};
    for (uint8_t pin : rgbPins) {
#if TOUCH_SEPARATE_BUS
      if (pin == TOUCH_MOSI || pin == TOUCH_MISO) continue;   // in use by touch: can't stay off anyway
#endif
#if defined(ESP_ARDUINO_VERSION_MAJOR) && ESP_ARDUINO_VERSION_MAJOR >= 3
      rgbLedWrite(pin, 0, 0, 0);
#else
      neopixelWrite(pin, 0, 0, 0);
#endif
    }
  }
#endif

#if !USE_TOUCH
  pinMode(TOUCH_CS, OUTPUT);
  digitalWrite(TOUCH_CS, HIGH);   // keep the XPT2046 off the bus
#endif
  backlightBegin();
  inputBegin();

  tft.init();
  tft.setRotation(TFT_ROTATION);
  tft.fillScreen(TFT_BLACK);

  canvas.setColorDepth(16);
  canvas.setPsram(true);
  if (!canvas.createSprite(SW, SH)) {
    Serial.println("ERROR: could not allocate the frame buffer. Is PSRAM set to OPI PSRAM?");
    backlightSet(100);
    tft.setTextColor(TFT_WHITE);
    tft.drawString("No PSRAM frame buffer", 10, 10);
    while (true) delay(1000);
  }
  detectSwap();
  backlightSet(app.brightness);
  touchBegin();
  linkBegin();
  soundBegin();

  g_screens[S_SPLASH] = &s_splash;
  g_screens[S_HOME] = &s_home;
  g_screens[S_SETTINGS] = &s_settings;
  g_screens[S_BASELINE] = &s_baseline;
  g_screens[S_CONNECT] = &s_connect;
  g_screens[S_INTRO] = &s_intro;
  g_screens[S_GAME] = &s_game;

  go(S_SPLASH);
  Serial.println("Keys over serial: w a s d = D-pad, e = A, q = B, y = Y, x = X, c = recalibrate touch, m = MAC / core link");
}

void loop() {
  uint32_t now = millis();
  linkService();
  inputPoll(now);

  if (g_next >= 0) {
    g_cur = g_screens[g_next];
    g_next = -1;
    g_cur->enter(now);
    markAll();
    g_cur->draw(now);
    flush();
    g_lastFrame = now;
    return;
  }
  if (!g_cur) return;

  if (g_recalibrate) {
    g_recalibrate = false;
    calibrateTouch();
    markAll();
  }
  bool rt = g_cur->realtime();
  // A = select and B = back everywhere; X and Y are only used by confirmation pop-ups
  for (Key k = popKey(); k != K_NONE; k = popKey()) {
    g_cur->onKey(k, now);
    if (g_next >= 0) return;
  }
  if (g_tap) {
    g_tap = false;
    g_cur->onTap(g_tapX, g_tapY, now);
    if (g_next >= 0) return;
  }

  if (rt) {   // the game paces and draws itself
    g_cur->update(now);
    return;
  }
  // ~30 fps cap; the panel's SPI speed is the real limit
  if (now - g_lastFrame < 33) return;
  g_lastFrame = now;
  bool changed = g_cur->update(now);
  if (g_next >= 0) return;
  if (changed || g_dirtyAll || g_dirtyN) {
    g_cur->draw(now);
    flush();
  }
}
