// BreathYaw game core. Platform-independent: no SDL, no Arduino.
//
// A front end does three things:
//   1. call game_tick() 60 times per second with the current inputs,
//   2. call game_render() into a 240x160 RGB565 buffer and show it,
//   3. call audio_render() from its audio thread (see audio.h).
#pragma once
#include <stdint.h>
#include "config.h"

struct GameInput {
    // buttons (true while held)
    bool left = false, right = false;
    bool up = false;             // small hop while playing; menu up
    bool down = false;           // menu down
    bool a = false;              // jump: stands in for a breath in the current training mode
    bool b = false;              // breathe in (jump) for front ends that want it; the display unit leaves it off
    bool confirm = false;        // A on the display unit, Enter on a PC: start, select, continue
    bool back = false;           // B on the display unit, Esc on a PC: pause, back, cancel
    // ExerAir core (leave at defaults when there is no core)
    bool core_connected = false;  // the core is streaming SENSOR packets
    float pressure = 0;           // cmH2O: + exhale, - inhale
    float target_exhale = 0;      // core's MEP setting in cmH2O, 0 = unknown
    float target_inhale = 0;      // core's MIP setting in cmH2O (positive), 0 = unknown
    uint8_t active_mode = 0;      // 0 none, 1 MEP training, 2 MIP training
};

struct GameResult {      // one finished level, for the core's session log
    uint8_t level;       // 1-based
    uint32_t score;
    uint16_t duration_s;
    float peak_pressure; // cmH2O, largest magnitude seen (signed)
    uint16_t breaths;
};

void game_init();
void game_tick(const GameInput& in);
void game_render(uint16_t* framebuffer);       // SCREEN_W * SCREEN_H pixels, RGB565
bool game_take_result(GameResult* out);        // true once after each completed level

// ExerAir display unit hooks (the dashboard UI runs the game from its training flow)
bool game_take_exit();                 // true once after the player chose EXIT (pause menu) or pressed back on the title

// Level targets (see TARGET_TIERS in config.h). Call after game_init().
//   baseline: the latest reading from the display's Baseline page in cmH2O, or -1 if none was taken.
//   Level 1 gets the first tier above it (5 without one). Each next level gets the first tier above
//   the lowest reading that beat the previous level's target (one tier up if none did).
void game_set_baseline(int baseline_cmh2o);
void game_set_seed(uint32_t seed);     // for the readings made up during button play
int game_target();                     // the current level's target, cmH2O
// One reading per jump, oldest first. full = true for a jump (A or a real breath), false for the
// small hop (UP). Button jumps get a made-up reading above the target, hops one below it; a real
// breath from the core reports its measured peak when the breath ends.
bool game_take_breath(int* cmh2o, bool* full);
void game_set_breath_mode(int mode);   // 0 auto, 1 out + in, 2 out only, 3 in only

// What the buttons are called on this platform, for on-screen prompts.
// Defaults suit the display unit: confirm "A", back "B", jump "A".
void game_set_labels(const char* confirm_name, const char* back_name, const char* jump_name);

// ---- hooks for the automated test (test/headless.cpp) ----
struct GameDebug {
    int state;            // 0 title, 1 intro, 2 play, 3 pause, 4 rest, 5 try again, 6 complete, 7 ending, 8 link lost
    int level;            // 0-based
    float hero_x, hero_y, hero_vx, hero_vy;
    bool on_ground;
    int hearts, gold;
    bool iron, golden;    // horseshoe power-ups currently held
    uint32_t score;
    int map_w;            // level width in tiles
};
void game_debug(GameDebug* out);
void game_debug_damage();                       // lose a heart, as if falling into a pit
void game_debug_give(int powerup);              // 1 = iron horseshoe, 2 = golden horseshoe
bool game_debug_drop_on_enemy(bool cactus);     // put the hero just above the nearest cactus / tumbleweed
int game_debug_enemy_count(bool cactus);        // enemies of that kind still alive
void game_debug_load_level(int index);           // jump straight into a level (0-based)
int game_debug_open_powerup_crates();           // pop every horseshoe crate; returns how many
int game_debug_items_within_reach();            // horseshoes that have come to rest near ground level
int game_debug_tile(int tx, int ty);            // 0 air, 1 solid, 2 one-way plank
bool game_debug_enemy_near(float x0, float x1, float* ex, float* ey);
