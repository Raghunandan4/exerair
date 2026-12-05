// Pre-game loading intro (arcade-styled). It hands over to BreathYaw (screen_breathyaw.h).
#pragma once
#include "app.h"

inline void topBar(bool close, const char* label, uint16_t col) {
  if (close) iconClose(14, 10, WHITE);
  else iconBack(14, 10, WHITE);
  txt(label, 40, 18, M_SMALL, col, textdatum_t::middle_left);
}

// Small pictograms for the intro highlight cards
inline void hiIcon(int kind, int cx, int cy, uint16_t c, uint16_t bg) {
  switch (kind) {
    case 0:  // last session (clock)
      canvas.fillArc(cx, cy, 10, 13, 0, 360, c);
      canvas.fillRect(cx - 1, cy - 8, 3, 9, c);
      canvas.fillRect(cx - 1, cy - 1, 7, 3, c);
      break;
    case 1:  // personal best (medal)
      canvas.fillTriangle(cx - 8, cy - 14, cx - 2, cy - 14, cx, cy - 2, c);
      canvas.fillTriangle(cx + 8, cy - 14, cx + 2, cy - 14, cx, cy - 2, c);
      canvas.fillCircle(cx, cy + 4, 9, c);
      canvas.fillCircle(cx, cy + 4, 5, bg);
      break;
    case 2:  // today (calendar)
      box(cx - 12, cy - 10, 24, 22, 3, c);
      canvas.fillRect(cx - 9, cy - 3, 18, 12, bg);
      canvas.fillRect(cx - 7, cy - 1, 6, 5, c);
      break;
    default:  // core module
      coreLogo(cx - 15, cy - 11, 30);
      break;
  }
}

// ======================================================================
// Intro: highlights drop in, then READY!
// ======================================================================
struct IntroScreen : Screen {
  uint32_t t0 = 0;
  static const int SEGS = 20, CARDS = 4, PER = SEGS / CARDS;
  static const uint32_t T_START = 500, T_CARD = PER * 120 + 450;
  char title[CARDS][24], value[CARDS][24], sub[CARDS][40];

  void enter(uint32_t now) override {
    t0 = now;
    const ModeStats& m = app.st[app.mode];
    const char* name = isMip() ? "INHALE" : "EXHALE";
    snprintf(title[0], 24, "LAST %s SESSION", name);
    if (m.hasLast) {
      snprintf(value[0], 24, "%d reps", m.lastReps);
      snprintf(sub[0], 40, "Peak %d cmH2O", m.lastPeak);
    } else {
      snprintf(value[0], 24, "No sessions yet");
      snprintf(sub[0], 40, "Today sets the first one");
    }
    snprintf(title[1], 24, "PERSONAL BEST");
    if (m.best > 0) { snprintf(value[1], 24, "%d cmH2O", m.best); snprintf(sub[1], 40, "Since power-on"); }
    else { snprintf(value[1], 24, "-"); snprintf(sub[1], 40, "Your first session sets it"); }
    snprintf(title[2], 24, "TODAY");
    int pct = 100 * m.reps / DAILY_GOAL_REPS;
    snprintf(value[2], 24, "%d / %d reps", m.reps, DAILY_GOAL_REPS);
    snprintf(sub[2], 40, "%d%% of your daily goal", pct > 100 ? 100 : pct);
    snprintf(title[3], 24, "CORE MODULE");
    snprintf(value[3], 24, app.linkConnected ? "Connected" : "Not connected");
    snprintf(sub[3], 40, coreLinked() ? "ExerAir Core" : "ExerAir Core (demo)");
  }

  void onKey(Key k, uint32_t now) override {
    if (k == K_B) go(S_HOME);
    else if (k == K_A) go(S_GAME);   // skip
  }

  void onTap(int x, int y, uint32_t now) override {
    if (inR(x, y, 0, 0, 160, 36)) go(S_HOME);   // close (X)
    else go(S_GAME);                             // tap anywhere else to skip
  }

  uint32_t endLoading() const { return T_START + CARDS * T_CARD; }

  bool update(uint32_t now) override {
    uint32_t t = now - t0;
    if (t > endLoading() + 600 + 50 + 700 + 200 + 600) go(S_GAME);
    markAll();
    return true;
  }

  void draw(uint32_t now) override {
    uint32_t t = now - t0;
    uint16_t accent = arcadeAccent();
    arcadeBg();
    char lbl[24];
    snprintf(lbl, sizeof lbl, "%s TRAINING", modeShort());
    topBar(true, lbl, accent);

    uint32_t readyAt = endLoading() + 600;
    if (t < readyAt) {
      txt(t >= endLoading() ? "ALL SET" : "GAME LOADING", 18, 42, M_LARGE, A_AMBER);
      int segW = (SW - 36 - (SEGS - 1) * 3) / SEGS;
      for (int i = 0; i < SEGS; i++) {
        int c = i / PER, j = i % PER;
        uint32_t on = T_START + c * T_CARD + j * 120;
        canvas.fillRect(18 + i * (segW + 3), 82, segW, 12, t >= on ? accent : A_DIM_BLOCK);
      }
      int cw = (SW - 36 - 10) / 2, ch = 92;
      for (int c = 0; c < CARDS; c++) {
        uint32_t st = T_START + c * T_CARD;
        if (t < st) continue;
        float k = bounceOut((t - st) / 800.0f);
        int x = 18 + (c % 2) * (cw + 10);
        int y = 106 + (c / 2) * (ch + 10);
        y -= (int)((1 - k) * 6 * ch);
        box(x, y, cw, ch, 4, A_CARD, 2, accent);
        hiIcon(c, x + 28, y + ch / 2, accent, A_CARD);
        txt(title[c], x + 54, y + 10, F_SMALL, A_DIM);
        Font vf = txtW(value[c], M_SMALL) > cw - 62 ? F_BODY : M_SMALL;
        txt(value[c], x + 54, y + 30, vf, WHITE);
        wrapTxt(sub[c], x + 54, y + 56, cw - 62, F_SMALL, A_DIM, 0);
      }
    } else {
      uint32_t rt = t - readyAt;
      float s;
      if (rt < 50) s = 0.4f;
      else if (rt < 750) s = 0.4f + 0.6f * easeOutBack((rt - 50) / 450.0f);
      else if (rt < 950) s = 1.0f + 0.12f * easeOutBack((rt - 750) / 450.0f);
      else s = 1.0f + 0.12f * (1 - easeOutBack((rt - 950) / 450.0f));
      txt("READY!", SW / 2, 130, M_HUGE, A_AMBER, textdatum_t::middle_center, 1.5f * s);
      char m[24];
      snprintf(m, sizeof m, "%s MODE", modeWord());
      txt(m, SW / 2, 200, M_MED, accent, textdatum_t::top_center);
      txt("Entering the arena...", SW / 2, 236, F_SMALL, A_DIM, textdatum_t::top_center);
    }
  }
};

