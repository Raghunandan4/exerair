// Colours and age-group styles - ported from ui/theme/profiles.py and the arcade screens
#pragma once
#include <stdint.h>

constexpr uint16_t C565(uint32_t hex) {
  return (uint16_t)((((hex >> 16) & 0xF8) << 8) | (((hex >> 8) & 0xFC) << 3) | ((hex & 0xFF) >> 3));
}

// ---- brand ----
constexpr uint16_t MAROON = C565(0x8C1D40);
constexpr uint16_t MAROON_DARK = C565(0x4A0E22);
constexpr uint16_t GOLD = C565(0xFFC627);
constexpr uint16_t WHITE = C565(0xFFFFFF);
constexpr uint16_t BLACK = C565(0x000000);

// ---- arcade screens (intro, menu, countdown, game, results) ----
constexpr uint16_t A_BG_TOP = C565(0x0D0204);
constexpr uint16_t A_BG_BOT = C565(0x2A0508);
constexpr uint16_t A_AMBER = C565(0xFFC627);
constexpr uint16_t A_DIM = C565(0xC9A0A0);
constexpr uint16_t A_DIM_BLOCK = C565(0x3A1014);
constexpr uint16_t A_CARD = C565(0x1A0A0C);
constexpr uint16_t A_EDGE = C565(0x6B5A2B);
constexpr uint16_t A_GOLD = C565(0xE8D9A8);
constexpr uint16_t A_PANEL = C565(0x0F0F12);
constexpr uint16_t A_BLOOD = C565(0xB3261E);
constexpr uint16_t A_RED = C565(0xB3121B);
constexpr uint16_t A_SHADOW = C565(0x7A0A12);
constexpr uint16_t A_SKY = C565(0x3A0A10);
constexpr uint16_t A_BTN_EDGE = C565(0x7A5200);
constexpr uint16_t A_GREEN = C565(0x7CFFB2);
constexpr uint16_t A_PINK = C565(0xFF8A80);
constexpr uint16_t MIP_ARCADE = C565(0xFF5E3A);
constexpr uint16_t MEP_ARCADE = C565(0x27E0FF);

enum Band : uint8_t { BAND_CHILD, BAND_ADULT, BAND_SENIOR };

struct Profile {
  const char* name;
  float textScale;
  bool rings;            // false = bars (senior)
  uint16_t bgTop, bgBot; // equal = solid
  uint16_t card;
  bool hasBorder;
  uint16_t border;
  uint16_t text, muted, header;
  uint16_t mip, mep;
  bool filledTiles;
  uint16_t tile[4];      // filled tile colours (child) or icon accents
  bool grid;
  uint8_t radius;
  bool mascot;
  const char* greeting;
  const char* subtitle;
  const char* mipLabel;
  const char* mepLabel;
};

// [band][dark]
static const Profile PROFILES[3][2] = {
  {  // child
    {"Child", 1.1f, true, C565(0x7C4DFF), C565(0x1C6FE0), C565(0xFFFFFF), false, 0,
     C565(0x2B1B4D), C565(0x6B5B8C), C565(0xFFFFFF), C565(0xE8317F), C565(0x00998F),
     true, {C565(0xFF8A00), C565(0x00B3A6), C565(0x2DB84D), C565(0xFF4FA3)}, true, 20, true,
     "Hey there!", "Blow, breathe, win stars!", "Breathe in", "Breathe out"},
    {"Child", 1.1f, true, C565(0x1B1145), C565(0x0B3A5B), C565(0x2A1F63), false, 0,
     C565(0xFFFFFF), C565(0xC6BDF2), C565(0xFFFFFF), C565(0xFF6FB5), C565(0x2DE0D2),
     true, {C565(0xE67300), C565(0x008F86), C565(0x23963D), C565(0xD63384)}, true, 20, true,
     "Hey there!", "Blow, breathe, win stars!", "Breathe in", "Breathe out"},
  },
  {  // adult
    {"Adult", 1.0f, true, C565(0xEEF3FF), C565(0xDCE6FF), C565(0xFFFFFF), true, C565(0xD3DDF5),
     C565(0x0B1020), C565(0x4A5878), C565(0x0B1020), C565(0xE8431A), C565(0x0077B6),
     false, {C565(0xE8431A), C565(0x0077B6), C565(0xB7791F), C565(0x6D4AFF)}, true, 14, false,
     "Hi there", "Your session at a glance.", "Inhale - MIP", "Exhale - MEP"},
    {"Adult", 1.0f, true, C565(0x0B0D14), C565(0x1A1F3A), C565(0x1B2033), true, C565(0x2A3050),
     C565(0xFFFFFF), C565(0x9AA3C0), C565(0xFFFFFF), C565(0xFF5E3A), C565(0x27E0FF),
     false, {C565(0xFF5E3A), C565(0x27E0FF), C565(0xFFC627), C565(0xB388FF)}, true, 14, false,
     "Hi there", "Your session at a glance.", "Inhale - MIP", "Exhale - MEP"},
  },
  {  // senior
    {"Senior", 1.3f, false, C565(0xFFFFFF), C565(0xFFFFFF), C565(0xF4F1EE), false, 0,
     C565(0x000000), C565(0x333333), C565(0x8C1D40), C565(0xB3412A), C565(0x1F6F8B),
     false, {C565(0xB3412A), C565(0x1F6F8B), C565(0x8C1D40), C565(0x8C1D40)}, false, 10, false,
     "Good day", "Today's breathing goals.", "Breathe in (MIP)", "Breathe out (MEP)"},
    {"Senior", 1.3f, false, C565(0x101114), C565(0x101114), C565(0x1E2024), false, 0,
     C565(0xFFFFFF), C565(0xD0D3D9), C565(0xFFD479), C565(0xFF8A65), C565(0x4FC3F7),
     false, {C565(0xFF8A65), C565(0x4FC3F7), C565(0xFFD479), C565(0xFFD479)}, false, 10, false,
     "Good day", "Today's breathing goals.", "Breathe in (MIP)", "Breathe out (MEP)"},
  },
};
