// Splash, dashboard, settings and the core-connect screen (profile-styled screens)
#pragma once
#include "app.h"
#include "core_link.h"

// ======================================================================
// Splash
// ======================================================================
struct SplashScreen : Screen {
  uint32_t t0 = 0;
  void enter(uint32_t now) override { t0 = now; }
  void onKey(Key, uint32_t) override { go(S_HOME); }
  void onTap(int, int, uint32_t) override { go(S_HOME); }
  bool update(uint32_t now) override {
    if (now - t0 > 1800) go(S_HOME);
    return false;
  }
  void draw(uint32_t) override {
    vgradient(0, 0, SW, SH, MAROON_DARK, MAROON);
    canvas.fillCircle(SW / 2, 104, 70, C565(0xFFF4D6));
    canvas.drawCircle(SW / 2, 104, 70, GOLD);
    canvas.drawCircle(SW / 2, 104, 69, GOLD);
    coreLogo(SW / 2 - 50, 104 - 36, 100);
    txt("ExerAir", SW / 2, 214, F_HUGE, WHITE, textdatum_t::top_center);
    txt("Level up your breathing game", SW / 2, 268, F_BODYR, GOLD, textdatum_t::top_center);
  }
};

// ======================================================================
// Dashboard (no accounts: straight to it)
// ======================================================================
struct HomeScreen : Screen {
  // tiles, in focus order. Grid styles: 2 x 2 (inhale | exhale / baseline | settings); list: 4 rows
  enum { T_INHALE, T_EXHALE, T_BASELINE, T_SETTINGS, TILES };
  int focus = 0;
  uint32_t t0 = 0;
  int lastBattery = -2;

  void enter(uint32_t now) override { t0 = now; }

  void onKey(Key k, uint32_t now) override {
    const Profile& p = P();
    int f = focus;
    if (p.grid) {
      int col = f % 2, row = f / 2;
      if (k == K_LEFT && col == 1) f--;
      else if (k == K_RIGHT && col == 0) f++;
      else if (k == K_DOWN && row == 0) f += 2;
      else if (k == K_UP && row == 1) f -= 2;
    } else {
      if (k == K_UP && f > 0) f--;
      else if (k == K_DOWN && f < TILES - 1) f++;
    }
    if (f != focus) { focus = f; markAll(); }
    if (k == K_A) {
      if (focus == T_SETTINGS) go(S_SETTINGS);
      else if (focus == T_BASELINE) go(S_BASELINE);
      else { app.mode = focus; go(S_CONNECT); }
    }
  }

  // tile rectangles, same maths as draw()
  void tileRect(int idx, int& x, int& y, int& w, int& h) {
    int tx = 252, ty = 76, tw = SW - 16 - tx, ch = 232;
    if (P().grid) {
      int w2 = (tw - 12) / 2, h2 = (ch - 12) / 2;
      x = idx % 2 ? tx + w2 + 12 : tx; y = idx / 2 ? ty + h2 + 12 : ty;
      w = w2; h = h2;
    } else {
      int h4 = (ch - 12 * (TILES - 1)) / TILES;
      x = tx; y = ty + idx * (h4 + 12); w = tw; h = h4;
    }
  }

  void onTap(int x, int y, uint32_t now) override {
    for (int i = 0; i < TILES; i++) {
      int rx, ry, rw, rh;
      tileRect(i, rx, ry, rw, rh);
      if (inR(x, y, rx, ry, rw, rh)) { focus = i; markAll(); onKey(K_A, now); return; }
    }
  }

  bool update(uint32_t now) override {
    bool animating = now - t0 < 700;
    int b = batteryPercent();
    bool batt = b != lastBattery;
    lastBattery = b;
    if (animating || batt) markAll();
    return animating || batt;
  }

  void progressRings(const Profile& p, int x, int y, int w, int h, float k) {
    const ModeStats& mi = app.st[0];
    const ModeStats& me = app.st[1];
    float pctI = (float)mi.reps / DAILY_GOAL_REPS, pctE = (float)me.reps / DAILY_GOAL_REPS;
    int cx = x + w / 2, cy = y + 76;
    int stroke = p.textScale > 1.05f ? 14 : 12;
    int size = 130;
    int rO = (size - stroke) / 2;
    int innerSize = size - 2 * (stroke + 6);
    int rI = (innerSize - stroke) / 2;
    canvas.fillArc(cx, cy, rO - stroke / 2, rO + stroke / 2, 0, 360, over(p.card, p.mip, 0.18f));
    canvas.fillArc(cx, cy, rI - stroke / 2, rI + stroke / 2, 0, 360, over(p.card, p.mep, 0.18f));
    ringArc(cx, cy, rO, stroke, (pctI > 1 ? 1 : pctI) * k, p.mip);
    ringArc(cx, cy, rI, stroke, (pctE > 1 ? 1 : pctE) * k, p.mep);

    const char* labels[2] = {p.mipLabel, p.mepLabel};
    uint16_t cols[2] = {p.mip, p.mep};
    const ModeStats* ms[2] = {&mi, &me};
    for (int i = 0; i < 2; i++) {
      int lx = x + w / 4 + i * w / 2, ly = y + 148;
      int lw = txtW(labels[i], F_SMALL);
      int dx = lx - (lw + 16) / 2;
      canvas.fillCircle(dx + 5, ly + 8, 5, cols[i]);
      txt(labels[i], dx + 16, ly, F_SMALL, p.text);
      char b[32];
      int pct = (int)(100.0f * ms[i]->reps / DAILY_GOAL_REPS);
      snprintf(b, sizeof b, "%d%% of goal", pct);
      txt(b, lx, ly + 20, F_BODY, p.text, textdatum_t::top_center);
      snprintf(b, sizeof b, "Best %d cmH2O", ms[i]->best);
      txt(b, lx, ly + 42, F_SMALL, p.muted, textdatum_t::top_center);
    }
  }

  void progressBars(const Profile& p, int x, int y, int w, int h, float k) {
    const char* labels[2] = {p.mipLabel, p.mepLabel};
    uint16_t cols[2] = {p.mip, p.mep};
    for (int i = 0; i < 2; i++) {
      const ModeStats& m = app.st[i];
      float pct = (float)m.reps / DAILY_GOAL_REPS;
      int by = y + 16 + i * 92;
      txt(labels[i], x + 16, by, F_BODY, p.text);
      char b[32];
      snprintf(b, sizeof b, "%d%%", (int)(pct * 100));
      txt(b, x + w - 16, by + 58, F_BODY, p.text, textdatum_t::top_right);
      int bw = w - 32;
      canvas.fillRoundRect(x + 16, by + 26, bw, 26, 13, over(p.card, cols[i], 0.18f));
      int fw = (int)(bw * (pct > 1 ? 1 : pct) * k);
      if (fw > 0) canvas.fillRoundRect(x + 16, by + 26, fw < 26 ? 26 : fw, 26, 13, cols[i]);
      snprintf(b, sizeof b, "Best %d cmH2O", m.best);
      txt(b, x + 16, by + 58, F_SMALL, p.muted);
    }
  }

  void tile(const Profile& p, int idx, int x, int y, int w, int h) {
    // colours: inhale tile[0], exhale tile[1], settings tile[2] (as before), baseline tile[3]
    int ci = idx == T_BASELINE ? 3 : idx == T_SETTINGS ? 2 : idx;
    uint16_t bg = p.filledTiles ? p.tile[ci] : p.card;
    uint16_t fg = p.filledTiles ? WHITE : p.text;
    uint16_t ic = p.filledTiles ? WHITE : p.tile[ci];
    if (focus == idx) box(x - 4, y - 4, w + 8, h + 8, p.radius + 4, focusColor());
    if (focus == idx) box(x - 1, y - 1, w + 2, h + 2, p.radius + 1, profileBgAt(y + h / 2));
    box(x, y, w, h, p.radius, bg, p.hasBorder && !p.filledTiles ? 1 : 0, p.border);
    static const char* const labels[TILES] = {"Inhale training", "Exhale training", "Baseline", "Settings"};
    const char* label = labels[idx];
    int is = (int)(30 * p.textScale);
    if (p.grid) {
      // icon top-left, label along the bottom
      if (idx == T_SETTINGS) iconGear(x + 16 + is / 2, y + 16 + is / 2, is / 2, ic, bg);
      else if (idx == T_BASELINE) iconGauge(x + 16 + is / 2, y + 14 + is * 3 / 4, is / 2 + 2, ic, bg);
      else iconAir(x + 12, y + 12, is + 4, ic);
      int th = wrapTxt(label, 0, 0, w - 28, F_BODY, fg, 2, false, false);
      wrapTxt(label, x + 14, y + h - 12 - th, w - 28, F_BODY, fg);
    } else {
      int cy = y + h / 2;
      if (idx == T_SETTINGS) iconGear(x + 18 + is / 2, cy, is / 2, ic, bg);
      else if (idx == T_BASELINE) iconGauge(x + 18 + is / 2, cy + is / 4, is / 2 + 2, ic, bg);
      else iconAir(x + 14, cy - (is + 4) / 2, is + 4, ic);
      txt(label, x + 30 + is, cy, txtW(label, F_MED) <= w - 40 - is ? F_MED : F_BODY, fg, textdatum_t::middle_left);
    }
  }

  void draw(uint32_t now) override {
    const Profile& p = P();
    profileBg();
    // header
    txt(p.greeting, 16, 10, F_LARGE, p.header);
    txt(p.subtitle, 18, 48, F_BODYR, p.header);
    int hx = SW - 18;
    if (p.mascot) { iconSmile(hx - 22, 34, 22, C565(0xFFD23F), C565(0x2B1B4D)); hx -= 54; }
    int b = lastBattery;
    if (b >= 0) {
      char s[8];
      snprintf(s, sizeof s, "%d%%", b);
      int bx = hx - 30;
      outline(bx, 26, 26, 14, 2, 2, p.header);
      canvas.fillRect(bx + 26, 30, 3, 6, p.header);
      canvas.fillRect(bx + 3, 29, 20 * b / 100, 8, b < 20 ? C565(0xE4572E) : p.header);
      txt(s, bx - 4, 33, F_SMALL, p.header, textdatum_t::middle_right);
    }

    float k = easeOutCubic((now - t0) / 600.0f);
    int cx = 16, cy = 76, cw = 220, ch = 232;
    box(cx, cy, cw, ch, p.radius, p.card, p.hasBorder ? 1 : 0, p.border);
    if (p.rings) progressRings(p, cx, cy, cw, ch, k);
    else progressBars(p, cx, cy, cw, ch, k);
    txt("Since power-on", cx + cw / 2, cy + ch - 18, F_TINY, p.muted, textdatum_t::top_center);

    for (int i = 0; i < TILES; i++) {
      int rx, ry, rw, rh;
      tileRect(i, rx, ry, rw, rh);
      tile(p, i, rx, ry, rw, rh);
    }
  }
};

// ======================================================================
// Settings (display-only; nothing is saved)
// ======================================================================
struct SettingsScreen : Screen {
  int row = 0;
  static const int ROWS = 3;

  void onKey(Key k, uint32_t now) override {
    if (k == K_B) { go(S_HOME); return; }
    if (k == K_UP && row > 0) row--;
    else if (k == K_DOWN && row < ROWS - 1) row++;
    else if (k == K_LEFT || k == K_RIGHT || k == K_A) {
      int d = k == K_LEFT ? -1 : 1;
      switch (row) {
        case 0: app.band = (Band)((app.band + 3 + d) % 3); break;
        case 1: app.dark = !app.dark; break;
        case 2: {
          int b = app.brightness + d * 25;
          if (k == K_A && b > 100) b = 25;
          app.brightness = b < 25 ? 25 : (b > 100 ? 100 : b);
          backlightSet(app.brightness);
          break;
        }
      }
    } else return;
    markAll();
  }

  void onTap(int x, int y, uint32_t now) override {
    if (inR(x, y, 0, 0, 240, 56) || inR(x, y, SW - 90, 0, 90, 56)) { go(S_HOME); return; }
    const int rx = 16, ry0 = 62, rw = SW - 32, rh = 48, sx = rx + rw - 20 - 230;
    static const int counts[ROWS] = {3, 2, 4};
    for (int i = 0; i < ROWS; i++) {
      int ry = ry0 + 6 + i * rh;
      if (!inR(x, y, rx, ry, rw, rh)) continue;
      row = i;
      if (inR(x, y, sx, ry, 230, rh)) {
        int opt = (x - sx) * counts[i] / 230;
        if (i == 0) app.band = (Band)opt;
        else if (i == 1) app.dark = opt == 0;
        else { app.brightness = (opt + 1) * 25; backlightSet(app.brightness); }
      }
      markAll();
      return;
    }
  }

  void segmented(const Profile& p, int x, int y, int w, const char* const* opts, int n, int sel) {
    int gw = w / n;
    canvas.fillRoundRect(x, y, w, 30, 15, over(p.card, p.text, 0.08f));
    for (int i = 0; i < n; i++) {
      int ox = x + i * gw;
      if (i == sel) canvas.fillRoundRect(ox + 2, y + 2, gw - 4, 26, 13, p.mep);
      txt(opts[i], ox + gw / 2, y + 15, F_SMALL, i == sel ? WHITE : p.text, textdatum_t::middle_center);
    }
  }

  void draw(uint32_t now) override {
    const Profile& p = P();
    profileBg();
    iconBack(18, 20, p.header);
    txt("Settings", 46, 12, F_LARGE, p.header);
    txt("B back", SW - 18, 22, F_SMALL, p.header, textdatum_t::top_right);

    static const char* const bands[] = {"Child", "Adult", "Senior"};
    static const char* const themes[] = {"Dark", "Light"};
    static const char* const bright[] = {"25%", "50%", "75%", "100%"};
    const char* labels[ROWS] = {"Age group style", "Theme", "Brightness"};

    int x = 16, y = 62, w = SW - 32, rh = 48;
    box(x, y, w, ROWS * rh + 12, p.radius, p.card, p.hasBorder ? 1 : 0, p.border);
    for (int i = 0; i < ROWS; i++) {
      int ry = y + 6 + i * rh;
      if (i == row) {
        canvas.fillRoundRect(x + 6, ry, w - 12, rh, 10, over(p.card, focusColor(), 0.22f));
        outline(x + 6, ry, w - 12, rh, 10, 2, focusColor());
      }
      txt(labels[i], x + 20, ry + rh / 2, F_BODY, p.text, textdatum_t::middle_left);
      int sx = x + w - 20 - 230;
      switch (i) {
        case 0: segmented(p, sx, ry + 9, 230, bands, 3, app.band); break;
        case 1: segmented(p, sx, ry + 9, 230, themes, 2, app.dark ? 0 : 1); break;
        case 2: segmented(p, sx, ry + 9, 230, bright, 4, app.brightness / 25 - 1); break;
      }
    }
    int iy = y + ROWS * rh + 24;
    box(x, iy, w, SH - iy - 12, p.radius, p.card, p.hasBorder ? 1 : 0, p.border);
    wrapTxt("No account and no data on this display: stats and settings reset when it is switched off. "
            "Tap an option, or use UP/DOWN to pick a row, LEFT/RIGHT or A to change it, B to go back.",
            x + 16, iy + 10, w - 32, F_SMALL, p.muted);
  }
};

// ======================================================================
// Baseline: pick MIP (breathe in) or MEP (breathe out). With the core linked it runs a one-breath
// baseline (BASE,I / BASE,E): the valve shuts (leak hole only) and the user makes 3 maximal
// efforts, holding each for over a second; each scores the highest pressure held for a full
// second, and the best of the 3 is the reading. The half-circle gauge (0 - 190 cmH2O) follows the
// live pressure, with a marker at the best score so far.
// No core linked: the D-pad makes a demo reading instead (random, in a band):
//   DOWN 5-35, LEFT 36-75, RIGHT 76-150, UP 151-160.
// Either way BreathYaw's level 1 target is the first step above the reading (BASELINE_START_PERCENT
// of it, config.h). Keys: chooser LEFT / RIGHT (or UP / DOWN) + A, B back. While testing: B stops
// (valves open). Result: A tests again, B back to the chooser. A tap on the header = B.
// ======================================================================
// BreathYaw's level 1 target for a reading: the first step above BASELINE_START_PERCENT of it
// (the same rule as game_set_baseline() in src/breathyaw/game.cpp)
inline int levelOneTarget(int reading) {
  static const int tiers[] = {5, 15, 35, 55, 75, 90, 120, 150, 175, 190};
  if (reading < 0) return tiers[0];
  int v = reading * BASELINE_START_PERCENT / 100, i = 0;
  while (i < 9 && tiers[i] <= v) i++;
  return tiers[i];
}

struct BaselineScreen : Screen {
  static const int G_MAX = 190;                       // top of the scale, cmH2O
  static const int G_CX = SW / 2, G_CY = 258;         // centre of the dial's flat bottom
  static const int G_R1 = 160, G_R0 = 128;            // outer / inner radius of the track
  static const int HOLD_MS = 1000;                    // an effort scores once held this long
  enum St : uint8_t { CHOOSE, WAITING, TESTING, DONE, STOPPED, DEMO } st = CHOOSE;
  enum Phase : uint8_t { PH_SHUTTING, PH_GO, PH_REST } phase = PH_SHUTTING;
  int sel = 0;              // chooser focus = the mode to test: 0 inhale (MIP), 1 exhale (MEP)
  int dirMode = 0;          // the mode being tested (same index as app.mode)
  int effort = 1, efforts = 3;
  float best = 0;           // best score so far
  float live = 0, shown = -1;
  uint32_t holdStart = 0;   // the pressure has been up since then (0 = not blowing)
  char flash[56] = "", why[64] = "", bottomShown[64] = "";
  uint32_t tState = 0, flashUntil = 0;
  Tween val;                // DONE / DEMO: eases to the reading
  bool anim = false;

  void enter(uint32_t now) override {
    st = CHOOSE;
    sel = app.mode;
    anim = false;
  }

  static int randIn(int lo, int hi) { return lo + (int)(esp_random() % (uint32_t)(hi - lo + 1)); }
  bool running() const { return st == WAITING || st == TESTING; }
  bool mip() const { return dirMode == 0; }

  void setState(St s, uint32_t now) { st = s; tState = now; markAll(); }

  void start(int m, uint32_t now) {
    dirMode = m;
    effort = 1;
    efforts = 3;
    best = 0;
    holdStart = 0;
    flashUntil = 0;
    phase = PH_SHUTTING;
    val.set(0);
    anim = false;
    g_link.clearCal();
    if (coreLinked()) {
      g_link.send(m == 0 ? "BASE,I" : "BASE,E");
      setState(WAITING, now);
    } else {
      setState(DEMO, now);
    }
  }

  void stopTest(uint32_t now) {   // B while testing: valves open, back to the chooser
    if (running()) g_link.stop();
    setState(CHOOSE, now);
  }

  void onKey(Key k, uint32_t now) override {
    switch (st) {
      case CHOOSE:
        if (k == K_B) { go(S_HOME); return; }
        if (k == K_LEFT || k == K_UP) sel = 0;
        else if (k == K_RIGHT || k == K_DOWN) sel = 1;
        else if (k == K_A) { start(sel, now); return; }
        else return;
        markAll();
        return;
      case WAITING:
      case TESTING:
        if (k == K_B) stopTest(now);
        return;
      case DONE:
      case STOPPED:
        if (k == K_B) setState(CHOOSE, now);
        else if (k == K_A) start(dirMode, now);
        return;
      case DEMO: {
        int v = -1;
        switch (k) {
          case K_DOWN:  v = randIn(5, 35); break;
          case K_LEFT:  v = randIn(36, 75); break;
          case K_RIGHT: v = randIn(76, 150); break;
          case K_UP:    v = randIn(151, 160); break;
          case K_B:     setState(CHOOSE, now); return;
          default: return;
        }
        val.go((float)v, 700, 1, now);   // ease-out
        app.baseline[dirMode] = v;
        anim = true;
        markAll();
        return;
      }
    }
  }

  // chooser cards: same maths in onTap() and draw()
  static void cardRect(int i, int& x, int& y, int& w, int& h) {
    w = (SW - 32 - 16 * 3) / 2; h = 164;
    x = 32 + i * (w + 16); y = 94;
  }

  void onTap(int x, int y, uint32_t now) override {
    if (inR(x, y, 0, 0, 240, 56)) { onKey(K_B, now); return; }
    if (st == CHOOSE) {
      for (int i = 0; i < 2; i++) {
        int cx, cy, cw, ch;
        cardRect(i, cx, cy, cw, ch);
        if (inR(x, y, cx, cy, cw, ch)) { sel = i; start(i, now); return; }
      }
    } else if (st == DONE || st == STOPPED) {
      onKey(K_A, now);   // tap anywhere else = test again
    }
  }

  // ---- the core's baseline steps
  void onCal(const CalEvent& e, uint32_t now) {
    char want = mip() ? 'I' : 'E';
    if (e.kind != 'X' && e.dir != want) return;
    switch (e.kind) {
      case 'A':   // accepted: valve shutting
        phase = PH_SHUTTING;
        setState(TESTING, now);
        break;
      case 'G':
        phase = PH_GO;
        effort = e.n;
        efforts = e.of;
        if (st == WAITING) setState(TESTING, now);
        break;
      case 'S':
        snprintf(flash, sizeof flash, "Hold it for over a second - go again");
        flashUntil = now + 2500;
        break;
      case 'Y':
        if (e.value > best) best = e.value;
        phase = PH_REST;
        snprintf(flash, sizeof flash, "Effort %d: %d cmH2O held", e.n, (int)lroundf(e.value));
        flashUntil = now + 2000;
        break;
      case 'R':
        if (e.value > best) best = e.value;
        app.baseline[dirMode] = (int)lroundf(best);
        val.set(live);
        val.go(best, 900, 1, now);
        anim = true;
        setState(DONE, now);
        break;
      case 'X': {
        const char* w = e.why;
        const char* m = !strcmp(w, "BASE_TIMEOUT") ? "No breath for a minute, so the test stopped."
                      : !strcmp(w, "SENSOR") || !strcmp(w, "SENSOR_FAULT") ? "The pressure sensor isn't reading. Check the core."
                      : !strcmp(w, "DISPLAY_LOST") ? "The core lost this display, so it opened the valves."
                      : "The core stopped the test.";
        strlcpy(why, m, sizeof why);
        setState(STOPPED, now);
        break;
      }
      default: break;
    }
    markAll();
  }

  // the line under the gauge while testing
  void testLine(uint32_t now, char* out, int n) {
    if (phase == PH_GO && holdStart) {   // blowing: the hold timer comes first
      float s = (now - holdStart) / 1000.0f;
      if (now - holdStart >= (uint32_t)HOLD_MS) snprintf(out, n, "Good, keep going...  %.1f s", s);
      else snprintf(out, n, "Hold it...  %.1f s", s);
      return;
    }
    if (flashUntil) { strlcpy(out, flash, n); return; }
    if (phase == PH_SHUTTING) { strlcpy(out, "Closing the valve...", n); return; }
    if (phase == PH_REST) { snprintf(out, n, "Rest. Effort %d of %d next", effort + 1 > efforts ? efforts : effort + 1, efforts); return; }
    strlcpy(out, mip() ? "Breathe in as hard as you can and hold it" : "Breathe out as hard as you can and hold it", n);
  }

  bool update(uint32_t now) override {
    if (running()) {
      CalEvent e;
      while (running() && g_link.popCal(e)) onCal(e, now);
      if (running() && !coreLinked()) {
        strlcpy(why, "Lost the link to the core.", sizeof why);
        setState(STOPPED, now);
      } else if (st == WAITING && now - tState > 2500) {
        g_link.stop();   // in case BASE turns up late
        strlcpy(why, "The core didn't answer.", sizeof why);
        setState(STOPPED, now);
      }
    }
    bool changed = false;
    if (st == TESTING) {
      // live pressure in the tested direction (+ exhale, - inhale); the other direction reads 0
      float p = g_link.pressure * (mip() ? -1.0f : 1.0f);
      live = p > 0 ? p : 0;
      if (phase == PH_GO && live >= 3.0f) { if (!holdStart) holdStart = now ? now : 1; }
      else if (live < 1.5f) holdStart = 0;
      if (fabsf(live - shown) >= 0.5f) {
        shown = live;
        mark(G_CX - G_R1 - 4, G_CY - G_R1 - 4, 2 * G_R1 + 8, G_R1 + 24);   // the gauge only
        changed = true;
      }
      if (flashUntil && now >= flashUntil) flashUntil = 0;
      char b[64];
      testLine(now, b, sizeof b);
      if (strcmp(b, bottomShown)) {   // the line under the gauge changed
        strlcpy(bottomShown, b, sizeof bottomShown);
        mark(16, 276, SW - 32, 30);
        changed = true;
      }
    }
    if (anim) {
      if (!val.moving(now)) anim = false;   // one last frame at the final value
      markAll();
      changed = true;
    }
    return changed;
  }

  // gauge angle for a value: 180 deg (left end) to 360 deg (right end), clockwise over the top
  static float angleFor(float v) { return 180.0f + 180.0f * (v < 0 ? 0 : v > G_MAX ? G_MAX : v) / G_MAX; }
  static void polar(float deg, float r, int& x, int& y) {
    float a = deg * (float)M_PI / 180.0f;
    x = G_CX + (int)lroundf(cosf(a) * r);
    y = G_CY + (int)lroundf(sinf(a) * r);
  }
  static void radial(float v, int r0, int r1, uint16_t c) {   // a 3 px line across the dial at v
    int x0, y0, x1, y1;
    polar(angleFor(v), (float)r0, x0, y0);
    polar(angleFor(v), (float)r1, x1, y1);
    for (int o = -1; o <= 1; o++) { canvas.drawLine(x0 + o, y0, x1 + o, y1, c); canvas.drawLine(x0, y0 + o, x1, y1 + o, c); }
  }

  void gauge(const Profile& p, float v, uint16_t col, float bestMark) {
    const int cap = (G_R1 - G_R0) / 2, rm = (G_R0 + G_R1) / 2;
    // track, with round ends
    uint16_t track = over(p.card, col, 0.18f);
    canvas.fillArc(G_CX, G_CY, G_R0, G_R1, 180.0f, 360.0f, track);
    canvas.fillCircle(G_CX - rm, G_CY, cap, track);
    canvas.fillCircle(G_CX + rm, G_CY, cap, track);
    // fill up to the value, with round ends
    if (v > 0.5f) {
      float a1 = angleFor(v);
      canvas.fillArc(G_CX, G_CY, G_R0, G_R1, 180.0f, a1, col);
      canvas.fillCircle(G_CX - rm, G_CY, cap, col);
      int ex, ey;
      polar(a1, (float)rm, ex, ey);
      canvas.fillCircle(ex, ey, cap, col);
    }
    // scale: a tick every 10 cmH2O, longer and labelled at 0, 50, 100, 150 and 190
    for (int t = 0; t <= G_MAX; t += 10) {
      bool major = t % 50 == 0 || t == G_MAX;
      float a = angleFor((float)t);
      int x0, y0, x1, y1;
      polar(a, (float)(G_R0 - (major ? 14 : 8)), x0, y0);
      polar(a, (float)(G_R0 - 3), x1, y1);
      uint16_t tc = major ? p.text : p.muted;
      canvas.drawLine(x0, y0, x1, y1, tc);
      if (major) {
        canvas.drawLine(x0 + 1, y0, x1 + 1, y1, tc);
        canvas.drawLine(x0, y0 + 1, x1, y1 + 1, tc);
        char b[8];
        snprintf(b, sizeof b, "%d", t);
        int lx, ly;
        polar(a, (float)(G_R0 - 30), lx, ly);
        txt(b, lx, ly, F_SMALL, p.muted, textdatum_t::middle_center);
      }
    }
    if (bestMark > 0.5f) radial(bestMark, G_R0 - 2, G_R1 + 2, p.text);   // best score so far
    // reading in the middle
    char b[8];
    snprintf(b, sizeof b, "%d", (int)lroundf(v));
    txt(b, G_CX, G_CY - 44, F_HUGE, p.text, textdatum_t::middle_center);
    txt("cmH2O", G_CX, G_CY - 10, F_BODY, p.muted, textdatum_t::middle_center);
  }

  // small label + value in a top corner of the card
  void corner(const Profile& p, bool right, const char* label, const char* value) {
    int x = right ? SW - 32 : 32;
    textdatum_t d = right ? textdatum_t::top_right : textdatum_t::top_left;
    txt(label, x, 74, F_SMALL, p.muted, d);
    txt(value, x, 92, F_MED, p.text, d);
  }

  void drawChooser(const Profile& p) {
    txt("Which test?", 32, 70, F_SMALL, p.muted);
    for (int i = 0; i < 2; i++) {
      int x, y, w, h;
      cardRect(i, x, y, w, h);
      uint16_t accent = i == 0 ? p.mip : p.mep;
      bool f = sel == i;
      if (f) box(x - 4, y - 4, w + 8, h + 8, p.radius + 4, focusColor());
      if (f) box(x - 1, y - 1, w + 2, h + 2, p.radius + 1, p.card);
      box(x, y, w, h, p.radius, f ? accent : over(p.card, accent, 0.12f), f ? 0 : 2, accent);
      uint16_t fg = f ? WHITE : p.text, sub = f ? over(accent, WHITE, 0.8f) : p.muted;
      iconAir(x + 16, y + 16, 34, f ? WHITE : accent);
      txt(i == 0 ? "Breathe in" : "Breathe out", x + 16, y + 62, F_MED, fg);
      txt(i == 0 ? "MIP" : "MEP", x + 16, y + 92, F_BODY, sub);
      char b[40];
      if (app.baseline[i] >= 0) {
        snprintf(b, sizeof b, "Last: %d cmH2O", app.baseline[i]);
        txt(b, x + 16, y + 124, F_SMALL, fg);
        snprintf(b, sizeof b, "Game starts at %d", levelOneTarget(app.baseline[i]));
        txt(b, x + 16, y + 144, F_SMALL, sub);
      } else {
        txt("Not taken yet", x + 16, y + 124, F_SMALL, fg);
      }
    }
    // link status along the bottom of the card
    bool up = coreLinked();
    const uint16_t green = C565(0x2DB84D);
    canvas.fillCircle(38, 282, 5, up ? green : p.muted);
    txt(up ? "ExerAir Core connected: one-breath test, best of 3" : "Core not connected: demo readings (D-pad)",
        50, 282, F_SMALL, p.text, textdatum_t::middle_left);
  }

  void draw(uint32_t now) override {
    const Profile& p = P();
    profileBg();
    iconBack(18, 20, p.header);
    char title[32];
    if (st == CHOOSE) snprintf(title, sizeof title, "Baseline");
    else snprintf(title, sizeof title, "%s baseline%s", mip() ? "MIP" : "MEP", st == DEMO ? " (demo)" : "");
    txt(title, 46, 12, F_LARGE, p.header);
    const char* keys = st == CHOOSE ? "A select   B back" : running() ? "B stop" : st == DEMO ? "B back" : "A again   B back";
    txt(keys, SW - 18, 22, F_SMALL, p.header, textdatum_t::top_right);

    int x = 16, y = 62, w = SW - 32, h = SH - y - 12;
    box(x, y, w, h, p.radius, p.card, p.hasBorder ? 1 : 0, p.border);
    if (st == CHOOSE) { drawChooser(p); return; }

    uint16_t col = mip() ? p.mip : p.mep;
    const uint16_t green = C565(0x2DB84D);
    char b[64];
    char line[64] = "";
    switch (st) {
      case WAITING:
        gauge(p, 0, col, 0);
        strlcpy(line, "Starting the test on the core...", sizeof line);
        break;
      case TESTING: {
        bool held = holdStart && now - holdStart >= (uint32_t)HOLD_MS;   // green once it counts
        gauge(p, live, held ? green : col, best);
        if (best > 0.5f) snprintf(b, sizeof b, "%d cmH2O", (int)lroundf(best));
        else snprintf(b, sizeof b, "-");
        corner(p, false, "BEST", b);
        snprintf(b, sizeof b, "%d / %d", effort, efforts);
        corner(p, true, "EFFORT", b);
        testLine(now, line, sizeof line);
        strlcpy(bottomShown, line, sizeof bottomShown);
        break;
      }
      case DONE: {
        gauge(p, val.value(now), col, 0);
        snprintf(b, sizeof b, "%d cmH2O", app.baseline[dirMode]);
        corner(p, false, "BASELINE", b);
        snprintf(b, sizeof b, "%d cmH2O", levelOneTarget(app.baseline[dirMode]));
        corner(p, true, "GAME STARTS AT", b);
        snprintf(line, sizeof line, "Best of %d efforts, each held for a second", efforts);
        break;
      }
      case STOPPED:
        gauge(p, best, col, 0);
        strlcpy(line, why, sizeof line);
        break;
      case DEMO:
        gauge(p, val.value(now), col, 0);
        if (app.baseline[dirMode] >= 0 && !anim) {
          snprintf(b, sizeof b, "%d cmH2O", levelOneTarget(app.baseline[dirMode]));
          corner(p, true, "GAME STARTS AT", b);
        }
        strlcpy(line, "Core not connected: demo reading", sizeof line);
        break;
      default: break;
    }
    Font bf = F_SMALL;   // the largest font that fits the card
    if (txtW(line, F_BODY) <= SW - 64) bf = F_BODY;
    else if (txtW(line, F_BODYR) <= SW - 64) bf = F_BODYR;
    txt(line, SW / 2, 290, bf, p.text, textdatum_t::middle_center);
  }
};

// ======================================================================
// Connect to the core module (MockDeviceLink behaviour for now)
// ======================================================================
struct ConnectScreen : Screen {
  enum St : uint8_t { IDLE, CONNECTING, CONNECTED, FAILED } st = IDLE;
  uint32_t t0 = 0, tState = 0;
  int focus = 0;          // when connected: 0 = level up, 1 = not ready
  bool dialog = false;
  int dialogSel = 0;      // 0 = Cancel, 1 = Yes
  // confirmation pop-up buttons (Y = yes, X = cancel); same maths in onTap() and draw()
  static const int DLG_W = 320, DLG_H = 150, DLG_BW = 104, DLG_BH = 32;
  static int dlgX() { return (SW - DLG_W) / 2; }
  static int dlgY() { return (SH - DLG_H) / 2; }
  static int dlgBtnX(int i) { return dlgX() + DLG_W - 20 - (2 - i) * DLG_BW - (1 - i) * 10; }
  static int dlgBtnY() { return dlgY() + DLG_H - 46; }

  void confirmDisconnect(uint32_t now) {
    dialog = false;
    app.linkConnected = false;
    setState(IDLE, now);
  }

  void enter(uint32_t now) override {
    st = app.linkConnected ? CONNECTED : IDLE;
    t0 = tState = now;
    focus = 0;
    dialog = false;
  }

  void setState(St s, uint32_t now) { st = s; tState = now; markAll(); }

  void onKey(Key k, uint32_t now) override {
    if (dialog) {
      // Y = yes, X = cancel. B also cancels (back), and LEFT / RIGHT + A still pick a button.
      if (k == K_Y) { confirmDisconnect(now); return; }
      if (k == K_X || k == K_B) dialog = false;
      else if (k == K_LEFT) dialogSel = 0;
      else if (k == K_RIGHT) dialogSel = 1;
      else if (k == K_A) {
        if (dialogSel == 1) { confirmDisconnect(now); return; }
        dialog = false;
      }
      markAll();
      return;
    }
    if (k == K_B) { go(S_HOME); return; }
    if (st == CONNECTED) {
      if (k == K_UP) focus = 0;
      else if (k == K_DOWN) focus = 1;
      else if (k == K_A) {
        if (focus == 0) go(S_INTRO);
        else { dialog = true; dialogSel = 0; }
      }
      markAll();
    } else if ((st == IDLE || st == FAILED) && k == K_A) {
      app.linkAttempts++;
      setState(CONNECTING, now);
    }
  }

  void onTap(int x, int y, uint32_t now) override {
    if (dialog) {
      if (inR(x, y, dlgBtnX(0), dlgBtnY(), DLG_BW, DLG_BH)) onKey(K_X, now);
      else if (inR(x, y, dlgBtnX(1), dlgBtnY(), DLG_BW, DLG_BH)) onKey(K_Y, now);
      else if (!inR(x, y, dlgX(), dlgY(), DLG_W, DLG_H)) { dialog = false; markAll(); }
      return;
    }
    if (inR(x, y, 0, 0, 320, 56)) { go(S_HOME); return; }
    int dx = x - 132, dy = y - 190;
    if (dx * dx + dy * dy < 80 * 80 && (st == IDLE || st == FAILED)) { onKey(K_A, now); return; }
    if (st == CONNECTED) {
      if (inR(x, y, 254, 210, SW - 254, 66)) { focus = 0; onKey(K_A, now); }
      else if (inR(x, y, 254, 276, SW - 254, 44)) { focus = 1; onKey(K_A, now); }
    }
  }

  bool update(uint32_t now) override {
    if (st == CONNECTING && coreLinked()) {   // a real core is streaming: no need to wait
      app.linkConnected = true;
      setState(CONNECTED, now);
    }
    if (st == CONNECTING && now - tState >= MOCK_CONNECT_MS) {   // no core answered
      bool ok = CORE_DEMO_IF_MISSING && (MOCK_FAIL_EVERY == 0 || app.linkAttempts % MOCK_FAIL_EVERY != 0);
      app.linkConnected = ok;
      setState(ok ? CONNECTED : FAILED, now);
    }
    // rings and the button pulse are always moving: redraw the left half and the button area
    mark(0, 60, 262, SH - 60);
    if (st == CONNECTED) mark(250, 204, SW - 250, 76);
    return true;
  }

  void draw(uint32_t now) override {
    const Profile& p = P();
    uint16_t accent = isMip() ? p.mip : p.mep;
    uint16_t other = isMip() ? p.mep : p.mip;
    profileBg();

    // header
    iconBack(18, 22, p.header);
    txt(isMip() ? "Inhale training" : "Exhale training", 46, 14, F_LARGE, p.header);

    // ---- orb ----
    int ox = 132, oy = 190;
    const uint16_t green = C565(0x2DB84D), red = C565(0xE4572E);
    uint16_t ringCol = st == CONNECTED ? green : st == FAILED ? red : accent;
    float amp = st == IDLE ? 0.10f : st == CONNECTING ? 0.20f : st == CONNECTED ? 0.04f : 0.0f;
    float dur = st == CONNECTING ? 800.0f : 1800.0f;
    float ph = 0.5f - 0.5f * cosf((float)M_PI * fmodf((now - t0) / dur, 2.0f));
    const float ops[3] = {0.55f, 0.35f, 0.18f};
    const int radii[3] = {52, 64, 76};
    for (int i = 2; i >= 0; i--) {
      float s = 1.0f + (amp + (st == FAILED ? 0 : 0.06f * i)) * ph;
      float op = st == CONNECTED ? (ops[i] + 0.25f > 0.9f ? 0.9f : ops[i] + 0.25f) : ops[i];
      uint16_t c = over(profileBgAt(oy), ringCol, op);
      int r = (int)(radii[i] * s);
      int wdt = st == CONNECTING ? 3 : 2;
      canvas.fillArc(ox, oy, r - wdt, r, 0, 360, c);
    }
    canvas.fillCircle(ox, oy, 44, C565(0xFFF4D6));
    canvas.fillArc(ox, oy, 41, 44, 0, 360, accent);
    coreLogo(ox - 30, oy - 21, 60);
    if (st == CONNECTED || st == FAILED) {
      int bx = ox + 38, by = oy + 38;
      canvas.fillCircle(bx, by, 14, WHITE);
      canvas.fillCircle(bx, by, 12, st == CONNECTED ? green : red);
      if (st == CONNECTED) iconCheck(bx, by, WHITE);
      else iconExclaim(bx, by, WHITE);
    }

    // ---- right column ----
    int rx = 262, rw = SW - 16 - rx;
    char pill[32];
    snprintf(pill, sizeof pill, "%s  -  %s", modeShort(), isMip() ? "Breathe in" : "Breathe out");
    int pw = txtW(pill, F_SMALL) + 28;
    canvas.fillRoundRect(rx, 64, pw, 26, 13, accent);
    txt(pill, rx + pw / 2, 77, F_SMALL, WHITE, textdatum_t::middle_center);

    const char* title;
    const char* hint;
    char hintBuf[80];
    switch (st) {
      case IDLE:
        title = USE_TOUCH ? "Tap the core to connect" : "Press A to connect";
        hint = "Turn on your ExerAir core and keep it close to the display.";
        break;
      case CONNECTING:
        title = "Looking for your core...";
        hint = "This usually takes a few seconds.";
        break;
      case CONNECTED:
        title = "Core connected";
        snprintf(hintBuf, sizeof hintBuf, "%s  -  ready when you are", coreLinked() ? "ExerAir Core" : "ExerAir Core (demo)");
        hint = hintBuf;
        break;
      default:
        title = "Couldn't reach your core";
        hint = USE_TOUCH ? "Check that it is powered on and nearby, then tap the core to try again." : "Check that it is powered on and nearby, then press A to try again.";
        break;
    }
    int y = 102;
    y += wrapTxt(title, rx, y, rw, F_MED, p.header) + 4;
    wrapTxt(hint, rx, y, rw, F_BODYR, over(profileBgAt(y), p.header, 0.85f));

    if (st == CONNECTED) {
      // "Level up your breathing game" button with a slow breathing pulse
      float pulse = 0.5f - 0.5f * cosf((float)M_PI * fmodf((now - tState) / 1100.0f, 2.0f));
      int grow = (int)(3 * pulse);
      int bx = rx - grow, by = 218 - grow, bw = rw + 2 * grow, bh = 52 + 2 * grow;
      if (focus == 0) box(bx - 4, by - 4, bw + 8, bh + 8, bh / 2 + 4, focusColor());
      for (int i = 0; i < bw; i++) {
        uint16_t c = mix565(accent, other, (float)i / bw);
        int inset = 0;
        int rr = bh / 2;
        if (i < rr) inset = rr - (int)sqrtf((float)(rr * rr - (rr - i) * (rr - i)));
        else if (i > bw - rr) inset = rr - (int)sqrtf((float)(rr * rr - (i - (bw - rr)) * (i - (bw - rr))));
        canvas.drawFastVLine(bx + i, by + inset, bh - 2 * inset, c);
      }
      canvas.fillCircle(bx + 30, by + bh / 2, 18, over(accent, WHITE, 0.25f));
      iconRocket(bx + 30, by + bh / 2, WHITE);
      txt("Level up your", bx + 56, by + bh / 2 - 9, F_SMALL, WHITE, textdatum_t::middle_left);
      txt("breathing game", bx + 56, by + bh / 2 + 8, F_SMALL, WHITE, textdatum_t::middle_left);
      iconChevrons(bx + bw - 30, by + bh / 2 - 7, WHITE);

      int ny = 280;
      if (focus == 1) box(rx - 4, ny - 4, rw + 8, 40, 20, focusColor());
      if (focus == 1) box(rx - 1, ny - 1, rw + 2, 34, 17, profileBgAt(ny));
      outline(rx, ny, rw, 32, 16, 2, p.header);
      txt("I'm not ready", rx + rw / 2, ny + 16, F_BODY, p.header, textdatum_t::middle_center);
    }

    if (dialog) {
      blendRect(0, 0, SW, SH, BLACK, 0.5f);
      int dw = DLG_W, dh = DLG_H, dx = dlgX(), dy = dlgY();
      uint16_t dbg = app.dark ? C565(0x2B2B33) : WHITE;
      uint16_t dfg = app.dark ? WHITE : C565(0x1E1E1E);
      box(dx, dy, dw, dh, 18, dbg);
      txt("Disconnect from Core Module?", dx + 20, dy + 18, F_BODY, dfg);
      wrapTxt(USE_TOUCH ? "You will need to tap the core to connect again." : "You will need to press A to connect again.", dx + 20, dy + 48, dw - 40, F_SMALL, dfg);
      // each button shows its key: X = cancel, Y = yes
      const char* keys[2] = {"X", "Y"};
      const char* opts[2] = {"Cancel", "Yes"};
      for (int i = 0; i < 2; i++) {
        int bx = dlgBtnX(i), by = dlgBtnY();
        bool sel = i == dialogSel;
        uint16_t fg = sel ? WHITE : over(dbg, dfg, 0.7f);
        if (sel) box(bx, by, DLG_BW, DLG_BH, DLG_BH / 2, over(dbg, MAROON, 0.85f));
        else outline(bx, by, DLG_BW, DLG_BH, DLG_BH / 2, 1, over(dbg, dfg, 0.35f));
        int kx = bx + 18, ky = by + DLG_BH / 2;
        canvas.fillCircle(kx, ky, 10, sel ? WHITE : over(dbg, dfg, 0.7f));
        txt(keys[i], kx, ky, F_SMALL, sel ? over(dbg, MAROON, 0.85f) : dbg, textdatum_t::middle_center);
        txt(opts[i], kx + 16, ky, F_BODY, fg, textdatum_t::middle_left);
      }
    }
  }
};
