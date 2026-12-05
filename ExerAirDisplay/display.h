// LovyanGFX setup for the ExerAir display unit
#pragma once
#define LGFX_USE_V1
#include <LovyanGFX.hpp>
#include "config.h"

class LGFX : public lgfx::LGFX_Device {
#if PANEL_IS_ILI9488
  lgfx::Panel_ILI9488 _panel;
#else
  lgfx::Panel_ST7796 _panel;
#endif
  lgfx::Bus_SPI _bus;
#if USE_TOUCH
  lgfx::Touch_XPT2046 _touch;
#endif

public:
  LGFX() {
    {
      auto cfg = _bus.config();
      cfg.spi_host    = SPI2_HOST;
      cfg.spi_mode    = 0;
      cfg.freq_write  = SPI_WRITE_HZ;
      cfg.freq_read   = SPI_READ_HZ;
      cfg.spi_3wire   = false;
      cfg.use_lock    = true;
      cfg.dma_channel = SPI_DMA_CH_AUTO;
      cfg.pin_sclk    = TFT_SCLK;
      cfg.pin_mosi    = TFT_MOSI;
      cfg.pin_miso    = TFT_MISO;
      cfg.pin_dc      = TFT_DC;
      _bus.config(cfg);
      _panel.setBus(&_bus);
    }
    {
      auto cfg = _panel.config();
      cfg.pin_cs           = TFT_CS;
      cfg.pin_rst          = TFT_RST;
      cfg.pin_busy         = -1;
      cfg.panel_width      = 320;
      cfg.panel_height     = 480;
      cfg.offset_x         = 0;
      cfg.offset_y         = 0;
      cfg.offset_rotation  = 0;
      cfg.dummy_read_pixel = 8;
      cfg.dummy_read_bits  = 1;
      cfg.readable         = TFT_MISO >= 0;   // rev E: SDO not wired, so no panel reads
      cfg.invert           = false;
      cfg.rgb_order        = false;
      cfg.dlen_16bit       = false;
      cfg.bus_shared       = true;
      _panel.config(cfg);
    }
#if USE_TOUCH
    {
      auto cfg = _touch.config();
      cfg.x_min = 0;
      cfg.x_max = 319;
      cfg.y_min = 0;
      cfg.y_max = 479;
#if TOUCH_USE_IRQ
      cfg.pin_int = TOUCH_IRQ_PIN;   // read only while T_IRQ is low (finger down)
#else
      cfg.pin_int = -1;              // poll; T_IRQ is wired on rev E but not used
#endif
      cfg.offset_rotation = 0;
      cfg.freq = TOUCH_SPI_HZ;
      cfg.pin_cs = TOUCH_CS;
#if TOUCH_SEPARATE_BUS
      cfg.bus_shared = false;
      cfg.spi_host = SPI3_HOST;   // its own SPI bus
      cfg.pin_sclk = TOUCH_SCLK;
      cfg.pin_mosi = TOUCH_MOSI;
      cfg.pin_miso = TOUCH_MISO;
#else
      cfg.bus_shared = true;
      cfg.spi_host = SPI2_HOST;   // same bus as the display
      cfg.pin_sclk = TFT_SCLK;
      cfg.pin_mosi = TFT_MOSI;
      cfg.pin_miso = TFT_MISO;
#endif
      _touch.config(cfg);
      _panel.setTouch(&_touch);
    }
#endif
    setPanel(&_panel);
  }
};
