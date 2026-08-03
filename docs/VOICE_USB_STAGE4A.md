# Voice USB Stage 4A

The voice module is connected to the DK-2500 USB Hub. Stage 4A only detects the USB device or candidates.

Current scope:

- No speech recognition.
- No semantic command parsing.
- No voice control.
- No destructive serial probing.
- Unknown protocol is allowed and does not fail RC3.

Run:

```bash
.venv/bin/python scripts/test_voice_usb_probe.py
```

A future voice-control stage needs the module protocol document or a confirmed serial/HID/audio interface.
