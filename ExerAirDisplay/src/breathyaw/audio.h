// Audio mixer: one music channel plus four sound-effect voices, 22050 Hz mono.
// The game thread calls the audio_play/stop functions; the platform's audio
// thread (SDL callback / ESP32 I2S task) calls audio_render(). The two sides
// only share a small lock-free command queue.
#pragma once
#include <stdint.h>
#include "assets_audio.h"

void audio_init();
void audio_play_music(ClipId id);        // replaces whatever is on the music channel
void audio_stop_music();
void audio_sfx(ClipId id);
void audio_set_volume(int v);            // 0..10
int audio_get_volume();
void audio_render(int16_t* out, int n);  // fill n mono samples
