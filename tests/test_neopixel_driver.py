import ctypes
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'lib'))

from neopixel_driver import NeoPixelStrip, PixelType, SpiError, spi  # noqa: E402
from neopixel_driver import strip as strip_module  # noqa: E402

HIGH, LOW = 0xF8, 0xC0


def bits(byte):
    return [HIGH if byte & (1 << (7 - i)) else LOW for i in range(8)]


class SpiIoctlTests(unittest.TestCase):
    def test_request_numbers_match_the_kernel_header(self):
        self.assertEqual(ctypes.sizeof(spi._Transfer), 32)
        self.assertEqual(spi.SPI_IOC_WR_MODE, 0x40016B01)
        self.assertEqual(spi.SPI_IOC_WR_BITS_PER_WORD, 0x40016B03)
        self.assertEqual(spi.SPI_IOC_WR_MAX_SPEED_HZ, 0x40046B04)
        self.assertEqual(spi.SPI_IOC_MESSAGE_1, 0x40206B00)

    def test_large_writes_are_split_in_order(self):
        calls = []

        def fake_ioctl(fd, request, arg):
            if request == spi.SPI_IOC_MESSAGE_1:
                calls.append(ctypes.string_at(arg.tx_buf, arg.len))

        with mock.patch.object(spi.os, 'open', return_value=99), \
                mock.patch.object(spi.fcntl, 'ioctl', fake_ioctl), \
                mock.patch.object(spi, '_bufsiz', return_value=4):
            spi.SpiDevice('/dev/spidev0.0', 6000000).write(bytes(range(10)))
        self.assertEqual(calls, [bytes([0, 1, 2, 3]), bytes([4, 5, 6, 7]), bytes([8, 9])])

    def test_open_failure_is_reported(self):
        with mock.patch.object(spi.os, 'open', side_effect=OSError('nope')):
            with self.assertRaises(SpiError):
                spi.SpiDevice('/dev/spidev0.0', 1000)


class FakeSpi:
    def __init__(self, path, speed_hz):
        self.sent = []
        self.is_open = True

    def write(self, data):
        self.sent.append(bytes(data))

    def close(self):
        self.is_open = False


class StripTests(unittest.TestCase):
    def strip(self, count=2, pixel_type=PixelType.GRB):
        with mock.patch.object(strip_module, 'SpiDevice', FakeSpi), mock.patch.object(strip_module.time, 'sleep'):
            return NeoPixelStrip('/dev/spidev0.0', count, pixel_type=pixel_type)

    def test_grb_order(self):
        strip = self.strip()
        strip.set_led_color(0, 1, 2, 3)
        strip.update_strip(None)
        self.assertEqual(list(strip._spi.sent[-1][:24]), bits(2) + bits(1) + bits(3))

    def test_rgbw_has_32_bytes_per_led(self):
        strip = self.strip(1, PixelType.RGBW)
        strip.set_led_color(0, 1, 2, 3, 4)
        strip.update_strip(None)
        self.assertEqual(list(strip._spi.sent[-1][:32]), bits(1) + bits(2) + bits(3) + bits(4))

    def test_out_of_range_values_are_clamped(self):
        strip = self.strip(1)
        strip.set_led_color(0, 300, -5, 256)
        strip.update_strip(None)
        self.assertEqual(list(strip._spi.sent[-1][:24]), bits(0) + bits(255) + bits(255))

    def test_frame_ends_with_idle_low_bytes(self):
        strip = self.strip(1)
        strip.update_strip(None)
        frame = strip._spi.sent[-1]
        self.assertEqual(len(frame), 24 + strip._reset_bytes)
        self.assertEqual(frame[24:], bytes(strip._reset_bytes))

    def test_index_out_of_range_and_closed_device(self):
        strip = self.strip(1)
        self.assertFalse(strip.set_led_color(5, 1, 1, 1))
        strip.close()
        with self.assertRaises(SpiError):
            strip.update_strip(None)


if __name__ == '__main__':
    unittest.main()
