// ExerAir display unit - build settings and pins (main board rev E)
#pragma once

// ---------------- display ----------------
// The red 3.5" 14-pin module is usually ILI9488. If colours look wrong, set this to 0 (ST7796).
#define PANEL_IS_ILI9488 1
// 1 = landscape (480 x 320). Use 3 if the picture comes out upside down.
#define TFT_ROTATION 3
// 27 MHz is safe on jumper wires. Try 40000000 on the soldered board.
#define SPI_WRITE_HZ 27000000
#define SPI_READ_HZ  16000000

// Rev E: the LCD header (J6) runs straight off the ESP's right-hand pins, one row each.
#define TFT_MOSI  3     // LCD 6 SDI
#define TFT_SCLK  8     // LCD 7 SCK
#define TFT_MISO -1     // LCD 9 SDO is not connected on rev E (the panel is never read back)
#define TFT_CS   10     // LCD 3 CS
#define TFT_DC   46     // LCD 5 DC/RS (strapping pin: fine, the LCD input never drives it)
#define TFT_RST   9     // LCD 4 RESET
#define TFT_BL   18     // LCD 8 LED, straight from the GPIO (no transistor on rev E)

// ---------------- touch (XPT2046 on the LCD module) ----------------
#define USE_TOUCH 1
// 1 = touch on its own pins (rev E board). 0 = shares the display's SPI lines.
#define TOUCH_SEPARATE_BUS 1
#define TOUCH_CS   15   // LCD 11 T_CS
#define TOUCH_SCLK 16   // LCD 10 T_CLK  (only used when TOUCH_SEPARATE_BUS is 1)
#define TOUCH_MOSI  7   // LCD 12 T_DIN  (only used when TOUCH_SEPARATE_BUS is 1)
#define TOUCH_MISO  6   // LCD 13 T_DO   (only used when TOUCH_SEPARATE_BUS is 1)
#define TOUCH_IRQ_PIN 5 // LCD 14 T_IRQ
// 1 = skip the touch SPI read while T_IRQ says nobody is touching. 0 = poll every 20 ms (works
// whether or not T_IRQ is soldered). Try 1 once the board is built; go back to 0 if touch goes dead.
#define TOUCH_USE_IRQ 0
#define TOUCH_SPI_HZ 1000000

// ---------------- onboard RGB LED ----------------
// The dev board's RGB LED data line is GPIO48 on most S3 boards (DevKitC-1 v1.0 and clones) and
// GPIO38 on DevKitC-1 v1.1. On rev E both carry I2S (BCLK 48, LRCK 38). "Off" is sent to both at
// boot, before sound starts: the LED only takes new data after a pause in its data line, and the
// I2S clocks run without pauses, so it should stay off. If it flickers, that's harmless.
#define RGB_LED_OFF 1

// Backlight drive. Rev E board and jumper wires (LED pin straight from the GPIO): 0.
// Rev C board (LED through the BC327 PNP, R7 pull-up): 1.
#define BL_ACTIVE_LOW 0

// ---------------- buttons (switch to GND, internal pull-ups, pressed = LOW) ----------------
// From the rev E layout: J4 D-pad (board A rows 6-9) and J5 A/B/X/Y (board B, right edge).
// None of these clash with the display, touch, I2S amp or core UART pins.
//   Dashboard UI: D-pad moves, A = select, B = back. Confirmation pop-ups: Y = yes, X = cancel.
//   BreathYaw:    A = start / jump / select, B = pause / back, UP = small hop, LEFT / RIGHT = move.
//                 Leave the game from the pause menu (Exit) or with B on the title screen.
#define BTN_UP_PIN    41   // J4 UP
#define BTN_DOWN_PIN   2   // J4 DOWN
#define BTN_LEFT_PIN  40   // J4 LEFT
#define BTN_RIGHT_PIN 42   // J4 RIGHT
#define BTN_A_PIN     39   // J5 A
#define BTN_B_PIN     14   // J5 B
#define BTN_X_PIN     12   // J5 X
#define BTN_Y_PIN     13   // J5 Y
// Set to 0 to ignore the GPIO buttons (for example while they are not wired yet).
#define USE_GPIO_BUTTONS 1

// ---------------- battery (rev E: R4/R5 divider from the switched battery onto GPIO1) ----------------
// Set to 0 on jumper wires: a floating GPIO1 reads random values.
#define HAS_BATTERY_SENSE 1
#define BATTERY_ADC_PIN 1
// VBAT / GPIO1 voltage. R4 = R5 halves it: 2.0. For other values use (R4 + R5) / R5.
#define BATTERY_DIVIDER 2.0f
#if HAS_BATTERY_SENSE && USE_TOUCH && TOUCH_SEPARATE_BUS && TOUCH_MISO == BATTERY_ADC_PIN
#error "GPIO1 is wired to touch T_DO: battery sense can't use it. Move T_DO or leave HAS_BATTERY_SENSE at 0."
#endif

// ---------------- core module link (ESP32-C6) ----------------
// ESP-NOW, paired by MAC address. Both units print their own MAC on the Serial Monitor at boot
// (send "m" here to print it again); the Arduino upload log shows it too ("MAC: ...").
// Put the core's MAC below, and this display's MAC in the core's DISPLAY_MAC. All zeros = not
// paired: the link stays off and the screens fall back to demo readings.
#define CORE_MAC { 0x58, 0xE6, 0xC5, 0x1C, 0x8A, 0x50 }   // core ESP32-C6
#define ESPNOW_CHANNEL 1          // must match NOW_CHANNEL on the core
#define CORE_LINK_TIMEOUT_MS 600  // the core streams P at 50 Hz: silent this long = link down
// The pogo-pin UART (rev E: GPIO4 -> R2 -> TX pad, RX pad -> R1 -> GPIO17) is no longer used.
// The pins stay listed for the pin check because the traces are on the board.
#define CORE_TX_PIN  4
#define CORE_RX_PIN 17
// No core answering: after MOCK_CONNECT_MS, "connect" falls back to a demo link like the mobile
// app's MockDeviceLink (1), or reports that the core couldn't be reached (0).
#define CORE_DEMO_IF_MISSING 1
#define MOCK_CONNECT_MS 2500
#define MOCK_FAIL_EVERY 0      // the app uses 4 (every 4th attempt fails); 0 = never fail

// ---------------- training ----------------
#define DAILY_GOAL_REPS 30     // same as core/history.py
// BreathYaw's level 1 target is the first step (5 15 35 55 75 90 120 150 175 190) above this
// percentage of the latest baseline reading. 100 = the step above the reading itself.
// The core's baseline is a maximal effort (MIP / MEP): training programs usually start at a
// fraction of it, so lower this once the clinical side picks a starting percentage.
#define BASELINE_START_PERCENT 100

// ---------------- sound: MAX98357A I2S amplifier ----------------
// Rev E: U5 sits under board A; its pins cross the elbow headers. GAIN is left open (9 dB).
#define I2S_BCLK_PIN  48      // U5 BCLK
#define I2S_LRCK_PIN  38      // U5 LRC
#define I2S_DIN_PIN   47      // U5 DIN
#define AMP_ENABLE_PIN 21     // U5 SD: HIGH = on

// ---------------- BreathYaw ----------------
// 0 = send every changed line (sharpest). 1 = alternate lines on alternate frames: about half
// the SPI traffic, so roughly double the frame rate on the slower ILI9488, with a slight scan-line look.
#define GAME_PUSH_INTERLACED 0   // 1 doubles the frame rate but moving things show twice (odd and even lines are different frames)

// ---------------- pin check ----------------
// Stops the build if two functions are given the same GPIO. Every pin wired on the board is listed,
// whether or not its feature is switched on, because the trace is there either way.
namespace pincheck {
constexpr int kPins[] = {
  TFT_MOSI, TFT_SCLK, TFT_MISO, TFT_CS, TFT_DC, TFT_RST, TFT_BL,
  TOUCH_CS, TOUCH_SCLK, TOUCH_MOSI, TOUCH_MISO, TOUCH_IRQ_PIN,
  BTN_UP_PIN, BTN_DOWN_PIN, BTN_LEFT_PIN, BTN_RIGHT_PIN, BTN_A_PIN, BTN_B_PIN, BTN_X_PIN, BTN_Y_PIN,
  BATTERY_ADC_PIN, CORE_TX_PIN, CORE_RX_PIN,
  I2S_BCLK_PIN, I2S_LRCK_PIN, I2S_DIN_PIN, AMP_ENABLE_PIN,
};
constexpr bool unique() {
  const int n = sizeof(kPins) / sizeof(kPins[0]);
  for (int i = 0; i < n; i++)
    for (int j = i + 1; j < n; j++)
      if (kPins[i] >= 0 && kPins[i] == kPins[j]) return false;
  return true;
}
static_assert(unique(), "config.h: two functions are on the same GPIO");
}  // namespace pincheck
