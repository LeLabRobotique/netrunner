#!/usr/bin/env python3
"""
NETRUNNER // Virtual Keyboard Device
Creates a fake keyboard via uinput so SDL2 initializes touch input
properly on Raspberry Pi without a physical keyboard connected.
Runs as a background daemon — exits when parent process ends.
"""

import os
import sys
import struct
import fcntl
import time

# uinput constants
UI_SET_EVBIT  = 0x40045564
UI_SET_KEYBIT = 0x40045565
UI_DEV_CREATE = 0x5501
UI_DEV_DESTROY = 0x5502
EV_KEY = 0x01
KEY_ESC = 1
BUS_USB = 0x03

# uinput_user_dev struct: name(80) + id(bus,vendor,product,version) + ff_effects_max + abs arrays
UINPUT_USER_DEV_FMT = "80sHHHHI" + "i" * 256  # 4 * 64 abs values

def create_virtual_keyboard():
    """Create a virtual keyboard device via /dev/uinput."""
    uinput_path = None
    for path in ["/dev/uinput", "/dev/input/uinput"]:
        if os.path.exists(path):
            uinput_path = path
            break
    
    if uinput_path is None:
        # Try loading the module
        os.system("modprobe uinput 2>/dev/null")
        time.sleep(0.3)
        if os.path.exists("/dev/uinput"):
            uinput_path = "/dev/uinput"
        else:
            print("virtual_kb: /dev/uinput not found, skipping", file=sys.stderr)
            return None
    
    try:
        fd = os.open(uinput_path, os.O_WRONLY | os.O_NONBLOCK)
    except PermissionError:
        print("virtual_kb: permission denied on /dev/uinput (need sudo)", file=sys.stderr)
        return None
    except Exception as e:
        print(f"virtual_kb: cannot open uinput: {e}", file=sys.stderr)
        return None
    
    # Enable EV_KEY
    fcntl.ioctl(fd, UI_SET_EVBIT, EV_KEY)
    # Enable just KEY_ESC (minimal keyboard)
    fcntl.ioctl(fd, UI_SET_KEYBIT, KEY_ESC)
    
    # Write device info
    name = b"Netrunner Virtual Keyboard"
    dev_data = struct.pack(UINPUT_USER_DEV_FMT,
                           name,
                           BUS_USB, 0x1234, 0x5678, 1,  # bus, vendor, product, version
                           0,  # ff_effects_max
                           *([0] * 256))  # absmax + absmin + absfuzz + absflat
    os.write(fd, dev_data)
    
    # Create the device
    fcntl.ioctl(fd, UI_DEV_CREATE)
    return fd


def main():
    fd = create_virtual_keyboard()
    if fd is None:
        sys.exit(0)  # Non-fatal — app will try to work without it
    
    print("virtual_kb: virtual keyboard created, waiting for parent to exit...")
    
    # Keep alive until parent process exits
    try:
        while True:
            # Check if parent is still alive (PPID becomes 1 when parent dies)
            if os.getppid() == 1:
                break
            time.sleep(2)
    except KeyboardInterrupt:
        pass
    finally:
        try:
            fcntl.ioctl(fd, UI_DEV_DESTROY)
            os.close(fd)
        except Exception:
            pass
        print("virtual_kb: cleaned up")


if __name__ == "__main__":
    main()
