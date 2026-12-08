# NeoPixel Driver (script.module.neopixel-driver)

Kodi module that drives WS2812/SK6812 NeoPixel strips from a Raspberry Pi 4 or 5 over SPI. It is pure Python: it talks to `/dev/spidevX.Y` through the kernel's spidev ioctl interface, so no compiled `spidev` module is needed.

```python
from neopixel_driver import NeoPixelStrip, PixelType

with NeoPixelStrip("/dev/spidev0.0", 30, pixel_type=PixelType.GRB) as strip:
    strip.fill_strip(255, 80, 0)
    strip.set_led_color(0, 0, 0, 255)
    strip.update_strip()
```

Channel values are clamped to 0-255. `update_strip()` sends the whole frame followed by a short idle period so the strip latches. Errors opening or writing the device raise `SpiError`.

The encoding and strip API began as a rewrite of Pi5Neo.

## Requirements

- SPI enabled (`dtparam=spi=on`), data on GPIO10 (MOSI), common ground, level shifter recommended.
- Permission to use `/dev/spidevX.Y`.
- The ioctl request numbers are the Linux ones used on ARM and x86 (`_IOW` with the direction in the top bits).
- Strips longer than about 170 LEDs exceed spidev's default 4096 byte buffer, so the frame is sent in several transfers and may flicker. Raise it with `spidev.bufsiz=65536` on the kernel command line.

Not yet tested on hardware.

## Tests

`python3 -m unittest discover tests`
