#include "breath.h"
#include <math.h>
#include "config.h"

void Breath::reset_stats() {
    count_exhale = count_inhale = 0;
    peak_exhale = peak_inhale = 0;
}

void Breath::cancel() {
    if (active) need_release_ = true;
    active = started = false;
    effort = 0;
}

void Breath::update(float pressure, const BreathConfig& c, bool armed) {
    started = false;
    if (cooldown_ > 0) cooldown_--;

    int8_t d = pressure >= 0 ? 1 : -1;
    float mag = fabsf(pressure);
    float target = d > 0 ? c.target_exhale : c.target_inhale;
    if (target < 1.0f) target = 1.0f;
    bool allowed = c.mode == BREATH_BOTH || (c.mode == BREATH_EXHALE_ONLY && d > 0) ||
                   (c.mode == BREATH_INHALE_ONLY && d < 0);

    float start_thr = target * BREATH_START_FRACTION;
    if (start_thr < BREATH_MIN_START) start_thr = BREATH_MIN_START;
    float release_thr = target * BREATH_RELEASE_FRACTION;
    if (release_thr > start_thr * 0.8f) release_thr = start_thr * 0.8f;

    float e = mag / (target * BREATH_FULL_FRACTION);
    level = allowed ? e : 0;
    level_dir = d;

    if (mag < release_thr) need_release_ = false;
    if (!armed) {
        if (active || mag >= start_thr) need_release_ = true;  // a breath in progress must end first
        active = false;
        effort = 0;
        return;
    }
    if (d > 0 && mag > peak_exhale) peak_exhale = mag;
    if (d < 0 && mag > peak_inhale) peak_inhale = mag;

    if (!active) {
        if (allowed && mag >= start_thr && cooldown_ == 0 && !need_release_) {
            active = true;
            started = true;
            dir = d;
            cooldown_ = BREATH_MIN_INTERVAL_TICKS;
            if (d > 0) count_exhale++; else count_inhale++;
        }
    } else if (d != dir || mag < release_thr) {
        active = false;
    }
    effort = active ? (e > 1.0f ? 1.0f : e) : 0;
}
