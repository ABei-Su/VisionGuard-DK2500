# RC1 Troubleshooting

## No OpenCV Window

Check:

```bash
echo $DISPLAY
echo $WAYLAND_DISPLAY
```

If both are empty, run with `--headless` or enable X11 forwarding.

## NPU Not Used

Run:

```bash
.venv/bin/python scripts/probe_openvino_devices.py
```

If NPU is not listed in `available_devices`, RC1 falls back to CPU. Do not claim NPU execution in that case.

## Camera Open Fails

Check:

```bash
ls /dev/video0 /dev/video2 /dev/video4
```

Do not change the RC1 mapping unless the hardware mapping is revalidated.

## LiDAR Fails

Check:

```bash
ls /dev/ttyUSB0
```

The LiDAR bottom layer should not be modified for RC1.

## NNCF Missing

`quantize_openvino_nncf.py` prints `NNCF_NOT_INSTALLED`. RC1 does not install packages automatically.

