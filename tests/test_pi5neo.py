import os
import sys
import types
import unittest

sent = []


class FakeSpi:
    max_speed_hz = 0

    def open(self, bus, device):
        pass

    def xfer3(self, data):
        sent.append(list(data))

    def close(self):
        pass


sys.modules['spidev'] = types.SimpleNamespace(SpiDev=FakeSpi)
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'lib'))

from pi5neo import EPixelType, Pi5Neo  # noqa: E402

HIGH, LOW = 0xF8, 0xC0


def bits(byte):
    return [HIGH if byte & (1 << (7 - i)) else LOW for i in range(8)]


class Pi5NeoTest(unittest.TestCase):
    def setUp(self):
        sent.clear()

    def strip(self, count=2, pixel_type=EPixelType.GRB):
        return Pi5Neo('/dev/spidev0.0', count, pixel_type=pixel_type, quiet_mode=True)

    def test_grb_order(self):
        strip = self.strip()
        strip.set_led_color(0, 1, 2, 3)
        strip.update_strip(None)
        self.assertEqual(sent[-1][:24], bits(2) + bits(1) + bits(3))

    def test_rgbw_has_32_bytes_per_led(self):
        strip = self.strip(1, EPixelType.RGBW)
        strip.set_led_color(0, 1, 2, 3, 4)
        strip.update_strip(None)
        self.assertEqual(sent[-1][:32], bits(1) + bits(2) + bits(3) + bits(4))

    def test_out_of_range_values_are_clamped(self):
        strip = self.strip(1)
        strip.set_led_color(0, 300, -5, 256)
        strip.update_strip(None)
        self.assertEqual(sent[-1][:24], bits(0) + bits(255) + bits(255))

    def test_frame_ends_with_idle_low_bytes(self):
        strip = self.strip(1)
        strip.update_strip(None)
        frame = sent[-1]
        self.assertGreater(len(frame), 24)
        self.assertEqual(set(frame[24:]), {0})

    def test_sending_on_closed_device_raises(self):
        strip = self.strip(1)
        strip.close()
        with self.assertRaises(RuntimeError):
            strip.update_strip(None)


if __name__ == '__main__':
    unittest.main()
