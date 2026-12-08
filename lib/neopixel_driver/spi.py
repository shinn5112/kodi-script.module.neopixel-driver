"""Minimal SPI access through the Linux spidev ioctl interface.

Pure Python (fcntl + ctypes), so no compiled module is needed. It talks to the
same /dev/spidevX.Y nodes the C 'spidev' module uses.
"""
import ctypes
import fcntl
import os
import struct

_SPI_IOC_MAGIC = 0x6B
_IOC_WRITE = 1
DEFAULT_BUFSIZ = 4096
BUFSIZ_PATH = '/sys/module/spidev/parameters/bufsiz'


def _iow(number, size):
    """Linux _IOW(): direction in bits 30-31, size in 16-29, type in 8-15, number in 0-7."""
    return (_IOC_WRITE << 30) | (size << 16) | (_SPI_IOC_MAGIC << 8) | number


class _Transfer(ctypes.Structure):
    """struct spi_ioc_transfer from <linux/spi/spidev.h>."""
    _fields_ = [
        ('tx_buf', ctypes.c_uint64),
        ('rx_buf', ctypes.c_uint64),
        ('len', ctypes.c_uint32),
        ('speed_hz', ctypes.c_uint32),
        ('delay_usecs', ctypes.c_uint16),
        ('bits_per_word', ctypes.c_uint8),
        ('cs_change', ctypes.c_uint8),
        ('tx_nbits', ctypes.c_uint8),
        ('rx_nbits', ctypes.c_uint8),
        ('word_delay_usecs', ctypes.c_uint8),
        ('pad', ctypes.c_uint8),
    ]


SPI_IOC_WR_MODE = _iow(1, 1)
SPI_IOC_WR_BITS_PER_WORD = _iow(3, 1)
SPI_IOC_WR_MAX_SPEED_HZ = _iow(4, 4)
SPI_IOC_MESSAGE_1 = _iow(0, ctypes.sizeof(_Transfer))


class SpiError(Exception):
    pass


def _bufsiz():
    try:
        with open(BUFSIZ_PATH) as handle:
            return int(handle.read().strip())
    except (OSError, ValueError):
        return DEFAULT_BUFSIZ


class SpiDevice:
    """A write-only SPI device (mode 0, 8 bits per word)."""

    def __init__(self, path, speed_hz):
        self.speed_hz = speed_hz
        try:
            self._fd = os.open(path, os.O_RDWR)
        except OSError as error:
            raise SpiError('Cannot open %s: %s' % (path, error))
        try:
            fcntl.ioctl(self._fd, SPI_IOC_WR_MODE, struct.pack('B', 0))
            fcntl.ioctl(self._fd, SPI_IOC_WR_BITS_PER_WORD, struct.pack('B', 8))
            fcntl.ioctl(self._fd, SPI_IOC_WR_MAX_SPEED_HZ, struct.pack('I', speed_hz))
        except OSError as error:
            os.close(self._fd)
            self._fd = None
            raise SpiError('Cannot configure %s: %s' % (path, error))
        self.chunk_size = _bufsiz()

    @property
    def is_open(self):
        return self._fd is not None

    def write(self, data):
        """Send bytes. Data over the driver's buffer size goes out in several transfers."""
        if self._fd is None:
            raise SpiError('SPI device is closed')
        data = bytes(data)
        for start in range(0, len(data), self.chunk_size):
            chunk = data[start:start + self.chunk_size]
            buffer = ctypes.create_string_buffer(chunk, len(chunk))
            transfer = _Transfer(
                tx_buf=ctypes.addressof(buffer), len=len(chunk),
                speed_hz=self.speed_hz, bits_per_word=8,
            )
            try:
                fcntl.ioctl(self._fd, SPI_IOC_MESSAGE_1, transfer)
            except OSError as error:
                raise SpiError('SPI write failed: %s' % error)

    def close(self):
        if self._fd is not None:
            try:
                os.close(self._fd)
            finally:
                self._fd = None
