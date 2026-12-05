#include "gfx.h"
#include <string.h>

static uint16_t* g_fb = nullptr;

void gfx_target(uint16_t* fb) { g_fb = fb; }

void gfx_blit(const Img& im, int x, int y, bool hflip) {
    // position of the trimmed pixel block on screen
    int dx = x + (hflip ? (int)im.fw - im.ox - (int)im.w : im.ox);
    int dy = y + im.oy;
    int x0 = dx < 0 ? -dx : 0;
    int y0 = dy < 0 ? -dy : 0;
    int x1 = dx + im.w > SCREEN_W ? SCREEN_W - dx : im.w;
    int y1 = dy + im.h > SCREEN_H ? SCREEN_H - dy : im.h;
    if (x0 >= x1 || y0 >= y1) return;
    const uint16_t* pal = im.pal;
    for (int row = y0; row < y1; row++) {
        const uint8_t* src = im.px + row * im.w;
        uint16_t* dst = g_fb + (dy + row) * SCREEN_W + dx;
        if (!hflip) {
            for (int col = x0; col < x1; col++) {
                uint8_t c = src[col];
                if (c) dst[col] = pal[c];
            }
        } else {
            for (int col = x0; col < x1; col++) {
                uint8_t c = src[im.w - 1 - col];
                if (c) dst[col] = pal[c];
            }
        }
    }
}

void gfx_blit_loop_x(const Img& im, int scroll_x) {
    int fw = im.fw;
    int off = scroll_x % fw;
    if (off < 0) off += fw;
    for (int x = -off; x < SCREEN_W; x += fw) gfx_blit(im, x, 0);
}

void gfx_fill(int x, int y, int w, int h, uint16_t color) {
    if (x < 0) { w += x; x = 0; }
    if (y < 0) { h += y; y = 0; }
    if (x + w > SCREEN_W) w = SCREEN_W - x;
    if (y + h > SCREEN_H) h = SCREEN_H - y;
    if (w <= 0 || h <= 0) return;
    for (int row = 0; row < h; row++) {
        uint16_t* dst = g_fb + (y + row) * SCREEN_W + x;
        for (int col = 0; col < w; col++) dst[col] = color;
    }
}

void gfx_dim(int x, int y, int w, int h) {
    if (x < 0) { w += x; x = 0; }
    if (y < 0) { h += y; y = 0; }
    if (x + w > SCREEN_W) w = SCREEN_W - x;
    if (y + h > SCREEN_H) h = SCREEN_H - y;
    if (w <= 0 || h <= 0) return;
    for (int row = 0; row < h; row++) {
        uint16_t* dst = g_fb + (y + row) * SCREEN_W + x;
        for (int col = 0; col < w; col++) dst[col] = (dst[col] >> 1) & 0x7BEF;
    }
}

void gfx_frame(int x, int y, int w, int h, uint16_t color) {
    gfx_fill(x, y, w, 1, color);
    gfx_fill(x, y + h - 1, w, 1, color);
    gfx_fill(x, y, 1, h, color);
    gfx_fill(x + w - 1, y, 1, h, color);
}

int gfx_text_width(const char* s, int scale) {
    int n = (int)strlen(s);
    return n ? (n * 6 - 1) * scale : 0;
}

void gfx_text(int x, int y, const char* s, uint16_t color, int scale) {
    for (; *s; s++, x += 6 * scale) {
        int ch = (unsigned char)*s;
        if (ch >= 'a' && ch <= 'z') ch -= 32;       // the font is upper-case only
        if (ch < 32 || ch > 95) continue;
        const uint8_t* g = FONT_5X7 + (ch - 32) * 7;
        for (int row = 0; row < 7; row++) {
            uint8_t bits = g[row];
            if (!bits) continue;
            for (int col = 0; col < 5; col++)
                if (bits & (0x10 >> col)) gfx_fill(x + col * scale, y + row * scale, scale, scale, color);
        }
    }
}

void gfx_text_shadow(int x, int y, const char* s, uint16_t color, int scale) {
    gfx_text(x + scale, y + scale, s, RGB565(32, 16, 24), scale);
    gfx_text(x, y, s, color, scale);
}

void gfx_text_center(int y, const char* s, uint16_t color, int scale) {
    gfx_text_shadow((SCREEN_W - gfx_text_width(s, scale)) / 2, y, s, color, scale);
}
