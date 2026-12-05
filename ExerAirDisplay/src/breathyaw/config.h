// BreathYaw tunables. Everything a therapist or developer is likely to adjust lives here.
#pragma once

// ---- screen -------------------------------------------------------------
#define SCREEN_W 240
#define SCREEN_H 160
#define TILE 16
#define TICKS_PER_SEC 60          // game logic rate; rendering can be slower

// ---- breath input ----------------------------------------------------------
// Pressures are in cmH2O. Positive = breathing out (MEP), negative = breathing in (MIP).
#define BREATH_DEFAULT_TARGET 15.0f   // used until the core reports its MEP/MIP setting

// ---- level targets (cmH2O) ----
// Manual levels tier ladder: T1 = 5 15 35 55 75, T2 = 90 120 150 175 190.
// Level 1's target is the first step ABOVE the baseline (the first step, 5, without a baseline).
// After a level is cleared, the next target is the first step above the LOWEST reading that beat
// the target in that level (target 15, lowest reading above 15 was 37 -> next target 55, skipping
// 35). No reading above the target: one step up. The last step (190) stays. The level target is
// the target the breath detector uses, so it replaces the core's MEP / MIP setting while playing.
#define TARGET_TIERS { 5, 15, 35, 55, 75, 90, 120, 150, 175, 190 }
#define TARGET_TIER_COUNT 10
// Readings for button play: a jump (A) reads target+1 .. target+TARGET_JUMP_RANGE,
// a small hop (UP) reads below the target (at most TARGET_JUMP_RANGE under it, never under 1).
#define TARGET_JUMP_RANGE 30
#define TARGET_GLOW_TICKS 36            // how long a bar glows after it changes (60 ticks = 1 s)
#define BREATH_MIN_START 2.0f         // never trigger below this, whatever the target is
#define BREATH_START_FRACTION 0.25f   // a breath "starts" at 25% of the target pressure
#define BREATH_RELEASE_FRACTION 0.15f // ...and "ends" when it drops under 15%
#define BREATH_FULL_FRACTION 0.90f    // 90% of target already counts as a full-strength breath
#define BREATH_MIN_INTERVAL_TICKS 45  // at least 0.75 s between jump triggers (anti-hyperventilation)

// ---- pacing ----------------------------------------------------------------
#define REST_SECONDS 8                // rest at the water trough (the confirm button skips it)
#define START_HEARTS 3

// ---- hero physics (pixels per tick, 60 ticks per second) ------------------------
#define HERO_ACCEL 0.11f
#define HERO_FRICTION 0.14f
#define HERO_MAX_SPEED 1.5f
#define JUMP_V0 3.4f                  // take-off speed
#define GRAVITY_FALL 0.26f            // normal gravity
#define JUMP_HEIGHT_MIN 22.0f         // px: a short puff (or a key tap) gives this hop
#define JUMP_HEIGHT_MAX 52.0f         // px: a full-strength breath held to the top of the jump
                                      // (3 stacked hay blocks = 48 px, so they need about 90% effort)
#define JUMP_BOOST 1.35f               // golden horseshoe: jumps are this much higher
#define MAX_FALL_SPEED 4.0f
// UP button: a tiny hop that can never clear anything. Only allowed from solid ground (no
// coyote time), with its own heavier gravity so it is over in about 7 ticks.
//   - HOP_HEIGHT 5.5 tops out at ~4.2 px in practice (6 game ticks of steps), under the ~5 px
//     where the horse could land on a tumbleweed (12 px tall; a stomp needs the hooves within
//     7 px of its top). Hay blocks (16 px) and cacti (21 px) are far out of reach.
//   - 7 ticks at full speed is ~10 px of travel; no pit can be crossed with it.
//   Checked headless against every pit, hay block and monster at every press timing. At 7.0 a
//   hop can stomp a tumbleweed, so keep it at 6.0 or less.
#define HOP_HEIGHT 5.5f
#define HOP_GRAVITY 0.65f
#define STOMP_BOUNCE 2.7f

// ---- audio -----------------------------------------------------------------
#define AUDIO_RATE 22050
#define MUSIC_GAIN 150                // 0..256
#define SFX_GAIN 230                  // 0..256
