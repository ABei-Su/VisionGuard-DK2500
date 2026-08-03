# RC10 Voice Module Read-Only Integration

The AI voice module is physically connected over USB, but USB enumeration does
not confirm its command protocol.

Current candidate:

```text
/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0
```

RC10 only performs read-only probing:

- enumerate candidate serial devices
- open candidate port with read timeout
- scan common baud rates
- read ASCII/binary preview if the module emits data
- write JSON/Markdown status reports

RC10 does not:

- send playback commands
- send unknown protocol bytes
- trigger alerts
- control STM32
- treat protocol unknown as a failure

Future safe integration requires a protocol document or a confirmed known
response. Until then, Web UI and Product Console must show:

- voice USB candidate present or absent
- protocol confirmed = false
- read only = true
- commands sent = false
