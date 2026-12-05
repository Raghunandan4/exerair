// Turns a pressure signal into breath events for the game.
#pragma once
#include <stdint.h>

enum BreathMode : uint8_t { BREATH_BOTH = 0, BREATH_EXHALE_ONLY = 1, BREATH_INHALE_ONLY = 2 };

struct BreathConfig {
    float target_exhale;  // cmH2O, positive
    float target_inhale;  // cmH2O, positive
    BreathMode mode;
};

struct Breath {
    bool active = false;   // a breath is in progress
    bool started = false;  // true only on the tick a new breath begins
    int8_t dir = 0;        // +1 exhale, -1 inhale (valid while active)
    float effort = 0;      // 0..1, how close the pressure is to the target (1 = full strength)
    float level = 0;       // same as effort but not clamped at 1 and shown even when inactive (for the HUD)
    int8_t level_dir = 0;  // direction of the current pressure, even below the start threshold

    // session statistics
    uint16_t count_exhale = 0, count_inhale = 0;
    float peak_exhale = 0, peak_inhale = 0;

    void reset_stats();
    void cancel();                                       // forget the breath in progress (pause, menus)
    void hold_until_release() { need_release_ = true; }  // the pressure must drop before a new breath counts
    // Once per game tick. With armed = false the meter values are still tracked but no breath can start.
    void update(float pressure, const BreathConfig& c, bool armed = true);

private:
    int cooldown_ = 0;
    bool need_release_ = false;  // after cancel(): wait for the pressure to drop before a new breath counts
};
