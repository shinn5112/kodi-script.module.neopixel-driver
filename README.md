# Pi5Neo (script.module.pi5neo)

Kodi module that drives WS2812/SK6812 NeoPixel strips from a Raspberry Pi 5 over SPI.

```python
from pi5neo import Pi5Neo, EPixelType

with Pi5Neo("/dev/spidev0.0", 30, pixel_type=EPixelType.GRB) as strip:
    strip.fill_strip(255, 80, 0)
    strip.set_led_color(0, 0, 0, 255)
    strip.update_strip()
```

Channel values are clamped to 0-255. `update_strip()` sends the whole frame followed by a short idle period so the strip latches.

## Requirements

- SPI enabled (`dtparam=spi=on`), data on GPIO10 (MOSI), common ground, level shifter recommended.
- The `spidev` Python module importable by the Python that runs Kodi.
- Permission to use `/dev/spidevX.Y`.
- Strips longer than about 170 LEDs exceed spidev's default 4096 byte buffer, so the frame is sent in several transfers and may flicker. Raise it with `spidev.bufsiz=65536` on the kernel command line.

## Tests

`python3 -m unittest discover tests`
