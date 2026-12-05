// Minimal software renderer: draws into a 240x160 RGB565 frame buffer.
#pragma once
#include <stdint.h>
#include "assets_gfx.h"
#include "config.h"

#define RGB565(r, g, b) ((uint16_t)((((r) >> 3) << 11) | (((g) >> 2) << 5) | ((b) >> 3)))

void gfx_target(uint16_t* fb);                                  // frame buffer to draw into
void gfx_blit(const Img& im, int x, int y, bool hflip = false); // x,y = top-left of the full frame
void gfx_blit_loop_x(const Img& im, int scroll_x);              // horizontally looping background layer
void gfx_fill(int x, int y, int w, int h, uint16_t color);
void gfx_dim(int x, int y, int w, int h);                       // darken a rectangle to 50%
void gfx_frame(int x, int y, int w, int h, uint16_t color);     // 1 px outline
int gfx_text_width(const char* s, int scale = 1);
void gfx_text(int x, int y, const char* s, uint16_t color, int scale = 1);
void gfx_text_shadow(int x, int y, const char* s, uint16_t color, int scale = 1);
void gfx_text_center(int y, const char* s, uint16_t color, int scale = 1);  // centred, with shadow
