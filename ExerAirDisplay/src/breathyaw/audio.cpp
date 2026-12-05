#include "audio.h"
#include <atomic>
#include "config.h"

namespace {

const int16_t STEP_TABLE[89] = {
    7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66, 73, 80, 88, 97,
    107, 118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658, 724, 796,
    876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749, 3024, 3327, 3660, 4026, 4428,
    4871, 5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899, 15289, 16818, 18500, 20350,
    22385, 24623, 27086, 29794, 32767};
const int8_t INDEX_TABLE[16] = {-1, -1, -1, -1, 2, 4, 6, 8, -1, -1, -1, -1, 2, 4, 6, 8};

struct Voice {
    const Clip* clip = nullptr;
    uint32_t pos = 0;
    int pred = 0;
    int index = 0;

    void start(const Clip* c) {
        clip = c;
        pos = 0;
        pred = c->init_pred;
        index = 0;
    }
    // next sample, or 0 when the clip has ended
    inline int next() {
        if (!clip) return 0;
        if (pos >= clip->nsamples) {
            if (!clip->loop) { clip = nullptr; return 0; }
            pos = 0;
            pred = clip->init_pred;
            index = 0;
        }
        int nib = (clip->data[pos >> 1] >> ((pos & 1) * 4)) & 0x0F;
        pos++;
        int step = STEP_TABLE[index];
        int diff = step >> 3;
        if (nib & 1) diff += step >> 2;
        if (nib & 2) diff += step >> 1;
        if (nib & 4) diff += step;
        pred += (nib & 8) ? -diff : diff;
        if (pred > 32767) pred = 32767;
        if (pred < -32768) pred = -32768;
        index += INDEX_TABLE[nib];
        if (index < 0) index = 0;
        if (index > 88) index = 88;
        return pred;
    }
};

enum { CMD_MUSIC = 1, CMD_STOP = 2, CMD_SFX = 3 };
const int QUEUE = 32;  // power of two
std::atomic<uint16_t> q_data[QUEUE];
std::atomic<uint32_t> q_head{0}, q_tail{0};
std::atomic<int> g_volume{7};

Voice music;
Voice sfx[4];
uint32_t sfx_age[4];
uint32_t sfx_clock = 0;
int fade_level = 0;   // de-click when the music channel is replaced
int fade_left = 0;
int last_music = 0;

void push(uint16_t cmd) {
    uint32_t h = q_head.load(std::memory_order_relaxed);
    if (h - q_tail.load(std::memory_order_acquire) >= (uint32_t)QUEUE) return;  // full: drop
    q_data[h & (QUEUE - 1)].store(cmd, std::memory_order_relaxed);
    q_head.store(h + 1, std::memory_order_release);
}

void run_commands() {
    uint32_t t = q_tail.load(std::memory_order_relaxed);
    while (t != q_head.load(std::memory_order_acquire)) {
        uint16_t cmd = q_data[t & (QUEUE - 1)].load(std::memory_order_relaxed);
        t++;
        int op = cmd >> 8, arg = cmd & 0xFF;
        if (arg >= CLIP_COUNT) continue;
        if (op == CMD_MUSIC || op == CMD_STOP) {
            fade_level = last_music;
            fade_left = 256;
            if (op == CMD_MUSIC) music.start(&CLIPS[arg]);
            else music.clip = nullptr;
        } else if (op == CMD_SFX) {
            int best = 0;
            for (int i = 0; i < 4; i++) {
                if (!sfx[i].clip) { best = i; break; }
                if (sfx_age[i] < sfx_age[best]) best = i;
            }
            sfx[best].start(&CLIPS[arg]);
            sfx_age[best] = ++sfx_clock;
        }
    }
    q_tail.store(t, std::memory_order_release);
}

}  // namespace

void audio_init() {
    music.clip = nullptr;
    for (auto& v : sfx) v.clip = nullptr;
}

void audio_play_music(ClipId id) { push((uint16_t)((CMD_MUSIC << 8) | id)); }
void audio_stop_music() { push((uint16_t)(CMD_STOP << 8)); }
void audio_sfx(ClipId id) { push((uint16_t)((CMD_SFX << 8) | id)); }
void audio_set_volume(int v) { g_volume.store(v < 0 ? 0 : (v > 10 ? 10 : v)); }
int audio_get_volume() { return g_volume.load(); }

void audio_render(int16_t* out, int n) {
    run_commands();
    int vol = g_volume.load(std::memory_order_relaxed);
    for (int i = 0; i < n; i++) {
        int m = (music.next() * MUSIC_GAIN) >> 8;
        last_music = m;
        if (fade_left > 0) {
            m += (fade_level * fade_left) >> 8;
            fade_left--;
        }
        int s = 0;
        for (auto& v : sfx)
            if (v.clip) s += v.next();
        int mix = m + ((s * SFX_GAIN) >> 8);
        mix = (mix * vol) / 10;
        if (mix > 32767) mix = 32767;
        if (mix < -32768) mix = -32768;
        out[i] = (int16_t)mix;
    }
}
