# RC12 Multi-Layer Product Experience

RC12 turns the previous dashboard shell into a layered product experience for
indoor demonstration and operations review.

## Local product console

Run:

```bash
bash scripts/run_rc12_product_console.sh
```

Headless showcase:

```bash
bash scripts/run_rc12_visual_acceptance.sh
```

Pages:

- Overview / command center
- Perception layer
- Safety fusion explanation
- Operations timeline
- Sensor topology
- Data pipeline
- Readiness matrix
- Annotation / training / evaluation workflow
- Voice workbench
- Truthfulness claims
- Demo
- Health

The UI is display-only. It does not change fusion, risk, sensor drivers,
alerts, STM32, or voice control.

## Web dashboard

Run:

```bash
bash scripts/run_rc12_web_dashboard.sh
```

Open:

- `http://127.0.0.1:8016`
- `http://<DK2500_IP>:8016`

Performance options:

- `?lite=1` disables camera frame polling.
- `?fps=1` lowers frame refresh.
- `?tab=overview` scrolls to an initial section.

The web server uses Python standard-library `http.server` only and static
HTML/CSS/JS. No npm, React, Vue, CDN, ROS, or Qt is used.

