"""NeoPixel (WS2812 / SK6812) strip driver over SPI."""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from enum import Enum
from typing import Optional

from .spi import SpiDevice, SpiError

log = logging.getLogger(__name__)


class PixelType(Enum):
    """Supported NeoPixel colour channel orderings."""
    RGB = 'RGB'
    GRB = 'GRB'
    RGBW = 'RGBW'
    GRBW = 'GRBW'


@dataclass
class LEDColor:
    """An RGB or RGBW colour (0-255 per channel)."""
    red: int = 0
    green: int = 0
    blue: int = 0
    white: int = 0


# Each NeoPixel bit is sent as one SPI byte: mostly high for a 1, mostly low for a 0
_BIT_HIGH = 0xF8
_BIT_LOW = 0xC0

# Encoded bytes for every value, built once
_ENCODED = [
    bytes(_BIT_HIGH if (value & (1 << (7 - i))) else _BIT_LOW for i in range(8))
    for value in range(256)
]

# The strip latches after the data line stays low for this long (WS2812: 50us, SK6812: 80us)
_RESET_SECONDS = 100e-6


def _clamp(value) -> int:
    return max(0, min(255, int(value)))


class NeoPixelStrip:
    """Drive a NeoPixel strip over an SPI device such as /dev/spidev0.0."""

    def __init__(
        self,
        spi_device: str = '/dev/spidev0.0',
        num_leds: int = 10,
        spi_speed_khz: int = 800,
        pixel_type: PixelType = PixelType.GRB,
    ):
        if not isinstance(pixel_type, PixelType):
            raise ValueError('Invalid pixel_type: %r' % (pixel_type,))
        self.num_leds = num_leds
        self.pixel_type = pixel_type
        self.spi_speed = spi_speed_khz * 1024 * 8
        self.bytes_per_led = 32 if pixel_type in (PixelType.RGBW, PixelType.GRBW) else 24

        # Trailing zero bytes keep the line low after the last LED so that it latches
        self._reset_bytes = int(_RESET_SECONDS * self.spi_speed / 8) + 1
        self.led_state: list[LEDColor] = [LEDColor() for _ in range(num_leds)]

        self._spi = SpiDevice(spi_device, self.spi_speed)  # raises SpiError
        log.info('Opened SPI device: %s', spi_device)
        time.sleep(0.1)
        self.update_strip()

    @property
    def is_open(self) -> bool:
        return self._spi is not None and self._spi.is_open

    def close(self) -> None:
        if self._spi is not None:
            self._spi.close()

    def encode(self, red: int, green: int, blue: int, white: int = 0) -> bytes:
        """SPI bytes for one LED, ordered for this strip's pixel type."""
        r, g, b, w = (_ENCODED[_clamp(v)] for v in (red, green, blue, white))
        order = {
            PixelType.RGB: (r, g, b),
            PixelType.GRB: (g, r, b),
            PixelType.RGBW: (r, g, b, w),
            PixelType.GRBW: (g, r, b, w),
        }[self.pixel_type]
        return b''.join(order)

    def clear_strip(self) -> None:
        self.fill_strip(0, 0, 0, 0)

    def fill_strip(self, red: int = 0, green: int = 0, blue: int = 0, white: int = 0) -> None:
        self.led_state = [LEDColor(red, green, blue, white) for _ in range(self.num_leds)]

    def set_led_color(self, index: int, red: int, green: int, blue: int, white: int = 0) -> bool:
        """Set one LED. Returns False if the index is out of range."""
        if 0 <= index < self.num_leds:
            self.led_state[index] = LEDColor(red, green, blue, white)
            return True
        return False

    def get_led_color(self, index: int) -> Optional[LEDColor]:
        if 0 <= index < self.num_leds:
            c = self.led_state[index]
            return LEDColor(c.red, c.green, c.blue, c.white)
        return None

    def update_strip(self, sleep_duration: Optional[float] = 0.1) -> None:
        """Send the current LED state, then wait `sleep_duration` seconds (None to skip)."""
        if not self.is_open:
            raise SpiError('SPI device is not open')
        frame = b''.join(self.encode(c.red, c.green, c.blue, c.white) for c in self.led_state)
        self._spi.write(frame + bytes(self._reset_bytes))
        if sleep_duration is not None:
            time.sleep(sleep_duration)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        try:
            self.clear_strip()
            self.update_strip(sleep_duration=None)
        finally:
            self.close()
        return False
