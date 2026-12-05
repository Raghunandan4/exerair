// BreathYaw - breath-controlled Wild West platformer for the ExerAir display unit.
#include "game.h"
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "assets_gfx.h"
#include "audio.h"
#include "breath.h"
#include "gfx.h"
#include "levels.h"

static bool g_exit_requested = false;

namespace {

// ------------------------------------------------------------------ types
enum State { ST_TITLE, ST_INTRO, ST_PLAY, ST_PAUSE, ST_REST, ST_TRY_AGAIN, ST_COMPLETE, ST_ENDING, ST_LINK_LOST };
enum : uint8_t { T_AIR, T_GROUND, T_HAY, T_CRATE_GOLD, T_CRATE_IRON, T_CRATE_GOLDEN, T_CRATE_HEART, T_CRATE_USED,
                 T_PLANK, T_GOLD, T_ROCK, T_BARREL, T_SKULL, T_FENCE };
enum { E_NONE, E_CACTUS, E_TUMBLE };
enum { ES_WAITING, ES_ALIVE, ES_SQUASHED, ES_FALLING };
enum { IT_NONE, IT_HEART, IT_IRON, IT_GOLDEN, IT_GOLDPOP };
enum { MODE_AUTO, MODE_BOTH, MODE_EXHALE, MODE_INHALE };

const int MAP_W_MAX = 400;
const int HB_W = 18, HB_H = 26;       // hero hit box
const int HERO_SPR_DX = 7, HERO_SPR_DY = 5;  // sprite origin relative to the hit box
const int MAX_ENEMIES = 40, MAX_ITEMS = 8, MAX_PARTICLES = 24, MAX_FLOATS = 6, MAX_CHECKPOINTS = 8;

struct Body {
    float x, y, vx, vy;
    int w, h;
    bool on_ground, hit_wall, hit_head;
    int head_tx, head_ty;
};
struct Hero {
    Body b;
    int8_t face;
    int hearts;
    bool iron;             // iron horseshoe: can stomp cactus monsters
    bool golden;           // golden horseshoe: higher jumps
    int invuln, stun;
    bool hold;             // breath is still powering the current jump
    bool hop;              // in the air from a small UP-button hop (uses HOP_GRAVITY)
    float jump_y0;         // height the current jump started from
    float peak_effort;     // strongest effort seen during the current jump
    int jump_buffer, coyote;
    int air_t, land_t;
};
struct Enemy { uint8_t type, st; Body b; int8_t dir; int t; };
struct Item {
    uint8_t type;
    float x, y;        // sprite top-left
    int rise;          // ticks left rising out of the crate
    int t;
    float vx, vy;      // after rising, a horseshoe slides off the crate and drops to the ground
    float top0;        // height it started sliding from
    bool resting;      // has landed where the horse can reach it
    bool on_ground;
};
struct Particle { const Anim* anim; float x, y, vx, vy; uint8_t tpf; uint16_t t; bool flip; };
struct FloatText { float x, y; int t; int value; };
struct Options { int target; int mode; bool autorun; };

uint8_t g_map[LEVEL_ROWS][MAP_W_MAX];
int g_map_w;

struct Game {
    State state;
    int st_t;                 // ticks in the current state
    uint32_t tick;
    int level;
    GameInput prev;
    Options opt;
    Breath breath;
    BreathConfig bcfg;
    float sim_pressure;       // pressure faked from buttons / keys
    bool core_seen;           // the core was streaming during this level
    bool core_now;
    bool core_targets;
    bool sim_now;             // this tick's pressure comes from the buttons, not the core
    bool breath_sim;          // the latest breath was started by the buttons

    // level targets and readings (TARGET_TIERS)
    int tier0;                // tier of level 1 (from the baseline)
    int tier;                 // tier of the current level
    uint32_t rng;
    int rec_lo, rec_hi, rec_cur;           // lowest / highest / latest reading this level (0 = none yet)
    int rec_lo_above;                      // lowest reading ABOVE the target this level (0 = none): sets the next target
    int glow_lo, glow_hi, glow_cur;        // ticks left of each bar's glow
    int lvl_full;                          // full jumps this level
    float bpeak;                           // peak of the real breath in progress
    bool real_pending;                     // a real breath made a jump: report its peak when it ends
    struct { int v; bool full; } evq[8];
    int evq_n;

    Hero hero;
    float cam;
    Enemy enemies[MAX_ENEMIES];
    Item items[MAX_ITEMS];
    Particle parts[MAX_PARTICLES];
    FloatText floats[MAX_FLOATS];
    int cp_tx[MAX_CHECKPOINTS], cp_row[MAX_CHECKPOINTS];
    bool cp_used[MAX_CHECKPOINTS];
    int ncp;
    int goal_tx, goal_row;
    float spawn_x, spawn_y;
    int bump_tx, bump_ty, bump_t;

    uint32_t score;
    int gold, gold_total;
    uint32_t level_ticks;
    bool rest_healed;
    int menu_sel;
    const char* msg;          // short banner under the HUD
    int msg_t;
    float title_scroll;
    int music;                // ClipId currently on the music channel, -1 = none
    bool result_ready;
    GameResult result;
};

Game g;

// Everything that is rewound when the last heart is lost: the level as it was at the start,
// or at the water trough once that has been reached.
struct Snapshot {
    uint8_t map[LEVEL_ROWS][MAP_W_MAX];
    Enemy enemies[MAX_ENEMIES];
    Item items[MAX_ITEMS];
    uint32_t score;
    int gold;
    bool iron, golden;
};
Snapshot g_snap;
uint32_t g_level_start_score;
const char* g_confirm_name = "A";
const char* g_back_name = "B";
const char* g_jump_name = "A";

// ------------------------------------------------------------------ helpers
inline uint8_t tile(int tx, int ty) {
    if (tx < 0 || tx >= g_map_w || ty < 0 || ty >= LEVEL_ROWS) return T_AIR;
    return g_map[ty][tx];
}
inline bool solid(int tx, int ty) {
    if (tx < 0 || tx >= g_map_w) return true;  // invisible walls at both ends of the level
    uint8_t t = tile(tx, ty);
    return t >= T_GROUND && t <= T_CRATE_USED;
}
inline int ifloor(float v) { return (int)floorf(v); }

void set_music(int id) {
    if (g.music == id) return;
    g.music = id;
    if (id < 0) audio_stop_music();
    else audio_play_music((ClipId)id);
}

void spawn_particle(const Anim& a, float x, float y, int tpf, bool flip = false, float vx = 0, float vy = 0) {
    for (auto& p : g.parts)
        if (!p.anim) { p = {&a, x, y, vx, vy, (uint8_t)tpf, 0, flip}; return; }
}
void spawn_float(float x, float y, int value) {
    for (auto& f : g.floats)
        if (f.t <= 0) { f = {x, y, 45, value}; return; }
}
void say(const char* text) {
    g.msg = text;
    g.msg_t = 210;
}
void add_score(int pts, float x, float y) {
    g.score += pts;
    spawn_float(x, y, pts);
}

// Move a body through the tile map: X first, then Y. One-way planks only stop downward motion.
void body_move(Body& b) {
    b.hit_wall = b.hit_head = false;
    b.x += b.vx;
    int ty0 = ifloor(b.y / TILE), ty1 = ifloor((b.y + b.h - 1) / TILE);
    if (b.vx > 0) {
        int tx = ifloor((b.x + b.w - 1) / TILE);
        for (int ty = ty0; ty <= ty1; ty++)
            if (solid(tx, ty)) { b.x = (float)(tx * TILE - b.w); b.vx = 0; b.hit_wall = true; break; }
    } else if (b.vx < 0) {
        int tx = ifloor(b.x / TILE);
        for (int ty = ty0; ty <= ty1; ty++)
            if (solid(tx, ty)) { b.x = (float)((tx + 1) * TILE); b.vx = 0; b.hit_wall = true; break; }
    }
    float prev_bottom = b.y + b.h;
    b.y += b.vy;
    b.on_ground = false;
    int tx0 = ifloor(b.x / TILE), tx1 = ifloor((b.x + b.w - 1) / TILE);
    if (b.vy >= 0) {
        int ty = ifloor((b.y + b.h) / TILE);
        for (int tx = tx0; tx <= tx1; tx++) {
            bool plank = tile(tx, ty) == T_PLANK && prev_bottom <= ty * TILE + 0.01f;
            if (solid(tx, ty) || plank) {
                if (ty * TILE >= prev_bottom - 0.01f || solid(tx, ty)) {
                    b.y = (float)(ty * TILE - b.h);
                    b.vy = 0;
                    b.on_ground = true;
                    break;
                }
            }
        }
    } else {
        int ty = ifloor(b.y / TILE);
        int best = 0;
        for (int tx = tx0; tx <= tx1; tx++) {
            if (!solid(tx, ty)) continue;
            float l = b.x > tx * TILE ? b.x : (float)(tx * TILE);
            float r = b.x + b.w < (tx + 1) * TILE ? b.x + b.w : (float)((tx + 1) * TILE);
            int ov = (int)(r - l);
            if (!b.hit_head || ov > best) { best = ov; b.head_tx = tx; b.head_ty = ty; }
            b.hit_head = true;
        }
        if (b.hit_head) { b.y = (float)((ty + 1) * TILE); b.vy = 0; }
    }
}

bool overlap(const Body& a, float x, float y, float w, float h) {
    return a.x < x + w && a.x + a.w > x && a.y < y + h && a.y + a.h > y;
}

// ------------------------------------------------------------------ level loading
void save_snapshot() {
    memcpy(g_snap.map, g_map, sizeof(g_map));
    memcpy(g_snap.enemies, g.enemies, sizeof(g.enemies));
    memcpy(g_snap.items, g.items, sizeof(g.items));
    g_snap.score = g.score;
    g_snap.gold = g.gold;
    g_snap.iron = g.hero.iron;
    g_snap.golden = g.hero.golden;
}

void restore_snapshot() {
    memcpy(g_map, g_snap.map, sizeof(g_map));
    memcpy(g.enemies, g_snap.enemies, sizeof(g.enemies));
    memcpy(g.items, g_snap.items, sizeof(g.items));
    memset(g.parts, 0, sizeof(g.parts));
    memset(g.floats, 0, sizeof(g.floats));
    g.score = g_snap.score;
    g.gold = g_snap.gold;
    g.hero.iron = g_snap.iron;
    g.hero.golden = g_snap.golden;
    g.bump_t = 0;
    g.msg_t = 0;
}

void place_hero(float x, float y) {
    Hero& h = g.hero;
    h.b = {x, y, 0, 0, HB_W, HB_H, false, false, false, 0, 0};
    h.face = 1;
    h.stun = 0;
    h.hold = false;
    h.hop = false;
    h.jump_buffer = h.coyote = h.air_t = h.land_t = 0;
    g.cam = x - 96;
}

void clamp_camera() {
    float max_cam = (float)(g_map_w * TILE - SCREEN_W);
    if (g.cam > max_cam) g.cam = max_cam;
    if (g.cam < 0) g.cam = 0;
}

void load_level(int index) {
    const LevelDef& lv = LEVELS[index];
    g.level = index;
    memset(g_map, 0, sizeof(g_map));
    memset(g.enemies, 0, sizeof(g.enemies));
    memset(g.items, 0, sizeof(g.items));
    memset(g.parts, 0, sizeof(g.parts));
    memset(g.floats, 0, sizeof(g.floats));
    g.ncp = 0;
    g.goal_tx = -1;
    g.goal_row = 7;
    g.gold = g.gold_total = 0;
    g.bump_t = 0;
    g.level_ticks = 0;
    g.core_seen = false;
    g.spawn_x = 2 * TILE;
    g.spawn_y = 8 * TILE - HB_H;
    int col0 = 0, ne = 0;
    for (int c = 0; c < lv.nchunks; c++) {
        const char* const* rows = lv.chunks[c];
        int w = (int)strlen(rows[0]);
        for (int r = 0; r < LEVEL_ROWS; r++) {
            int len = (int)strlen(rows[r]);
            for (int i = 0; i < w && col0 + i < MAP_W_MAX; i++) {
                char ch = i < len ? rows[r][i] : '.';
                int tx = col0 + i;
                uint8_t t = T_AIR;
                switch (ch) {
                    case '#': t = T_GROUND; break;
                    case 'H': t = T_HAY; break;
                    case '?': t = T_CRATE_GOLD; g.gold_total++; break;
                    case 'I': t = T_CRATE_IRON; break;
                    case 'J': t = T_CRATE_GOLDEN; break;
                    case 'R': t = T_CRATE_HEART; break;
                    case '=': t = T_PLANK; break;
                    case 'o': t = T_GOLD; g.gold_total++; break;
                    case 'r': t = T_ROCK; break;
                    case 'b': t = T_BARREL; break;
                    case 'k': t = T_SKULL; break;
                    case 'f': t = T_FENCE; break;
                    case 'P':
                        g.spawn_x = (float)(tx * TILE - 1);
                        g.spawn_y = (float)((r + 1) * TILE - HB_H);
                        break;
                    case 'T':
                        if (g.ncp < MAX_CHECKPOINTS) { g.cp_tx[g.ncp] = tx; g.cp_row[g.ncp] = r; g.cp_used[g.ncp] = false; g.ncp++; }
                        break;
                    case 'G': g.goal_tx = tx; g.goal_row = r; break;
                    case 'c':
                    case 't':
                        if (ne < MAX_ENEMIES) {
                            Enemy& e = g.enemies[ne++];
                            e.type = ch == 'c' ? E_CACTUS : E_TUMBLE;
                            e.st = ES_WAITING;
                            e.dir = -1;
                            e.t = 0;
                            int h = ch == 'c' ? 21 : 12;
                            e.b = {(float)(tx * TILE + 2), (float)((r + 1) * TILE - h), 0, 0, 12, h, false, false, false, 0, 0};
                        }
                        break;
                    default: break;
                }
                g_map[r][tx] = t;
            }
        }
        col0 += w;
        if (col0 >= MAP_W_MAX) { col0 = MAP_W_MAX; break; }
    }
    g_map_w = col0;
    if (g.goal_tx < 0) g.goal_tx = g_map_w - 4;
    g.hero.hearts = START_HEARTS;
    g.hero.iron = g.hero.golden = false;
    g.msg_t = 0;
    g.hero.invuln = 0;
    place_hero(g.spawn_x, g.spawn_y);
    clamp_camera();
    g.breath.reset_stats();
    g.breath.cancel();
    g_level_start_score = g.score;
    save_snapshot();
}

// ------------------------------------------------------------------ level targets and readings
const int TIERS[TARGET_TIER_COUNT] = TARGET_TIERS;

int target_now() { return TIERS[g.tier]; }

// index of the first tier above v (the last tier if none is)
int tier_above(int v) {
    int i = 0;
    while (i < TARGET_TIER_COUNT - 1 && TIERS[i] <= v) i++;
    return i;
}

// the next level's tier: the first tier above this level's lowest reading that beat the target
// (target 15, lowest reading above 15 was 37 -> 55). No reading above the target: one tier up.
int next_tier() {
    if (g.rec_lo_above > 0) return tier_above(g.rec_lo_above);
    return g.tier + 1 < TARGET_TIER_COUNT ? g.tier + 1 : TARGET_TIER_COUNT - 1;
}

uint32_t rng_next() {   // xorshift32
    uint32_t x = g.rng ? g.rng : 0x9E3779B9u;
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    return g.rng = x;
}
int rng_in(int lo, int hi) { return hi <= lo ? lo : lo + (int)(rng_next() % (uint32_t)(hi - lo + 1)); }

void record_breath(int v, bool full) {
    if (v < 1) v = 1;
    g.rec_cur = v;
    g.glow_cur = TARGET_GLOW_TICKS;
    if (g.rec_lo == 0 || v < g.rec_lo) { g.rec_lo = v; g.glow_lo = TARGET_GLOW_TICKS; }
    if (v > g.rec_hi) { g.rec_hi = v; g.glow_hi = TARGET_GLOW_TICKS; }
    if (v > target_now() && (g.rec_lo_above == 0 || v < g.rec_lo_above)) g.rec_lo_above = v;
    if (full) g.lvl_full++;
    if (g.evq_n == 8) {   // full: drop the oldest
        for (int i = 1; i < 8; i++) g.evq[i - 1] = g.evq[i];
        g.evq_n--;
    }
    g.evq[g.evq_n].v = v;
    g.evq[g.evq_n].full = full;
    g.evq_n++;
}

// a jump just started: a button jump gets its reading now; a real breath when it ends
void record_jump() {
    int t = target_now();
    if (g.breath_sim) record_breath(rng_in(t + 1, t + TARGET_JUMP_RANGE), true);
    else g.real_pending = true;
}
void record_hop() {
    int t = target_now();
    int lo = t - TARGET_JUMP_RANGE < 1 ? 1 : t - TARGET_JUMP_RANGE;
    record_breath(rng_in(lo, t - 1), false);
}

void start_level(int index) {
    load_level(index);
    g.state = ST_INTRO;
    g.st_t = 0;
    set_music(-1);
    // level 1 starts from the baseline's tier; later levels get theirs from next_tier()
    if (index == 0) g.tier = g.tier0;
    g.rec_lo = g.rec_hi = g.rec_cur = 0;
    g.rec_lo_above = 0;
    g.glow_lo = g.glow_hi = g.glow_cur = 0;
    g.lvl_full = 0;
    g.real_pending = false;
}

void respawn() {
    place_hero(g.spawn_x, g.spawn_y);
    clamp_camera();
    g.hero.invuln = 120;
}

// ------------------------------------------------------------------ hero
void enter_try_again() {
    g.state = ST_TRY_AGAIN;
    g.st_t = 0;
    g.hero.b.vx = 0;
    g.hero.hold = false;
    g.music = JINGLE_TRY_AGAIN;
    audio_play_music(JINGLE_TRY_AGAIN);
}

void hero_damage(bool from_pit) {
    Hero& h = g.hero;
    bool had_powerups = h.iron || h.golden;
    if (had_powerups && (from_pit || h.invuln == 0)) {
        h.iron = h.golden = false;
        audio_sfx(SFX_SHIELD);
        spawn_particle(A_FX_BURST, h.b.x + 1, h.b.y + 4, 4);
        say("HORSESHOES LOST!");
    }
    if (!from_pit) {
        if (h.invuln > 0) return;
        if (had_powerups) {
            // a monster hit takes the horseshoes instead of a heart
            h.invuln = 120;
            h.stun = 18;
            h.hold = false;
            h.hop = false;
            h.b.vx = -h.face * 1.4f;
            h.b.vy = -2.2f;
            return;
        }
    }
    h.hearts--;   // a pit always costs a heart (and the horseshoes, above)
    audio_sfx(SFX_HURT);
    if (h.hearts <= 0) {
        h.hearts = 0;
        if (from_pit) respawn();
        g.hero.invuln = 0;
        enter_try_again();
        return;
    }
    if (from_pit) {
        respawn();
    } else {
        h.invuln = 120;
        h.stun = 18;
        h.hold = false;
        h.hop = false;
        h.b.vx = -h.face * 1.4f;
        h.b.vy = -2.2f;
    }
}

void kill_enemies_on_tile(int tx, int ty) {
    for (auto& e : g.enemies) {
        if (e.type == E_NONE || e.st != ES_ALIVE) continue;
        if (overlap(e.b, (float)(tx * TILE), (float)(ty * TILE - 6), TILE, 8)) {
            e.st = ES_FALLING;
            e.b.vy = -2.6f;
            add_score(200, e.b.x, e.b.y - 8);
        }
    }
}

void spawn_item(int type, int tx, int ty) {
    for (auto& it : g.items)
        if (it.type == IT_NONE) {
            it.type = (uint8_t)type;
            it.x = (float)(tx * TILE);
            it.y = (float)(ty * TILE);
            it.rise = type == IT_GOLDPOP ? 26 : 16;
            it.t = 0;
            it.vx = it.vy = 0;
            it.resting = it.on_ground = false;
            if (type != IT_GOLDPOP) {
                // Slide toward whichever side has ground to land on (forward if both do).
                int dir = 1;
                for (int d = 1; d >= -1; d -= 2) {
                    int x = tx + d;
                    while (solid(x, ty) && x > 0 && x < g_map_w - 1) x += d;   // skip neighbouring blocks
                    bool floor = false;
                    for (int r = ty + 1; r < LEVEL_ROWS; r++)
                        if (solid(x, r) || tile(x, r) == T_PLANK) floor = true;
                    if (floor && !solid(x, ty - 1) && x > 0 && x < g_map_w - 1) { dir = d; break; }
                }
                it.vx = dir * 0.55f;
            }
            return;
        }
}

void hit_block(int tx, int ty) {
    uint8_t t = tile(tx, ty);
    float px = (float)(tx * TILE), py = (float)(ty * TILE);
    if (t == T_HAY) {
        g_map[ty][tx] = T_AIR;
        spawn_particle(A_HAY_DEBRIS, px, py, 4, false, 0, 0.6f);
        audio_sfx(SFX_BREAK);
        add_score(50, px, py - 8);
        kill_enemies_on_tile(tx, ty);
    } else if (t >= T_CRATE_GOLD && t <= T_CRATE_HEART) {
        g_map[ty][tx] = T_CRATE_USED;
        g.bump_tx = tx;
        g.bump_ty = ty;
        g.bump_t = 8;
        kill_enemies_on_tile(tx, ty);
        if (t == T_CRATE_GOLD) {
            spawn_item(IT_GOLDPOP, tx, ty);
            g.gold++;
            add_score(100, px, py - 20);
            audio_sfx(SFX_COIN);
        } else {
            spawn_item(t == T_CRATE_HEART ? IT_HEART : t == T_CRATE_IRON ? IT_IRON : IT_GOLDEN, tx, ty);
            audio_sfx(SFX_BUMP);
        }
    } else {
        audio_sfx(SFX_BUMP);
    }
}

void hero_tick(const GameInput& in, bool control) {
    Hero& h = g.hero;
    Body& b = h.b;
    if (h.invuln > 0) h.invuln--;
    if (h.land_t > 0) h.land_t--;
    int dir = 0;
    if (h.stun > 0) {
        h.stun--;
    } else if (control) {
        if (in.left) dir = -1;
        else if (in.right || g.opt.autorun) dir = 1;
    }
    if (dir) {
        b.vx += dir * HERO_ACCEL;
        if (b.vx > HERO_MAX_SPEED) b.vx = HERO_MAX_SPEED;
        if (b.vx < -HERO_MAX_SPEED) b.vx = -HERO_MAX_SPEED;
        h.face = (int8_t)dir;
    } else {
        float f = b.on_ground ? HERO_FRICTION : 0.03f;
        if (b.vx > f) b.vx -= f;
        else if (b.vx < -f) b.vx += f;
        else b.vx = 0;
    }

    // ---- breath-powered jump ----
    if (b.on_ground) h.coyote = 6;
    else if (h.coyote > 0) h.coyote--;
    if (control && g.breath.started) h.jump_buffer = 10;
    if (control && h.stun == 0 && h.jump_buffer > 0 && h.coyote > 0) {
        b.vy = -JUMP_V0 * (h.golden ? sqrtf(JUMP_BOOST) : 1.0f);
        h.hold = true;
        h.jump_buffer = 0;
        h.coyote = 0;
        h.air_t = 0;
        h.jump_y0 = b.y;
        h.peak_effort = g.breath.effort;
        if (control) record_jump();
        audio_sfx(SFX_JUMP);
        spawn_particle(A_FX_GUST, h.face > 0 ? b.x - 16 : b.x + 2, b.y + 12, 4, h.face < 0);
        spawn_particle(A_FX_DUST, b.x + 1, b.y + b.h - 15, 5);
    } else if (h.jump_buffer > 0) {
        h.jump_buffer--;
    }

    // ---- UP button: a small hop that can't clear a block, a monster or a pit ----
    // Solid ground only (no coyote time, so it can't be used to stretch a run-off over a pit),
    // and not on the tick a real jump started (vy would already be negative).
    bool hop_press = control && in.up && !g.prev.up;
    if (hop_press && h.stun == 0 && b.on_ground && b.vy >= 0) {
        b.vy = -sqrtf(2.0f * HOP_GRAVITY * HOP_HEIGHT);
        h.hop = true;
        h.hold = false;
        h.coyote = 0;
        h.air_t = 0;
        record_hop();
        audio_sfx(SFX_JUMP);
        spawn_particle(A_FX_DUST, b.x + 1, b.y + b.h - 15, 5);
    }

    if (h.hold && (!g.breath.active || b.vy >= 0)) h.hold = false;
    // While the breath lasts, gravity is eased so the jump tops out at a height set by the
    // strongest effort so far. This makes height depend on how hard the patient breathes,
    // not on how quickly the pressure builds up.
    float grav = h.hop ? HOP_GRAVITY : GRAVITY_FALL;
    if (h.hold) {
        if (g.breath.effort > h.peak_effort) h.peak_effort = g.breath.effort;
        float target = JUMP_HEIGHT_MIN + (JUMP_HEIGHT_MAX - JUMP_HEIGHT_MIN) * h.peak_effort;
        if (h.golden) target *= JUMP_BOOST;
        float remaining = target - (h.jump_y0 - b.y);
        if (remaining > 0.5f) {
            grav = (b.vy * b.vy) / (2 * remaining);
            if (grav > GRAVITY_FALL) grav = GRAVITY_FALL;
            if (grav < 0.02f) grav = 0.02f;
        }
    }
    b.vy += grav;
    if (b.vy > MAX_FALL_SPEED) b.vy = MAX_FALL_SPEED;

    bool was_ground = b.on_ground;
    float fall_speed = b.vy;
    body_move(b);
    if (b.hit_head) { hit_block(b.head_tx, b.head_ty); h.hold = false; }
    if (b.on_ground) h.hop = false;
    if (!b.on_ground) h.air_t++;
    if (!was_ground && b.on_ground && fall_speed > 1.6f) {
        h.land_t = 7;
        audio_sfx(SFX_LAND);
        spawn_particle(A_FX_DUST, b.x + 1, b.y + b.h - 15, 4);
    }

    // horseshoes lying around
    int tx0 = ifloor((b.x + 2) / TILE), tx1 = ifloor((b.x + b.w - 3) / TILE);
    int ty0 = ifloor((b.y + 2) / TILE), ty1 = ifloor((b.y + b.h - 3) / TILE);
    for (int ty = ty0; ty <= ty1; ty++)
        for (int tx = tx0; tx <= tx1; tx++)
            if (tile(tx, ty) == T_GOLD) {
                g_map[ty][tx] = T_AIR;
                g.gold++;
                g.score += 100;
                audio_sfx(SFX_COIN);
                spawn_particle(A_FX_BURST, (float)(tx * TILE), (float)(ty * TILE), 3);
            }

    if (b.y > SCREEN_H + 24) hero_damage(true);
}

// ------------------------------------------------------------------ enemies, items, particles
void enemies_tick(bool can_hurt) {
    Hero& h = g.hero;
    for (auto& e : g.enemies) {
        if (e.type == E_NONE) continue;
        Body& b = e.b;
        e.t++;
        if (e.st == ES_WAITING) {
            if (b.x < g.cam + SCREEN_W + 20 && b.x > g.cam - 40) e.st = ES_ALIVE;
            continue;
        }
        if (e.st == ES_SQUASHED) {
            if (e.t > 40) e.type = E_NONE;
            continue;
        }
        if (e.st == ES_FALLING) {
            b.vy += GRAVITY_FALL;
            b.y += b.vy;
            if (b.y > SCREEN_H + 40) e.type = E_NONE;
            continue;
        }
        float speed = e.type == E_CACTUS ? 0.28f : 0.62f;
        b.vx = e.dir * speed;
        b.vy += GRAVITY_FALL;
        if (b.vy > MAX_FALL_SPEED) b.vy = MAX_FALL_SPEED;
        if (e.type == E_TUMBLE && b.on_ground && (e.t % 80) == 79) b.vy = -1.7f;  // little hop
        if (e.type == E_CACTUS && b.on_ground) {
            // turn around at ledges
            int ahead = ifloor((e.dir > 0 ? b.x + b.w + 1 : b.x - 2) / TILE);
            int below = ifloor((b.y + b.h + 1) / TILE);
            if (!solid(ahead, below) && tile(ahead, below) != T_PLANK) e.dir = (int8_t)-e.dir, b.vx = 0;
        }
        body_move(b);
        if (b.hit_wall) e.dir = (int8_t)-e.dir;
        if (b.y > SCREEN_H + 40) { e.type = E_NONE; continue; }

        if (!can_hurt || !overlap(h.b, b.x, b.y, (float)b.w, (float)b.h)) continue;
        bool stomp = h.b.vy > 0.4f && h.b.y + h.b.h - h.b.vy <= b.y + 7;
        if (stomp && e.type == E_CACTUS && !h.iron) {
            // cactus spikes: landing on one hurts unless the horse wears an iron horseshoe
            bool plain_hit = h.invuln == 0 && !h.golden;
            hero_damage(false);
            if (plain_hit) say("OUCH! CACTI NEED AN IRON HORSESHOE");
        } else if (stomp) {
            h.b.vy = -STOMP_BOUNCE;
            h.hop = false;
            h.hold = g.breath.active;   // breathing during a stomp turns the bounce into a jump
            h.jump_y0 = h.b.y;
            h.peak_effort = g.breath.effort;
            h.air_t = 0;
            audio_sfx(SFX_STOMP);
            add_score(200, b.x - 4, b.y - 10);
            if (e.type == E_CACTUS) {
                e.st = ES_SQUASHED;
                e.t = 0;
            } else {
                spawn_particle(A_TUMBLE_BREAK, b.x - 2, b.y + b.h - 16, 5);
                e.type = E_NONE;
            }
        } else {
            hero_damage(false);
        }
    }
}

void items_tick() {
    Hero& h = g.hero;
    for (auto& it : g.items) {
        if (it.type == IT_NONE) continue;
        it.t++;
        if (it.rise > 0) {
            it.y -= 1;
            it.rise--;
            if (it.rise == 0) it.top0 = it.y;
        } else if (it.type != IT_GOLDPOP && !it.resting) {
            // like a Mario mushroom: slide off the crate, fall, and stop on the first lower surface
            Body b = {it.x + 2, it.y + 2, it.vx, it.vy + GRAVITY_FALL, 12, 14, it.on_ground, false, false, 0, 0};
            if (b.vy > MAX_FALL_SPEED) b.vy = MAX_FALL_SPEED;
            body_move(b);
            if (b.hit_wall) it.vx = -it.vx;
            it.x = b.x - 2;
            it.y = b.y - 2;
            it.vy = b.vy;
            it.on_ground = b.on_ground;
            if (b.on_ground && it.y > it.top0 + 8) it.resting = true;
            if (it.y > SCREEN_H + 16) {   // fell into a pit: bring it back beside the horse
                it.x = h.b.x;
                it.y = h.b.y - 24;
                it.vy = 0;
                it.vx = 0;
                it.top0 = -1000;
            }
        }
        if (it.type == IT_GOLDPOP) {
            if (it.rise == 0) {
                spawn_particle(A_FX_BURST, it.x, it.y, 3);
                it.type = IT_NONE;
            }
            continue;
        }
        if (it.rise == 0 && overlap(h.b, it.x + 2, it.y + 2, 12, 12)) {
            if (it.type == IT_HEART) {
                if (h.hearts < START_HEARTS) h.hearts++;
                say("RUBY HORSESHOE: +1 HEART");
            } else if (it.type == IT_IRON) {
                h.iron = true;
                say("IRON HORSESHOE: STOMP THE CACTI!");
            } else {
                h.golden = true;
                say("GOLDEN HORSESHOE: JUMP HIGHER!");
            }
            add_score(300, it.x, it.y - 10);
            audio_sfx(JINGLE_POWERUP);
            spawn_particle(A_FX_BURST, it.x, it.y, 3);
            it.type = IT_NONE;
        }
    }
}

void effects_tick() {
    for (auto& p : g.parts) {
        if (!p.anim) continue;
        p.t++;
        p.x += p.vx;
        p.y += p.vy;
        if (p.t / p.tpf >= p.anim->count) p.anim = nullptr;
    }
    for (auto& f : g.floats)
        if (f.t > 0) { f.t--; f.y -= 0.4f; }
    if (g.bump_t > 0) g.bump_t--;
    if (g.msg_t > 0) g.msg_t--;
    if (g.glow_lo > 0) g.glow_lo--;
    if (g.glow_hi > 0) g.glow_hi--;
    if (g.glow_cur > 0) g.glow_cur--;
}

// ------------------------------------------------------------------ breath input
void breath_tick(const GameInput& in, bool listen) {
    g.core_now = in.core_connected;
    g.core_targets = in.core_connected && (in.target_exhale > 0 || in.target_inhale > 0);
    // the level's target (TARGET_TIERS) is the target, in both directions
    g.bcfg.target_exhale = g.bcfg.target_inhale = (float)target_now();
    int mode = g.opt.mode;
    if (mode == MODE_AUTO) {
        if (in.core_connected && in.active_mode == 1) mode = MODE_EXHALE;
        else if (in.core_connected && in.active_mode == 2) mode = MODE_INHALE;
        else mode = MODE_BOTH;
    }
    g.bcfg.mode = mode == MODE_EXHALE ? BREATH_EXHALE_ONLY : mode == MODE_INHALE ? BREATH_INHALE_ONLY : BREATH_BOTH;

    // Buttons stand in for breathing (PC keys, or testing the display unit without the core).
    // A is a breath in whichever direction the training mode wants. UP is the small hop and
    // DOWN only moves through menus, so neither of them fakes a breath.
    float want = 0;
    if (in.a) want = g.bcfg.mode == BREATH_INHALE_ONLY ? -g.bcfg.target_inhale : g.bcfg.target_exhale;
    else if (in.b) want = g.bcfg.mode == BREATH_EXHALE_ONLY ? g.bcfg.target_exhale : -g.bcfg.target_inhale;
    g.sim_pressure += (want - g.sim_pressure) * 0.3f;
    if (want == 0 && fabsf(g.sim_pressure) < 0.3f) g.sim_pressure = 0;

    g.sim_now = fabsf(g.sim_pressure) > 0.5f;
    float p = g.sim_now ? g.sim_pressure : (in.core_connected ? in.pressure : 0);
    g.breath.update(p, g.bcfg, listen);
    // A jump button held while the game isn't listening (menus, pause, intro) must be let go
    // first, so the press that picks CONTINUE or skips the intro never jumps. Needed for low
    // targets, where the faked pressure is still under the start threshold on the first tick.
    if (!listen && (in.a || in.b)) g.breath.hold_until_release();

    // peak of a real breath; reported once the breath that made a jump is over
    if (g.breath.started) { g.bpeak = 0; g.breath_sim = g.sim_now; }
    if (g.breath.active && !g.sim_now && fabsf(p) > g.bpeak) g.bpeak = fabsf(p);
    if (g.real_pending && !g.breath.active) {
        g.real_pending = false;
        record_breath((int)lroundf(g.bpeak), true);
    }
}

// ------------------------------------------------------------------ state changes
void finish_level() {
    g.state = ST_COMPLETE;
    g.st_t = 0;
    g.score += g.hero.hearts * 500;
    g.music = JINGLE_COMPLETE;
    audio_play_music(JINGLE_COMPLETE);
    g.result.level = (uint8_t)(g.level + 1);
    g.result.score = g.score;
    g.result.duration_s = (uint16_t)(g.level_ticks / TICKS_PER_SEC);
    // the level's readings: highest jump (negative = breathing in) and the number of full jumps
    g.result.peak_pressure = g.bcfg.mode == BREATH_INHALE_ONLY ? -(float)g.rec_hi : (float)g.rec_hi;
    g.result.breaths = (uint16_t)g.lvl_full;
    g.result_ready = true;
}

void play_tick(const GameInput& in) {
    Hero& h = g.hero;
    g.level_ticks++;
    hero_tick(in, true);
    if (g.state != ST_PLAY) return;  // lost the last heart
    enemies_tick(true);
    if (g.state != ST_PLAY) return;
    items_tick();

    // water trough: checkpoint + rest stop
    for (int i = 0; i < g.ncp; i++) {
        if (g.cp_used[i] || !h.b.on_ground) continue;
        float cx = h.b.x + h.b.w * 0.5f;
        if (cx >= g.cp_tx[i] * TILE + 12) {  // first time on the ground at or past the trough
            g.cp_used[i] = true;
            g.spawn_x = (float)(g.cp_tx[i] * TILE + 6);
            g.spawn_y = (float)((g.cp_row[i] + 1) * TILE - HB_H);
            g.rest_healed = h.hearts < START_HEARTS;
            if (g.rest_healed) h.hearts++;
            save_snapshot();   // losing every heart later rewinds to this moment
            g.state = ST_REST;
            g.st_t = 0;
            audio_sfx(SFX_CHECKPOINT);
            set_music(MUSIC_REST);
            return;
        }
    }
    if (h.b.x + h.b.w * 0.5f >= g.goal_tx * TILE + 6) finish_level();
}

void camera_tick() {
    float target = g.hero.b.x - 96 + g.hero.face * 12;
    g.cam += (target - g.cam) * 0.12f;
    clamp_camera();
}

// Pause menu: UP / DOWN to move, confirm (A) to pick, back (B) = continue
enum { MENU_CONTINUE, MENU_NEW_GAME, MENU_EXIT, MENU_ITEMS };
const char* const MENU_NAMES[MENU_ITEMS] = {"CONTINUE", "NEW GAME", "EXIT"};

void pause_tick(const GameInput& in) {
    bool up = in.up && !g.prev.up, down = in.down && !g.prev.down;
    bool ok = in.confirm && !g.prev.confirm;
    if (in.back && !g.prev.back) { audio_sfx(SFX_SELECT); g.state = ST_PLAY; return; }
    if (up) { g.menu_sel = (g.menu_sel + MENU_ITEMS - 1) % MENU_ITEMS; audio_sfx(SFX_SELECT); }
    if (down) { g.menu_sel = (g.menu_sel + 1) % MENU_ITEMS; audio_sfx(SFX_SELECT); }
    if (ok) {
        audio_sfx(SFX_SELECT);
        switch (g.menu_sel) {
            case MENU_CONTINUE: g.state = ST_PLAY; break;
            case MENU_NEW_GAME: g.score = 0; start_level(0); break;   // from level 1, score back to 0
            case MENU_EXIT: g.state = ST_TITLE; g.st_t = 0; set_music(MUSIC_TITLE); g_exit_requested = true; break;
            default: break;
        }
    }
}

// ------------------------------------------------------------------ drawing
void draw_background(float cam, const uint8_t* towns, int ntowns) {
    gfx_blit(A_BG_SKY.frames[0], 0, 0);
    gfx_blit_loop_x(A_BG_CLOUDS.frames[0], (int)(cam * 0.10f + g.tick * 0.03f));
    gfx_blit_loop_x(A_BG_MESAS.frames[0], (int)(cam * 0.25f));
    gfx_blit_loop_x(A_BG_DUNES.frames[0], (int)(cam * 0.50f));
    // town strips are 480 px wide; a different one is used for each 480 px stretch
    int s = (int)(cam * 0.75f);
    int seg = s / 480, off = s % 480;
    gfx_blit(A_BG_TOWN.frames[towns[seg % ntowns] % A_BG_TOWN.count], -off, 0);
    if (off > 480 - SCREEN_W) gfx_blit(A_BG_TOWN.frames[towns[(seg + 1) % ntowns] % A_BG_TOWN.count], 480 - off, 0);
}

void draw_ground_tile(int tx, int ty, int sx, int sy) {
    bool top = tile(tx, ty - 1) != T_GROUND;
    bool ledge = tx > 0 && tile(tx - 1, ty) != T_GROUND;
    bool redge = tx < g_map_w - 1 && tile(tx + 1, ty) != T_GROUND;
    int idx = ledge ? 2 : redge ? 3 : ((tx * 7 + ty * 3) & 1);
    gfx_blit(A_GROUND.frames[idx + (top ? 0 : 4)], sx, sy);
}

void draw_tiles(int cam) {
    int tx0 = cam / TILE, tx1 = tx0 + SCREEN_W / TILE + 1;
    // pits: dark shaft wherever the two ground rows are missing
    for (int tx = tx0; tx <= tx1; tx++) {
        if (tx >= g_map_w || tile(tx, 8) == T_GROUND || tile(tx, 9) == T_GROUND) continue;
        int sx = tx * TILE - cam;
        gfx_fill(sx, 128, TILE, 4, RGB565(96, 58, 38));
        gfx_fill(sx, 132, TILE, 8, RGB565(66, 38, 26));
        gfx_fill(sx, 140, TILE, 10, RGB565(44, 24, 18));
        gfx_fill(sx, 150, TILE, 10, RGB565(26, 14, 12));
    }
    static const int8_t bob[4] = {0, -1, 0, 1};
    for (int ty = 0; ty < LEVEL_ROWS; ty++) {
        for (int tx = tx0; tx <= tx1; tx++) {
            uint8_t t = tile(tx, ty);
            if (t == T_AIR) continue;
            int sx = tx * TILE - cam, sy = ty * TILE;
            if (g.bump_t > 0 && tx == g.bump_tx && ty == g.bump_ty) sy -= g.bump_t > 4 ? 8 - g.bump_t : g.bump_t;
            switch (t) {
                case T_GROUND: draw_ground_tile(tx, ty, sx, sy); break;
                case T_HAY: gfx_blit(A_HAYBLOCK.frames[(tx + ty) & 1], sx, sy); break;
                case T_CRATE_GOLD:
                case T_CRATE_IRON:
                case T_CRATE_GOLDEN:
                case T_CRATE_HEART: gfx_blit(A_CRATE.frames[(g.tick / 10) & 3], sx, sy); break;
                case T_CRATE_USED: gfx_blit(A_CRATE_USED.frames[0], sx, sy); break;
                case T_PLANK: {
                    bool l = tile(tx - 1, ty) != T_PLANK, r = tile(tx + 1, ty) != T_PLANK;
                    gfx_blit(A_PLANK.frames[l && !r ? 0 : (r && !l ? 2 : 1)], sx, sy);
                    break;
                }
                case T_GOLD: gfx_blit(A_GOLD_BAR.frames[(g.tick / 8 + tx) & 3], sx, sy + bob[(g.tick / 12 + tx) & 3]); break;
                case T_ROCK: gfx_blit(A_ROCK.frames[0], sx, sy); break;
                case T_BARREL: gfx_blit(A_BARREL_CACTUS.frames[0], sx, sy); break;
                case T_SKULL: gfx_blit(A_SKULL.frames[0], sx, sy); break;
                case T_FENCE: {
                    bool l = tile(tx - 1, ty) == T_FENCE, r = tile(tx + 1, ty) == T_FENCE;
                    if (l && !r) gfx_blit(A_FENCE.frames[1], sx, sy);
                    else if (r && !l) gfx_blit(A_FENCE.frames[1], sx, sy, true);
                    else gfx_blit(A_FENCE.frames[0], sx, sy);
                    break;
                }
                default: break;
            }
        }
    }
}

const Img& hero_frame() {
    const Hero& h = g.hero;
    uint32_t t = g.tick;
    if (g.state == ST_TRY_AGAIN) return A_HERO_DIZZY.frames[(t / 10) & 3];
    if (g.state == ST_COMPLETE && h.b.on_ground) return A_HERO_CELEBRATE.frames[(t / 10) & 3];
    if (h.stun > 0) return A_HERO_HURT.frames[(t / 4) & 3];
    if (!h.b.on_ground) {
        if (h.b.vy < -0.6f) return A_HERO_JUMP.frames[h.air_t < 6 ? 1 : 2];
        if (h.b.vy > 1.2f) return A_HERO_JUMP.frames[3];
        return A_HERO_JUMP.frames[2];
    }
    if (h.land_t > 0) return A_HERO_JUMP.frames[4];
    float v = fabsf(h.b.vx);
    if (g.state == ST_REST || v < 0.12f) return A_HERO_IDLE.frames[(t / 15) & 3];
    if (v < 1.05f) return A_HERO_WALK.frames[(t / 7) & 3];
    return A_HERO_GALLOP.frames[(t / 5) & 3];
}

void draw_entities(int cam) {
    // troughs and goal sit behind everything that moves
    for (int i = 0; i < g.ncp; i++) gfx_blit(A_TROUGH.frames[0], g.cp_tx[i] * TILE - cam, g.cp_row[i] * TILE);
    gfx_blit(A_GOAL.frames[(g.tick / 15) & 1], g.goal_tx * TILE - cam, (g.goal_row + 1) * TILE - 32);

    for (const auto& it : g.items) {
        if (it.type == IT_NONE) continue;
        const Anim& a = it.type == IT_HEART ? A_SHOE_RUBY : it.type == IT_IRON ? A_SHOE_SILVER : it.type == IT_GOLDEN ? A_SHOE_GOLD : A_GOLD_BAR;
        static const int8_t item_bob[4] = {0, -1, -2, -1};
        gfx_blit(a.frames[(it.t / 6) & 3], ifloor(it.x) - cam, ifloor(it.y) + (it.resting ? item_bob[(it.t / 10) & 3] : 0));
    }
    for (const auto& e : g.enemies) {
        if (e.type == E_NONE || e.st == ES_WAITING) continue;
        int sx = ifloor(e.b.x) - 2 - cam;
        if (sx < -20 || sx > SCREEN_W + 4) continue;
        if (e.type == E_CACTUS) {
            int sy = ifloor(e.b.y) + e.b.h - 24;
            if (e.st == ES_SQUASHED) gfx_blit(A_CACTUS_SQUASHED.frames[0], sx, sy);
            else if (e.st == ES_FALLING) gfx_blit(A_CACTUS_FLIPPED.frames[0], sx, sy);
            else {
                bool near = fabsf(e.b.x - g.hero.b.x) < 34 && fabsf(e.b.y - g.hero.b.y) < 30;
                const Anim& a = near ? A_CACTUS_ATTACK : A_CACTUS_WALK;
                gfx_blit(a.frames[(e.t / 9) % a.count], sx, sy, e.dir < 0);
            }
        } else {
            int sy = ifloor(e.b.y) + e.b.h - 16;
            if (e.st == ES_FALLING) gfx_blit(A_TUMBLE_BREAK.frames[0], sx, sy);
            else gfx_blit(A_TUMBLE_ROLL.frames[(e.t / 6) & 3], sx, sy, e.dir > 0);
        }
    }
    const Hero& h = g.hero;
    if (!(h.invuln > 0 && h.stun == 0 && ((g.tick / 3) & 1)))
        gfx_blit(hero_frame(), ifloor(h.b.x) - HERO_SPR_DX - cam, ifloor(h.b.y) - HERO_SPR_DY, h.face < 0);
    // horseshoe badges floating over the cowboy show which power-ups he has
    int badges = (h.iron ? 1 : 0) + (h.golden ? 1 : 0);
    if (badges && g.state != ST_TRY_AGAIN) {
        static const int8_t badge_bob[4] = {0, -1, -2, -1};
        int bx = ifloor(h.b.x) + HB_W / 2 - (badges * 9 - 2) / 2 - cam;
        int by = ifloor(h.b.y) - 16 + badge_bob[(g.tick / 10) & 3];
        if (h.iron) { gfx_blit(A_HUD_SHOE.frames[1], bx, by); bx += 9; }
        if (h.golden) gfx_blit(A_HUD_SHOE.frames[0], bx, by);
    }

    for (const auto& p : g.parts)
        if (p.anim) gfx_blit(p.anim->frames[p.t / p.tpf], ifloor(p.x) - cam, ifloor(p.y), p.flip);
    char buf[12];
    for (const auto& f : g.floats)
        if (f.t > 0) {
            snprintf(buf, sizeof(buf), "+%d", f.value);
            gfx_text_shadow(ifloor(f.x) - cam, ifloor(f.y), buf, RGB565(255, 240, 160));
        }
}

void draw_hud() {
    const Hero& h = g.hero;
    char buf[24];
    for (int i = 0; i < START_HEARTS; i++) gfx_blit(A_HUD_HEART.frames[i < h.hearts ? 0 : 1], 4 + i * 10, 4);
    gfx_blit(A_HUD_BAR.frames[0], 40, 5);
    snprintf(buf, sizeof(buf), "%d", g.gold);
    gfx_text_shadow(51, 4, buf, 0xFFFF);

    // power-up slots: iron horseshoe, golden horseshoe. Bright when held, a dark outline when not.
    for (int i = 0; i < 2; i++) {
        bool have = i == 0 ? h.iron : h.golden;
        const Img& shoe = (i == 0 ? A_SHOE_SILVER : A_SHOE_GOLD).frames[0];
        int sx = 3 + i * 20, sy = 15;
        gfx_dim(sx, sy, 18, 18);
        gfx_blit(shoe, sx + 1, sy + 1);
        if (!have) { gfx_dim(sx + 1, sy + 1, 16, 16); gfx_dim(sx + 1, sy + 1, 16, 16); }
        gfx_frame(sx, sy, 18, 18, have ? RGB565(255, 216, 64) : RGB565(90, 80, 90));
    }

    // the level's target, and this level's readings: MIN (red), MAX (green), LAST (blue).
    // A value flashes white when it changes, then fades back to its colour.
    snprintf(buf, sizeof(buf), "TARGET: %d", target_now());
    gfx_text_shadow(84, 4, buf, RGB565(255, 216, 64));
    struct { const char* name; int v, glow; uint16_t col; } vals[3] = {
        {"MIN", g.rec_lo, g.glow_lo, RGB565(255, 96, 88)},
        {"MAX", g.rec_hi, g.glow_hi, RGB565(96, 224, 112)},
        {"LAST", g.rec_cur, g.glow_cur, RGB565(112, 176, 255)},
    };
    char txts[3][16];
    int total = 0;
    for (int i = 0; i < 3; i++) {
        if (vals[i].v > 0) snprintf(txts[i], sizeof(txts[i]), "%s: %d", vals[i].name, vals[i].v);
        else snprintf(txts[i], sizeof(txts[i]), "%s: --", vals[i].name);
        total += gfx_text_width(txts[i]) + (i ? 8 : 0);
    }
    gfx_dim(44, 17, total + 5, 11);   // dark strip so the colours read against the sky
    gfx_dim(44, 17, total + 5, 11);
    int vx = 46;
    for (int i = 0; i < 3; i++) {
        const auto& v = vals[i];
        uint16_t c = v.col;
        if (v.glow > 0) {
            int k = v.glow * 256 / TARGET_GLOW_TICKS;
            int r = ((c >> 11) & 31), gg = ((c >> 5) & 63), bb = (c & 31);
            r += ((31 - r) * k) >> 8;
            gg += ((63 - gg) * k) >> 8;
            bb += ((31 - bb) * k) >> 8;
            c = (uint16_t)((r << 11) | (gg << 5) | bb);
        }
        gfx_text_shadow(vx, 19, txts[i], c);
        vx += gfx_text_width(txts[i]) + 8;
    }

    snprintf(buf, sizeof(buf), "%06lu", (unsigned long)(g.score % 1000000));
    gfx_text_shadow(SCREEN_W - 4 - gfx_text_width(buf), 4, buf, 0xFFFF);

    if (g.msg_t > 0 && g.msg && (g.msg_t > 30 || ((g.tick / 4) & 1))) {
        int w = gfx_text_width(g.msg);
        gfx_dim((SCREEN_W - w) / 2 - 4, 36, w + 8, 11);
        gfx_text_center(38, g.msg, RGB565(255, 240, 160));
    }
}

void draw_world(bool hud) {
    const LevelDef& lv = LEVELS[g.level];
    int cam = ifloor(g.cam);
    draw_background(g.cam, lv.towns, lv.ntowns);
    draw_tiles(cam);
    draw_entities(cam);
    if (hud) draw_hud();
}

void panel(int x, int y, int w, int h) {
    gfx_dim(x, y, w, h);
    gfx_dim(x, y, w, h);
    gfx_frame(x, y, w, h, RGB565(255, 216, 64));
    gfx_frame(x + 1, y + 1, w - 2, h - 2, RGB565(74, 28, 16));
}

void row(int y, const char* label, const char* value, uint16_t color = 0xFFFF) {
    gfx_text_shadow(44, y, label, color);
    gfx_text_shadow(196 - gfx_text_width(value), y, value, color);
}

void draw_title(bool ending) {
    static const uint8_t all_towns[6] = {0, 1, 2, 3, 4, 5};
    draw_background(g.title_scroll, all_towns, 6);
    int off = ((int)g.title_scroll) % TILE;
    int base = ((int)g.title_scroll) / TILE;
    for (int i = 0; i <= SCREEN_W / TILE + 1; i++) {
        gfx_blit(A_GROUND.frames[(base + i) & 1], i * TILE - off, 128);
        gfx_blit(A_GROUND.frames[4 + ((base + i) & 1)], i * TILE - off, 144);
    }
    gfx_blit(A_HERO_GALLOP.frames[(g.tick / 5) & 3], 44, 128 - 31);
    if ((g.tick / 10) & 1) gfx_blit(A_FX_DUST.frames[(g.tick / 5) & 3], 30, 114);
    static const int8_t bob[8] = {0, 0, 1, 1, 2, 1, 1, 0};
    char buf[32];
    if (!ending) {
        const Img& logo = A_LOGO.frames[0];
        gfx_blit(logo, (SCREEN_W - logo.fw) / 2, 14 + bob[(g.tick / 8) & 7]);
        gfx_dim(38, 51, 164, 29);
        snprintf(buf, sizeof(buf), "PRESS %s TO START", g_confirm_name);
        if ((g.tick / 30) & 1) gfx_text_center(56, buf, 0xFFFF);
        gfx_text_center(68, "OR TAKE A BREATH TO BEGIN", RGB565(255, 240, 176));
        gfx_text_center(148, "LEVEL UP YOUR BREATHING GAME", RGB565(255, 240, 176));
        gfx_text_shadow(4, 3, g.core_now ? "CORE LINKED" : "BUTTON MODE", g.core_now ? RGB565(160, 255, 160) : RGB565(230, 230, 230));
    } else {
        gfx_text_center(16, "YOU TAMED", RGB565(255, 216, 64), 2);
        gfx_text_center(36, "THE WEST!", RGB565(255, 216, 64), 2);
        snprintf(buf, sizeof(buf), "FINAL SCORE %06lu", (unsigned long)(g.score % 1000000));
        gfx_text_center(62, buf, 0xFFFF);
        gfx_text_center(76, "THANKS FOR BREATHING WITH US", RGB565(255, 240, 176));
        snprintf(buf, sizeof(buf), "PRESS %s", g_confirm_name);
        if ((g.tick / 30) & 1) gfx_text_center(148, buf, 0xFFFF);
    }
}

void draw_pause() {
    const int px = 40, py = 30, pw = SCREEN_W - 2 * px, ph = 96;
    panel(px, py, pw, ph);
    gfx_text_center(py + 7, "PAUSED", RGB565(255, 216, 64), 2);
    for (int i = 0; i < MENU_ITEMS; i++) {
        int y = py + 32 + i * 15;
        bool sel = i == g.menu_sel;
        uint16_t col = sel ? RGB565(255, 232, 96) : 0xFFFF;
        int w = gfx_text_width(MENU_NAMES[i]);
        int x = (SCREEN_W - w) / 2;
        if (sel) {
            gfx_text_shadow(x - 12, y, ">", col);
            gfx_text_shadow(x + w + 6, y, "<", col);
        }
        gfx_text_shadow(x, y, MENU_NAMES[i], col);
    }
    char hint[48];
    snprintf(hint, sizeof(hint), "%s: SELECT   %s: CONTINUE", g_confirm_name, g_back_name);
    gfx_text_center(py + ph - 13, hint, RGB565(200, 200, 200));
}

void draw_complete() {
    if (g.st_t < 70) return;
    char buf[24];
    panel(30, 16, 180, 128);
    gfx_text_center(22, "LEVEL CLEAR!", RGB565(255, 216, 64), 2);
    snprintf(buf, sizeof(buf), "%06lu", (unsigned long)(g.score % 1000000));
    row(46, "SCORE", buf);
    snprintf(buf, sizeof(buf), "%d/%d", g.gold, g.gold_total);
    row(58, "GOLD BARS", buf);
    snprintf(buf, sizeof(buf), "%d", g.breath.count_exhale);
    row(70, "BREATHS OUT", buf);
    snprintf(buf, sizeof(buf), "%d", g.breath.count_inhale);
    row(82, "BREATHS IN", buf);
    snprintf(buf, sizeof(buf), "%d CMH2O", g.rec_hi);
    row(94, "PEAK PRESSURE", buf);
    snprintf(buf, sizeof(buf), "%lu:%02lu", (unsigned long)(g.level_ticks / 3600), (unsigned long)((g.level_ticks / 60) % 60));
    row(106, "TIME", buf);
    snprintf(buf, sizeof(buf), "PRESS %s", g_confirm_name);
    if (g.st_t > 130 && ((g.tick / 30) & 1)) gfx_text_center(126, buf, 0xFFFF);
}

}  // namespace

// ==================================================================== public API
bool game_take_exit() {
    bool e = g_exit_requested;
    g_exit_requested = false;
    return e;
}

void game_set_baseline(int baseline_cmh2o) {
    int i = baseline_cmh2o >= 0 ? tier_above(baseline_cmh2o) : 0;   // no baseline: the first tier
    g.tier0 = i;
    g.tier = i;
}
void game_set_seed(uint32_t seed) { g.rng = seed ? seed : 0x9E3779B9u; }
int game_target() { return target_now(); }
bool game_take_breath(int* cmh2o, bool* full) {
    if (g.evq_n == 0) return false;
    *cmh2o = g.evq[0].v;
    *full = g.evq[0].full;
    for (int i = 1; i < g.evq_n; i++) g.evq[i - 1] = g.evq[i];
    g.evq_n--;
    return true;
}

void game_set_breath_mode(int mode) { g.opt.mode = (mode < 0 || mode > 3) ? MODE_AUTO : mode; }

void game_init() {
    memset((void*)&g, 0, sizeof(g));
    g.breath = Breath();
    g.opt.target = (int)BREATH_DEFAULT_TARGET;
    g.opt.mode = MODE_AUTO;
    g.opt.autorun = false;
    g.music = -1;
    g.state = ST_TITLE;
    g_map_w = 0;
    load_level(0);          // so there is always a valid map
    g.state = ST_TITLE;
    set_music(MUSIC_TITLE);
}

void game_tick(const GameInput& in) {
    g.tick++;
    g.st_t++;
    bool ok = in.confirm && !g.prev.confirm;    // A / Enter
    bool back = in.back && !g.prev.back;       // B / Esc
    State st = g.state;
    breath_tick(in, st == ST_PLAY || st == ST_TITLE);

    switch (st) {
        case ST_TITLE:
            g.title_scroll += 0.7f;
            set_music(MUSIC_TITLE);
            if (g.st_t > 30 && back) { audio_sfx(SFX_SELECT); g_exit_requested = true; break; }
            if (g.st_t > 30 && (ok || g.breath.started)) {
                audio_sfx(SFX_SELECT);
                g.score = 0;
                start_level(0);
            }
            break;
        case ST_INTRO:
            if (g.st_t > 240 || (g.st_t > 30 && ok)) {
                g.state = ST_PLAY;
                g.st_t = 0;
                set_music(MUSIC_LEVEL);
            }
            break;
        case ST_PLAY:
            if (back) {
                g.state = ST_PAUSE;
                g.menu_sel = 0;
                audio_sfx(SFX_SELECT);
                break;
            }
            if (in.core_connected) g.core_seen = true;
            else if (g.core_seen) {  // the core unit dropped off mid-game
                g.state = ST_LINK_LOST;
                g.st_t = 0;
                break;
            }
            play_tick(in);
            camera_tick();
            effects_tick();
            break;
        case ST_PAUSE:
            pause_tick(in);
            break;
        case ST_LINK_LOST:
            if (in.core_connected) g.state = ST_PLAY;
            else if (ok) { g.core_seen = false; g.state = ST_PLAY; }
            break;
        case ST_REST: {
            GameInput none;
            hero_tick(none, false);
            camera_tick();
            effects_tick();
            if (g.st_t >= REST_SECONDS * TICKS_PER_SEC || (g.st_t > 30 && ok)) {
                g.state = ST_PLAY;
                g.st_t = 0;
                set_music(MUSIC_LEVEL);
            }
            break;
        }
        case ST_TRY_AGAIN: {
            GameInput none;
            hero_tick(none, false);
            enemies_tick(false);
            camera_tick();
            effects_tick();
            if (g.st_t > 90 && ok) {
                // rewind to the last water trough (or the start of the level): score, gold bars,
                // crates, horseshoes and enemies all go back to how they were then
                restore_snapshot();
                g.hero.hearts = START_HEARTS;
                respawn();
                g.state = ST_PLAY;
                g.st_t = 0;
                g.music = -1;
                set_music(MUSIC_LEVEL);
            }
            break;
        }
        case ST_COMPLETE: {
            GameInput none;
            g.hero.invuln = 0;
            hero_tick(none, false);
            enemies_tick(false);
            camera_tick();
            effects_tick();
            g.state = ST_COMPLETE;
            if (g.st_t > 130 && ok) {
                audio_sfx(SFX_SELECT);
                if (g.level + 1 < LEVEL_COUNT) {
                    uint32_t keep = g.score;
                    int nt = next_tier();   // from this level's readings, before they are reset
                    start_level(g.level + 1);
                    g.tier = nt;
                    g.score = keep;
                } else {
                    g.state = ST_ENDING;
                    g.st_t = 0;
                    set_music(MUSIC_TITLE);
                }
            }
            break;
        }
        case ST_ENDING:
            g.title_scroll += 0.7f;
            if (g.st_t > 90 && ok) {
                g.state = ST_TITLE;
                g.st_t = 0;
            }
            break;
    }
    g.prev = in;
}

void game_render(uint16_t* fb) {
    gfx_target(fb);
    char buf[40];
    switch (g.state) {
        case ST_TITLE: draw_title(false); break;
        case ST_ENDING: draw_title(true); break;
        case ST_INTRO:
            draw_world(false);
            gfx_dim(0, 0, SCREEN_W, SCREEN_H);
            snprintf(buf, sizeof(buf), "LEVEL %d", g.level + 1);
            gfx_text_center(34, buf, RGB565(255, 216, 64), 2);
            gfx_text_center(58, LEVELS[g.level].name, 0xFFFF);
            // the level's target
            gfx_text_center(74, "YOU NEED TO CONSISTENTLY HIT", 0xFFFF);
            snprintf(buf, sizeof(buf), "%d CMH2O TO CLEAR THIS LEVEL", target_now());
            gfx_text_center(85, buf, RGB565(255, 216, 64));
            snprintf(buf, sizeof(buf), "%s OR PRESS %s TO JUMP", g.bcfg.mode == BREATH_INHALE_ONLY ? "BREATHE IN" : "BREATHE OUT",
                     g_jump_name);
            gfx_text_center(102, buf, RGB565(255, 240, 176));
            gfx_text_center(114, "STOMP TUMBLEWEEDS, NOT CACTI", RGB565(176, 224, 255));
            gfx_text_center(125, "CACTI NEED AN IRON HORSESHOE", RGB565(176, 224, 255));
            snprintf(buf, sizeof(buf), "%s: PAUSE   UP: SMALL HOP", g_back_name);
            gfx_text_center(140, buf, RGB565(200, 200, 200));
            break;
        case ST_PLAY: draw_world(true); break;
        case ST_PAUSE:
            draw_world(true);
            draw_pause();
            break;
        case ST_LINK_LOST:
            draw_world(true);
            panel(24, 46, 192, 62);
            gfx_text_center(54, "EXERAIR CORE DISCONNECTED", RGB565(255, 160, 144));
            gfx_text_center(70, "CHECK THE CONNECTOR", 0xFFFF);
            snprintf(buf, sizeof(buf), "%s: PLAY WITH BUTTONS", g_confirm_name);
            gfx_text_center(90, buf, RGB565(255, 240, 176));
            break;
        case ST_REST: {
            draw_world(true);
            panel(40, 24, 160, 60);
            gfx_text_center(29, "REST STOP", RGB565(255, 216, 64), 2);
            gfx_text_center(49, g.rest_healed ? "BREATHE NORMALLY  +1 HEART" : "BREATHE NORMALLY", 0xFFFF);
            int total = REST_SECONDS * TICKS_PER_SEC;
            int w = 120 * (total - g.st_t) / total;
            gfx_fill(60, 62, 120, 5, RGB565(40, 24, 32));
            if (w > 0) gfx_fill(60, 62, w, 5, RGB565(96, 176, 248));
            gfx_frame(59, 61, 122, 7, 0xFFFF);
            snprintf(buf, sizeof(buf), "%s: SKIP", g_confirm_name);
            gfx_text_center(72, buf, RGB565(200, 200, 200));
            break;
        }
        case ST_TRY_AGAIN:
            draw_world(true);
            if (g.st_t > 50) {
                panel(30, 34, 180, 76);
                gfx_text_center(42, "WHOA THERE!", RGB565(255, 216, 64), 2);
                gfx_text_center(64, "TAKE A SLOW, EASY BREATH", 0xFFFF);
                snprintf(buf, sizeof(buf), "PRESS %s TO TRY AGAIN", g_confirm_name);
                if (g.st_t > 90 && ((g.tick / 30) & 1)) gfx_text_center(90, buf, RGB565(255, 240, 176));
            }
            break;
        case ST_COMPLETE:
            draw_world(true);
            draw_complete();
            break;
    }
}

void game_set_labels(const char* confirm_name, const char* back_name, const char* jump_name) {
    if (confirm_name) g_confirm_name = confirm_name;
    if (back_name) g_back_name = back_name;
    if (jump_name) g_jump_name = jump_name;
}

bool game_take_result(GameResult* out) {
    if (!g.result_ready) return false;
    g.result_ready = false;
    *out = g.result;
    return true;
}

void game_debug(GameDebug* d) {
    d->state = g.state;
    d->level = g.level;
    d->hero_x = g.hero.b.x;
    d->hero_y = g.hero.b.y;
    d->hero_vx = g.hero.b.vx;
    d->hero_vy = g.hero.b.vy;
    d->on_ground = g.hero.b.on_ground;
    d->hearts = g.hero.hearts;
    d->gold = g.gold;
    d->iron = g.hero.iron;
    d->golden = g.hero.golden;
    d->score = g.score;
    d->map_w = g_map_w;
}

void game_debug_damage() {
    if (g.state == ST_PLAY) hero_damage(true);
}

void game_debug_give(int powerup) {
    if (powerup == 1) g.hero.iron = true;
    if (powerup == 2) g.hero.golden = true;
}

bool game_debug_drop_on_enemy(bool cactus) {
    Enemy* best = nullptr;
    for (auto& e : g.enemies) {
        if (e.type != (cactus ? E_CACTUS : E_TUMBLE) || e.st > ES_ALIVE) continue;
        if (!best || fabsf(e.b.x - g.hero.b.x) < fabsf(best->b.x - g.hero.b.x)) best = &e;
    }
    if (!best) return false;
    best->st = ES_ALIVE;
    g.hero.b.x = best->b.x - 3;
    g.hero.b.y = best->b.y - HB_H - 30;
    g.hero.b.vx = 0;
    g.hero.b.vy = 1.0f;
    g.hero.invuln = 0;
    g.cam = g.hero.b.x - 96;
    clamp_camera();
    return true;
}

int game_debug_enemy_count(bool cactus) {
    int n = 0;
    for (const auto& e : g.enemies)
        if (e.type == (cactus ? E_CACTUS : E_TUMBLE) && e.st <= ES_ALIVE) n++;
    return n;
}

void game_debug_load_level(int index) {
    if (index < 0 || index >= LEVEL_COUNT) return;
    load_level(index);
    g.state = ST_PLAY;
    g.st_t = 0;
}

int game_debug_open_powerup_crates() {
    int n = 0;
    for (int ty = 0; ty < LEVEL_ROWS; ty++)
        for (int tx = 0; tx < g_map_w; tx++) {
            uint8_t t = tile(tx, ty);
            if (t == T_CRATE_IRON || t == T_CRATE_GOLDEN || t == T_CRATE_HEART) { hit_block(tx, ty); n++; }
        }
    return n;
}

int game_debug_items_within_reach() {
    int n = 0;
    for (const auto& it : g.items) {
        if (it.type == IT_NONE || it.type == IT_GOLDPOP || !it.resting) continue;
        // resting on something the horse can stand next to: no more than a tile above a walkable surface
        int tx = ifloor((it.x + 8) / TILE), ty = ifloor((it.y + 17) / TILE);
        if (solid(tx, ty) && it.y + 16 >= 7 * TILE) n++;
    }
    return n;
}

int game_debug_tile(int tx, int ty) {
    if (tile(tx, ty) == T_PLANK) return 2;
    return solid(tx, ty) ? 1 : 0;
}

bool game_debug_enemy_near(float x0, float x1, float* ex, float* ey) {
    bool found = false;
    for (const auto& e : g.enemies) {
        if (e.type == E_NONE || e.st != ES_ALIVE) continue;
        if (e.b.x + e.b.w < x0 || e.b.x > x1) continue;
        if (!found || e.b.x < *ex) { *ex = e.b.x; *ey = e.b.y; }
        found = true;
    }
    return found;
}
