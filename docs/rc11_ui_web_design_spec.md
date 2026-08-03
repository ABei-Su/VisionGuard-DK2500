# RC11 UI and Web Design Spec

RC11 uses a blue-black modern product style, not brown industrial colors. The local UI focuses on fewer large cards and larger metrics. The web dashboard uses static HTML/CSS/JS and Python standard-library `http.server`.

## Web performance

- State polling defaults to 1000 ms.
- Camera frame refresh defaults to low FPS.
- `?lite=1` disables frame loading.
- `?fps=1` lowers frame refresh.
- API returns last known snapshots and does not open devices per request.

Preview files are exported to `reports/rc11/web_preview/` with relative `./style.css` and `./app.js`. If HTML source appears, open it in a browser instead of a text editor.
