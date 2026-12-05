// BreathYaw running inside the dashboard UI (the game core lives in src/breathyaw).
//
// The game draws 240 x 160 and every pixel is doubled to fill the 480 x 320 screen.
// Only rows that changed since the last frame are sent to the panel.
// Buttons: A = start / jump / select, B = pause / back, UP = small hop, LEFT / RIGHT = move,
//          UP / DOWN = move in the pause menu. X and Y are not used in the game.
// Touch:   the on-screen II button pauses (and continues); a tap anywhere else = start / select.
// Leave the game: EXIT in the pause menu, or B on the title screen.
// Core (ESP-NOW): the game starts with TRAIN,<I|E>,<level target>, so the core closes that valve to
// the level's resistance; each new level sends SET,<I|E>,<target>; leaving sends STOP (valves open).
// If the core reboots or something else stops it mid-game, TRAIN is sent again once a second.
#pragma once
#include <ESP_I2S.h>
#include "app.h"
#include "core_link.h"
#include "src/breathyaw/game.h"
#include "src/breathyaw/audio.h"
#include "src/breathyaw/gfx.h"

static uint16_t by_frame[SCREEN_W * SCREEN_H];   // what the game just drew
static uint16_t by_shown[SCREEN_W * SCREEN_H];   // what is on the panel now
static uint16_t by_line[SCREEN_W * 2];
#if GAME_PUSH_INTERLACED
static uint8_t by_pending[SCREEN_H];
#endif

// ---------------- sound ----------------
static I2SClass g_i2s;
static void audioTask(void*) {
  static int16_t buf[256];
  for (;;) {
    audio_render(buf, 256);
    g_i2s.write((const uint8_t*)buf, sizeof(buf));   // blocks until the driver has room
  }
}
inline void soundBegin() {
  pinMode(AMP_ENABLE_PIN, OUTPUT);
  digitalWrite(AMP_ENABLE_PIN, LOW);
  audio_init();
  g_i2s.setPins(I2S_BCLK_PIN, I2S_LRCK_PIN, I2S_DIN_PIN);
  if (g_i2s.begin(I2S_MODE_STD, AUDIO_RATE, I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_MONO)) {
    xTaskCreatePinnedToCore(audioTask, "audio", 4096, nullptr, 5, nullptr, 0);
    digitalWrite(AMP_ENABLE_PIN, HIGH);
  } else {
    Serial.println("I2S start failed: running without sound");
  }
}

struct BreathYawScreen : Screen {
  uint32_t lastUs = 0, debtUs = 0, frameNo = 0, statMs = 0, statFrames = 0;
  bool forceFull = true;
  // Serial keys and taps arrive as single presses. Each one becomes a short press (90 ms) with a
  // gap after it, so "sss" moves three times instead of looking like one long press.
  // slots 1..8 = keys, slot 9 = the on-screen pause button, slot 10 = a tap anywhere else.
  // A tap only confirms (start / select); it never jumps, so touching the screen mid-level is safe.
  static const int PAUSE_SLOT = 9, TAP_SLOT = 10, SLOTS = 11;
  uint8_t queued[SLOTS] = {0};
  uint32_t pulseEnd[SLOTS] = {0}, gapEnd[SLOTS] = {0};
  // on-screen pause button, in game pixels (240 x 160); the panel shows it at 2x
  int paX = 0, paW = 0;
  static const int BTN_H = 13;
  int btnY = 14;   // under the score; bottom row while the pause menu is open
  bool showPause = false;
  // what the core was last told (-1 = nothing yet / link was down: send TRAIN again)
  int sentTarget = -1;
  uint32_t lastDrive = 0;

  bool realtime() const override { return true; }

  void enter(uint32_t now) override {
    game_init();
    game_set_labels("A", "B", "A");   // on-screen prompts: confirm, back / pause, jump
    game_set_breath_mode(isMip() ? 3 : 2);   // inhale training = breathe in only, exhale = out only
    game_set_baseline(gameBaseline(app.mode));   // level 1 = the tier above it (5 cmH2O without one)
    sentTarget = -1;                             // driveCore() sends TRAIN on the first update
    game_set_seed(esp_random());
    forceFull = true;
    frameNo = 0;
    lastUs = micros();
    debtUs = 0;
    statMs = now;
    statFrames = 0;
    memset(queued, 0, sizeof queued);
    memset(pulseEnd, 0, sizeof pulseEnd);
    memset(gapEnd, 0, sizeof gapEnd);
  }

  void onKey(Key k, uint32_t now) override {
    if (queued[k] < 20) queued[k]++;
  }
  void onTap(int x, int y, uint32_t now) override {
    const int m = 8;   // extra touch margin around the button, in screen pixels
    bool onPause = showPause && y >= 2 * btnY - m && y < 2 * (btnY + BTN_H) + m && x >= 2 * paX - m;
    int slot = onPause ? PAUSE_SLOT : TAP_SLOT;
    if (queued[slot] < 20) queued[slot]++;
  }

  // II (pause) in the top-right corner while playing; at the bottom while the pause menu is open
  void drawButtons() {
    GameDebug d;
    game_debug(&d);
    showPause = d.state == 2 || d.state == 3;
    if (!showPause) return;
    btnY = d.state == 3 ? SCREEN_H - BTN_H - 2 : 14;
    gfx_target(by_frame);
    const char* pa = "II";
    paW = gfx_text_width(pa) + 10;
    paX = SCREEN_W - 3 - paW;
    gfx_dim(paX, btnY, paW, BTN_H);
    gfx_dim(paX, btnY, paW, BTN_H);
    gfx_frame(paX, btnY, paW, BTN_H, RGB565(255, 216, 64));
    gfx_text(paX + 5, btnY + 3, pa, 0xFFFF);
  }

  void pumpPulses(uint32_t now) {
    for (int k = 1; k < SLOTS; k++) {
      if (pulseEnd[k] && now >= pulseEnd[k]) { pulseEnd[k] = 0; gapEnd[k] = now + 90; }
      if (!pulseEnd[k] && queued[k] && now >= gapEnd[k]) { queued[k]--; pulseEnd[k] = now + 90; }
    }
  }
  // GPIO buttons are read as held; pulses cover presses that arrived over serial or by touch
  bool held(Key k, uint32_t now) const { return btnDown(k) || pulseEnd[k] != 0; }

  void pushFrame() {
    tft.startWrite();
#if GAME_PUSH_INTERLACED
    int field = frameNo & 1;
    for (int y = 0; y < SCREEN_H; y++) {
      const uint16_t* row = by_frame + y * SCREEN_W;
      uint16_t* old = by_shown + y * SCREEN_W;
      if (forceFull || memcmp(row, old, SCREEN_W * 2) != 0) { by_pending[y] = 3; memcpy(old, row, SCREEN_W * 2); }
      uint8_t bit = (uint8_t)(1 << field);
      if (!(by_pending[y] & bit)) continue;
      by_pending[y] &= (uint8_t)~bit;
      expandRow(row);
      tft.setAddrWindow(0, 2 * y + field, SCREEN_W * 2, 1);
      tft.writePixels(by_line, SCREEN_W * 2, false);
    }
#else
    int y = 0;
    while (y < SCREEN_H) {
      while (y < SCREEN_H && !forceFull && memcmp(by_frame + y * SCREEN_W, by_shown + y * SCREEN_W, SCREEN_W * 2) == 0) y++;
      if (y >= SCREEN_H) break;
      int y0 = y;
      while (y < SCREEN_H && (forceFull || memcmp(by_frame + y * SCREEN_W, by_shown + y * SCREEN_W, SCREEN_W * 2) != 0)) y++;
      tft.setAddrWindow(0, 2 * y0, SCREEN_W * 2, 2 * (y - y0));
      for (int r = y0; r < y; r++) {
        expandRow(by_frame + r * SCREEN_W);
        tft.writePixels(by_line, SCREEN_W * 2, false);
        tft.writePixels(by_line, SCREEN_W * 2, false);
      }
      memcpy(by_shown + y0 * SCREEN_W, by_frame + y0 * SCREEN_W, (size_t)(y - y0) * SCREEN_W * 2);
    }
#endif
    tft.endWrite();
    forceFull = false;
    frameNo++;
  }

  // double every pixel and swap the bytes into the order the panel wants
  static void expandRow(const uint16_t* src) {
    for (int x = 0; x < SCREEN_W; x++) {
      uint16_t c = src[x];
      c = (uint16_t)((c >> 8) | (c << 8));
      by_line[2 * x] = c;
      by_line[2 * x + 1] = c;
    }
  }

  bool update(uint32_t now) override {
    uint32_t nowUs = micros();
    debtUs += nowUs - lastUs;
    lastUs = nowUs;
    const uint32_t tickUs = 1000000 / TICKS_PER_SEC;
    if (debtUs < tickUs) return false;
    if (debtUs > tickUs * 8) debtUs = tickUs * 8;   // never catch up more than 8 ticks

    pumpPulses(now);
    GameInput in;
    in.up = held(K_UP, now);         // small hop while playing, menu up
    in.down = held(K_DOWN, now);     // menu down
    in.left = held(K_LEFT, now);
    in.right = held(K_RIGHT, now);
    in.a = held(K_A, now);           // jump (stands in for a breath)
    in.b = false;                    // B pauses here; it no longer fakes a breath in
    in.confirm = held(K_A, now) || pulseEnd[TAP_SLOT] != 0;    // A or a tap: start / select / try again
    in.back = held(K_B, now) || pulseEnd[PAUSE_SLOT] != 0;     // B or the II button: pause / back
    in.core_connected = coreLinked();
    in.pressure = g_link.sensorOk ? g_link.pressure : 0;
    if (g_link.have_state) {
      in.target_exhale = g_link.mep_setting;
      in.target_inhale = g_link.mip_setting;
      in.active_mode = g_link.active_mode;
    }
    while (debtUs >= tickUs) {
      debtUs -= tickUs;
      game_tick(in);
    }

    // every full jump counts on the dashboard straight away (MIP for inhale training, MEP for exhale)
    int cm;
    bool full;
    while (game_take_breath(&cm, &full))
      if (full) recordRep(app.mode, cm);

    GameResult r;
    if (game_take_result(&r)) {   // the core passes it on to the app
      g_link.sendf("GAME,%u,%lu,%u,%.1f,%u", (unsigned)r.level, (unsigned long)r.score, (unsigned)r.duration_s,
                   (double)r.peak_pressure, (unsigned)r.breaths);
      recordLastSession(app.mode, r.breaths, (int)lroundf(fabsf(r.peak_pressure)));
    }
    if (game_take_exit()) {   // EXIT in the pause menu, or B on the title screen
      g_link.stop();    // valves open
      audio_stop_music();
      go(S_HOME);
      return false;
    }
    driveCore(now);

    game_render(by_frame);
    drawButtons();
    pushFrame();

    statFrames++;
    if (now - statMs >= 5000) {
      // Only when there is room: with no Serial Monitor open, USB serial fills up and each print
      // then blocks until a timeout, which froze the game every few seconds.
      if (Serial.availableForWrite() >= 96) Serial.printf("BreathYaw %.1f fps | core %s | %.1f cmH2O\n", statFrames * 1000.0f / (now - statMs),
                    in.core_connected ? "linked" : "not linked", g_link.pressure);
      statMs = now;
      statFrames = 0;
    }
    return false;
  }

  // Keep the core's valve on this level's target (the game's TARGET_TIERS = the core's TARGET[]).
  void driveCore(uint32_t now) {
    if (!coreLinked()) { sentTarget = -1; return; }   // send TRAIN again once the core is back
    char d = isMip() ? 'I' : 'E';
    int t = game_target();
    bool training = g_link.mode == 'T' && (isMip() ? (g_link.dirI && !g_link.dirE) : (g_link.dirE && !g_link.dirI));
    float coreT = isMip() ? g_link.mip_setting : g_link.mep_setting;
    bool settle = now - lastDrive >= 1000;   // give the core a second to answer before checking
    if (sentTarget < 0 || (!training && settle)) {
      g_link.sendf("TRAIN,%c,%d", d, t);
      sentTarget = t;
      lastDrive = now;
    } else if (t != sentTarget || (settle && fabsf(coreT - t) > 0.5f)) {
      g_link.sendf("SET,%c,%d", d, t);       // a new level, or the core drifted off it
      sentTarget = t;
      lastDrive = now;
    }
  }

  // shown for one frame while the game takes over the panel
  void draw(uint32_t) override { canvas.fillScreen(BLACK); }
};
