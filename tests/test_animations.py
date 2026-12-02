"""Offline validation for the six software-driven Windows animations."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mk1300.windows_gui import MK1300App
from mk1300.layout import KEYBOARD_LAYOUT


def main():
    app = MK1300App.__new__(MK1300App)
    effects = ["Rainbow Wave", "Inferno", "Ocean Flow", "Neon Breathing", "Matrix Rain", "Ripple"]
    frames = 0
    for effect in effects:
        for phase in (0.0, 1.7, 5.2):
            colors = app._animation_frame(effect, phase, 0.73, "Left to right")
            assert len(colors) == len(KEYBOARD_LAYOUT) == 61
            assert all(len(rgb) == 3 for rgb in colors)
            assert all(isinstance(c, int) and 0 <= c <= 255 for rgb in colors for c in rgb)
            frames += 1
    print(f"PASS: {len(effects)} effects, {frames} generated frames, 61 valid RGB keys per frame.")


if __name__ == "__main__":
    main()
