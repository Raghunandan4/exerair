// Level data. See levels.cpp for the legend and how to edit or add levels.
#pragma once
#include <stdint.h>

#define LEVEL_ROWS 10

struct LevelDef {
    const char* name;
    const char* const (*chunks)[LEVEL_ROWS];  // each chunk is 10 rows of text, any width
    int nchunks;
    uint8_t towns[4];                         // background town layers to cycle through (0 = A ... 5 = F)
    uint8_t ntowns;
};

extern const LevelDef LEVELS[];
extern const int LEVEL_COUNT;

// Returns nullptr if every chunk is well formed, otherwise a description of the first problem.
const char* levels_validate();
