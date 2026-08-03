# RC11 Final Consolidation Pack

RC11 is the final indoor/productization consolidation layer for VisionGuard. It adds a cleaner product console, a standard-library web dashboard, full readiness reporting, and voice USB read-only status.

## Run

```bash
bash scripts/run_rc11_product_console.sh
bash scripts/run_rc11_web_dashboard.sh
bash scripts/run_rc11_full_final_showcase.sh
```

Web: `http://127.0.0.1:8015` or `http://<DK2500_IP>:8015`.

RC11 does not modify sensor drivers, fusion, TTC/risk/alert logic, YOLO internals, old RC main scripts, STM32, or alerts.
