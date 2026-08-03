# G60 Stage A Bringup

Stage A adds an independent read-only NMEA0183 parser/test path for the WHEELTEC / G60 GPS-Beidou GNSS module. It is not connected to RC5 and does not participate in risk fusion.

## Current Device

G60 by-id:

```bash
/dev/serial/by-id/usb-1a86_USB_Single_Serial_5A9B010507-if00
```

Current tty:

```bash
/dev/ttyACM1
```

Correct baud:

```bash
9600
```

Bauds checked and not correct for this unit: `115200`, `38400`, `57600`, `4800`.

## Observed NMEA

At 9600 baud the module outputs NMEA0183 sentences including:

- `GNGGA`
- `GNRMC`
- `GPGSA`
- `BDGSA`
- `GLGSA`
- `GPGSV` / `BDGSV` / `GLGSV`
- `GPTXT`

Example indoor no-fix output:

```text
$GNGGA,,,,,,0,00,25.5,,,,,,*64
$GNRMC,,V,,,,,,,,,,M*4E
$GPTXT,01,01,01,ANTENNA OK*35
```

`ANTENNA OK` means the antenna connection is detected. Indoor no-fix is normal: `fix_quality=0`, `satellites=00`, and RMC status `V` indicate the module is connected but has no valid position fix yet.

## Safety Boundary

G60 is a GNSS/GPS/Beidou positioning module. It is not a replacement for H30 IMU.

Stage A is independent parser/display only:

- no RC5 integration
- no risk fusion
- no alerts
- no GNSS configuration commands
- no saved GNSS configuration
- no ROS/ROS2 package copied into the current non-ROS project

Before any outdoor fusion or decision logic, first collect open-sky data and verify fix quality, speed, course, and satellite visibility.
