# External Host-Consumer Portability Example

Demonstrates an independent third-party React host application consuming only the compiled `srams-gis` library outputs (`dist-lib/react.js`, `dist-lib/core.js`, `dist-lib/contracts.js`, `dist-lib/srams-gis.css`) without importing any SRAMS website shell modules (`Navbar`, router, `HomePage`).

Run from `srams-gis/`:

```powershell
npm.cmd run build:lib
npx.cmd vite build --config examples/host-consumer/vite.config.js
node examples/host-consumer/verify-host.mjs
```
