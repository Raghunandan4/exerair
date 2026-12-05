// Drawing helpers: everything is drawn into a full-screen sprite (PSRAM) and pushed in dirty rectangles.
#pragma once
#include <math.h>
#include "display.h"
#include "theme.h"

static LGFX tft;
static LGFX_Sprite canvas(&tft);
static const int SW = 480, SH = 320;

// ---- fonts ----
#define F_TINY  (&fonts::Font0)
#define F_SMALL (&fonts::Font2)
#define F_BODYR (&fonts::FreeSans9pt7b)
#define F_BODY  (&fonts::FreeSansBold9pt7b)
#define F_MED   (&fonts::FreeSansBold12pt7b)
#define F_LARGE (&fonts::FreeSansBold18pt7b)
#define F_HUGE  (&fonts::FreeSansBold24pt7b)
#define M_SMALL (&fonts::FreeMonoBold9pt7b)
#define M_MED   (&fonts::FreeMonoBold12pt7b)
#define M_LARGE (&fonts::FreeMonoBold18pt7b)
#define M_HUGE  (&fonts::FreeMonoBold24pt7b)

typedef const lgfx::IFont* Font;

// ---- colour maths ----
inline uint16_t mix565(uint16_t a, uint16_t b, float t) {
  if (t <= 0) return a;
  if (t >= 1) return b;
  int ar = (a >> 11) & 31, ag = (a >> 5) & 63, ab = a & 31;
  int br = (b >> 11) & 31, bg = (b >> 5) & 63, bb = b & 31;
  int r = ar + (int)((br - ar) * t + 0.5f);
  int g = ag + (int)((bg - ag) * t + 0.5f);
  int bl = ab + (int)((bb - ab) * t + 0.5f);
  return (uint16_t)((r << 11) | (g << 5) | bl);
}
// Flutter-style "with_opacity(alpha, color)" over a known background
inline uint16_t over(uint16_t bg, uint16_t c, float alpha) { return mix565(bg, c, alpha); }

// ---- dirty rectangles ----
struct Rect { int x, y, w, h; };
static Rect g_dirty[8];
static int g_dirtyN = 0;
static bool g_dirtyAll = true;

inline void markAll() { g_dirtyAll = true; }
inline void mark(int x, int y, int w, int h) {
  if (g_dirtyAll) return;
  if (g_dirtyN >= 8) { g_dirtyAll = true; return; }
  g_dirty[g_dirtyN++] = {x, y, w, h};
}
inline void flush() {
  if (g_dirtyAll) {
    canvas.pushSprite(0, 0);
  } else {
    for (int i = 0; i < g_dirtyN; i++) {
      const Rect& r = g_dirty[i];
      tft.setClipRect(r.x, r.y, r.w, r.h);
      canvas.pushSprite(0, 0);
    }
    tft.clearClipRect();
  }
  g_dirtyAll = false;
  g_dirtyN = 0;
}

// The sprite stores 16-bit pixels; LovyanGFX normally keeps them byte-swapped for SPI.
// Checked once at boot so the manual blend below works either way.
static bool g_swapped = true;
inline void detectSwap() {
  canvas.drawPixel(0, 0, (uint16_t)0x1234);
  uint16_t raw = ((uint16_t*)canvas.getBuffer())[0];
  g_swapped = (raw != 0x1234);
}

// Translucent overlay (red hit flash) blended straight into the sprite buffer
inline void blendRect(int x, int y, int w, int h, uint16_t c, float a) {
  if (a <= 0.01f) return;
  if (x < 0) { w += x; x = 0; }
  if (y < 0) { h += y; y = 0; }
  if (x + w > SW) w = SW - x;
  if (y + h > SH) h = SH - y;
  uint16_t* buf = (uint16_t*)canvas.getBuffer();
  for (int j = 0; j < h; j++) {
    uint16_t* p = buf + (y + j) * SW + x;
    for (int i = 0; i < w; i++) {
      uint16_t v = g_swapped ? (uint16_t)((p[i] >> 8) | (p[i] << 8)) : p[i];
      v = mix565(v, c, a);
      p[i] = g_swapped ? (uint16_t)((v >> 8) | (v << 8)) : v;
    }
  }
}

// ---- shapes ----
inline void vgradient(int x, int y, int w, int h, uint16_t top, uint16_t bot) {
  if (top == bot) { canvas.fillRect(x, y, w, h, top); return; }
  for (int i = 0; i < h; i++) canvas.drawFastHLine(x, y + i, w, mix565(top, bot, h > 1 ? (float)i / (h - 1) : 0));
}

inline void box(int x, int y, int w, int h, int r, uint16_t fill, int bw = 0, uint16_t border = 0) {
  if (r > 0) canvas.fillRoundRect(x, y, w, h, r, fill);
  else canvas.fillRect(x, y, w, h, fill);
  for (int i = 0; i < bw; i++) {
    if (r > 0) canvas.drawRoundRect(x + i, y + i, w - 2 * i, h - 2 * i, r > i ? r - i : 0, border);
    else canvas.drawRect(x + i, y + i, w - 2 * i, h - 2 * i, border);
  }
}

inline void outline(int x, int y, int w, int h, int r, int bw, uint16_t border) {
  for (int i = 0; i < bw; i++) {
    if (r > 0) canvas.drawRoundRect(x + i, y + i, w - 2 * i, h - 2 * i, r > i ? r - i : 0, border);
    else canvas.drawRect(x + i, y + i, w - 2 * i, h - 2 * i, border);
  }
}

// Ring arc from 12 o'clock, clockwise, with round caps
inline void ringArc(int cx, int cy, int r, int stroke, float frac, uint16_t col) {
  if (frac <= 0.002f) return;
  if (frac > 1) frac = 1;
  int r0 = r - stroke / 2, r1 = r + stroke / 2;
  float a0 = 270.0f, a1 = 270.0f + 360.0f * frac;
  if (a1 <= 360.0f) {
    canvas.fillArc(cx, cy, r0, r1, a0, a1, col);
  } else {
    canvas.fillArc(cx, cy, r0, r1, a0, 360.0f, col);
    canvas.fillArc(cx, cy, r0, r1, 0.0f, a1 - 360.0f, col);
  }
  float rad = stroke / 2.0f;
  float e = (a1) * (float)M_PI / 180.0f;
  canvas.fillCircle(cx, cy - r, (int)rad, col);
  canvas.fillCircle(cx + (int)(cosf(e) * r), cy + (int)(sinf(e) * r), (int)rad, col);
}

// ---- text ----
inline void txt(const char* s, int x, int y, Font f, uint16_t col,
                textdatum_t d = textdatum_t::top_left, float size = 1.0f) {
  canvas.setFont(f);
  canvas.setTextSize(size);
  canvas.setTextDatum(d);
  canvas.setTextColor(col);
  canvas.drawString(s, x, y);
}
inline int txtW(const char* s, Font f, float size = 1.0f) {
  canvas.setFont(f);
  canvas.setTextSize(size);
  return canvas.textWidth(s);
}
inline int txtH(Font f, float size = 1.0f) {
  canvas.setFont(f);
  canvas.setTextSize(size);
  return canvas.fontHeight();
}

// Word-wrapped text; returns the height used
inline int wrapTxt(const char* s, int x, int y, int w, Font f, uint16_t col, int lineGap = 2,
                   bool center = false, bool draw = true) {
  canvas.setFont(f);
  canvas.setTextSize(1);
  int lh = canvas.fontHeight() + lineGap;
  char line[96] = "";
  char word[48];
  int yy = y;
  const char* p = s;
  while (*p) {
    int n = 0;
    while (*p == ' ') p++;
    while (*p && *p != ' ' && n < 47) word[n++] = *p++;
    word[n] = 0;
    if (!n) break;
    char trial[96];
    snprintf(trial, sizeof(trial), "%s%s%s", line, line[0] ? " " : "", word);
    if (line[0] && canvas.textWidth(trial) > w) {
      if (draw) txt(line, center ? x + w / 2 : x, yy, f, col, center ? textdatum_t::top_center : textdatum_t::top_left);
      yy += lh;
      snprintf(line, sizeof(line), "%s", word);
    } else {
      snprintf(line, sizeof(line), "%s", trial);
    }
  }
  if (line[0]) {
    if (draw) txt(line, center ? x + w / 2 : x, yy, f, col, center ? textdatum_t::top_center : textdatum_t::top_left);
    yy += lh;
  }
  return yy - y;
}

// ---- icons (simple vector stand-ins for the Material icons) ----
inline void iconBack(int x, int y, uint16_t c) {   // left arrow, 16 px
  for (int i = 0; i < 3; i++) {
    canvas.drawLine(x + 1, y + 8 + i - 1, x + 15, y + 8 + i - 1, c);
    canvas.drawLine(x + 1 + i, y + 8, x + 8 + i, y + 1, c);
    canvas.drawLine(x + 1 + i, y + 8, x + 8 + i, y + 15, c);
  }
}
inline void iconClose(int x, int y, uint16_t c) {
  for (int i = -1; i <= 1; i++) {
    canvas.drawLine(x + 2 + i, y + 2, x + 13 + i, y + 13, c);
    canvas.drawLine(x + 13 + i, y + 2, x + 2 + i, y + 13, c);
  }
}
inline void iconAir(int x, int y, int s, uint16_t c) {   // three breeze lines, s = size
  int t = s / 10 + 1;
  float u = s / 24.0f;
  canvas.fillRoundRect(x + (int)(2 * u), y + (int)(7 * u), (int)(14 * u), t, t / 2, c);
  canvas.fillRoundRect(x + (int)(2 * u), y + (int)(12 * u), (int)(18 * u), t, t / 2, c);
  canvas.fillRoundRect(x + (int)(2 * u), y + (int)(17 * u), (int)(11 * u), t, t / 2, c);
  canvas.fillArc(x + (int)(16 * u), y + (int)(4.5f * u), (int)(2.5f * u), (int)(2.5f * u) + t, 200, 450, c);
  canvas.fillArc(x + (int)(19 * u), y + (int)(14.5f * u), (int)(2.5f * u), (int)(2.5f * u) + t, -90, 160, c);
}
inline void iconGear(int cx, int cy, int r, uint16_t c, uint16_t hole) {
  for (int i = 0; i < 8; i++) {
    float a = i * (float)M_PI / 4;
    int tx = cx + (int)(cosf(a) * r * 0.95f), ty = cy + (int)(sinf(a) * r * 0.95f);
    canvas.fillCircle(tx, ty, r / 4 + 1, c);
  }
  canvas.fillCircle(cx, cy, (int)(r * 0.8f), c);
  canvas.fillCircle(cx, cy, (int)(r * 0.35f), hole);
}
// Half-dial gauge with a needle: (cx, cy) = centre of the dial's flat bottom, r = radius
inline void iconGauge(int cx, int cy, int r, uint16_t c, uint16_t bg) {
  int t = r / 4 > 2 ? r / 4 : 2;
  canvas.fillArc(cx, cy, r - t, r, 180.0f, 360.0f, c);
  canvas.fillCircle(cx - r + t / 2, cy, t / 2, c);   // round ends
  canvas.fillCircle(cx + r - t / 2, cy, t / 2, c);
  float a = 300.0f * (float)M_PI / 180.0f;           // needle at about 2/3 of the dial
  int nx = cx + (int)(cosf(a) * (r - t - 2)), ny = cy + (int)(sinf(a) * (r - t - 2));
  for (int i = -1; i <= 1; i++) canvas.drawLine(cx + i, cy, nx + i, ny, c);
  canvas.fillCircle(cx, cy, t / 2 + 2, c);
  canvas.fillCircle(cx, cy, t / 4 > 1 ? t / 4 : 1, bg);
}
inline void iconHeart(int cx, int cy, int s, uint16_t c, bool filled = true, uint16_t bg = 0) {
  int r = s / 4;
  canvas.fillCircle(cx - r, cy - r / 2, r, c);
  canvas.fillCircle(cx + r, cy - r / 2, r, c);
  canvas.fillTriangle(cx - 2 * r, cy - r / 3, cx + 2 * r, cy - r / 3, cx, cy + 2 * r - r / 3, c);
  if (!filled && r > 2) {
    int q = r - 2;
    canvas.fillCircle(cx - r, cy - r / 2, q, bg);
    canvas.fillCircle(cx + r, cy - r / 2, q, bg);
    canvas.fillTriangle(cx - 2 * r + 3, cy - r / 3, cx + 2 * r - 3, cy - r / 3, cx, cy + 2 * r - r / 3 - 3, bg);
  }
}
inline void iconTrophy(int cx, int cy, int s, uint16_t c) {
  int w = s * 6 / 10, h = s / 2;
  canvas.fillRoundRect(cx - w / 2, cy - s / 2, w, h, 3, c);
  canvas.fillArc(cx - w / 2, cy - s / 2 + h / 3, h / 4, h / 4 + 2, 90, 270, c);
  canvas.fillArc(cx + w / 2, cy - s / 2 + h / 3, h / 4, h / 4 + 2, 270, 450, c);
  canvas.fillRect(cx - 2, cy - s / 2 + h, 4, s / 5, c);
  canvas.fillRect(cx - w / 3, cy + s / 2 - s / 6, w * 2 / 3, s / 6, c);
}
inline void iconPad(int cx, int cy, int s, uint16_t c, uint16_t bg) {   // game controller
  int w = s, h = s * 6 / 10;
  canvas.fillRoundRect(cx - w / 2, cy - h / 2, w, h, h / 2, c);
  canvas.fillRect(cx - w / 3 - 1, cy - h / 6, 9, 3, bg);
  canvas.fillRect(cx - w / 3 + 2, cy - h / 6 - 3, 3, 9, bg);
  canvas.fillCircle(cx + w / 4, cy - h / 8, 2, bg);
  canvas.fillCircle(cx + w / 4 + 6, cy + h / 8, 2, bg);
}
inline void iconRocket(int cx, int cy, uint16_t c) {
  canvas.fillTriangle(cx + 9, cy - 9, cx - 3, cy - 5, cx + 5, cy + 3, c);
  canvas.fillTriangle(cx + 9, cy - 9, cx - 5, cy + 1, cx + 1, cy + 7, c);
  canvas.fillTriangle(cx - 4, cy - 2, cx - 9, cy - 1, cx - 5, cy + 3, c);
  canvas.fillTriangle(cx + 2, cy + 4, cx + 1, cy + 9, cx - 3, cy + 5, c);
  canvas.fillTriangle(cx - 6, cy + 6, cx - 9, cy + 9, cx - 3, cy + 8, c);
}
inline void iconChevrons(int x, int y, uint16_t c) {
  for (int k = 0; k < 2; k++)
    for (int i = 0; i < 3; i++) {
      canvas.drawLine(x + k * 8 + i, y, x + k * 8 + 6 + i, y + 7, c);
      canvas.drawLine(x + k * 8 + 6 + i, y + 7, x + k * 8 + i, y + 14, c);
    }
}
inline void iconCheck(int cx, int cy, uint16_t c) {
  for (int i = -1; i <= 1; i++) {
    canvas.drawLine(cx - 7, cy + i, cx - 2, cy + 5 + i, c);
    canvas.drawLine(cx - 2, cy + 5 + i, cx + 7, cy - 5 + i, c);
  }
}
inline void iconExclaim(int cx, int cy, uint16_t c) {
  canvas.fillRoundRect(cx - 2, cy - 9, 4, 12, 2, c);
  canvas.fillCircle(cx, cy + 7, 2, c);
}
inline void iconSmile(int cx, int cy, int r, uint16_t face, uint16_t ink) {
  canvas.fillCircle(cx, cy, r, face);
  canvas.fillCircle(cx - r / 3, cy - r / 4, r / 7 + 1, ink);
  canvas.fillCircle(cx + r / 3, cy - r / 4, r / 7 + 1, ink);
  canvas.fillArc(cx, cy + r / 8, r / 2, r / 2 + 3, 20, 160, ink);
}
inline void iconBolt(int cx, int cy, uint16_t c) {
  canvas.fillTriangle(cx + 3, cy - 8, cx - 5, cy + 1, cx + 1, cy + 1, c);
  canvas.fillTriangle(cx - 1, cy - 1, cx + 5, cy - 1, cx - 3, cy + 8, c);
}

// ExerAir core logo (core_logo.py), drawn on a 120 x 84 grid scaled to `size` wide, top-left at x, y
inline void coreLogo(int x, int y, float size) {
  float s = size / 120.0f;
  auto bx = [&](float px, float py, float w, float h, uint16_t col, float r) {
    canvas.fillRoundRect(x + (int)(px * s), y + (int)(py * s), (int)(w * s), (int)(h * s), (int)(r * s), col);
  };
  bx(0, 20, 28, 46, C565(0x17171C), 13);
  bx(92, 20, 28, 46, C565(0x17171C), 13);
  bx(106, 37, 9, 9, C565(0x3A3A44), 5);
  bx(18, 22, 84, 58, C565(0x2B2B33), 8);
  // top face gradient (#A5A5BD -> #7B7B97)
  int tx = x + (int)(18 * s), ty = y + (int)(6 * s), tw = (int)(84 * s), th = (int)(30 * s);
  for (int i = 0; i < th; i++)
    canvas.drawFastHLine(tx + (i < 3 ? 3 - i : 0), ty + i, tw - (i < 3 ? 2 * (3 - i) : 0),
                         mix565(C565(0xA5A5BD), C565(0x7B7B97), (float)i / th));
  bx(34, 44, 52, 26, WHITE, 7);
  float b = 3 * s < 1.5f ? 1.5f / s : 3;
  bx(34 + b, 44 + b, 52 - 2 * b, 26 - 2 * b, C565(0x1D1D24), 6);
  bx(39, 53, 8, 8, WHITE, 4);
  bx(73, 53, 8, 8, WHITE, 4);
  const float pins[4] = {50, 56, 64, 70};
  for (float px : pins) bx(px, 49, 3, 15, C565(0xC8693B), 1);
}
