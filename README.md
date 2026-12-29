# Triples

A card game of spotting triples, at https://set.ruck.io. Every card has four features (count, colour, shape and fill),
each in three kinds; three cards are a triple when each feature is all the same or all different on the three.

- **Easy**: the 27 solid cards.
- **Normal**: all 81 cards.
- **Install**: it is a PWA (manifest, icons, service worker). Add it to the home screen to play full screen; the
  games then work offline. The helper downloads its models on first use and keeps them.
- **Helper**: photograph real cards on a table; the device finds and reads them and shows any triples. It runs two
  small models with ONNX Runtime Web (WebGPU, or WebAssembly where WebGPU isn't available), and the photo never leaves
  the device. The models are trained on synthetic photos: see [vision/README.md](vision/README.md).

Built with SvelteKit (static adapter) and [@ruckc/truss-ui](https://truss.ruck.io).

```sh
mise install && mise run install
mise run dev      # http://localhost:5173
mise run check && mise run test && mise run build
```

CI runs on the enzarb runners (`.github/workflows/ci.yml`). Every push is checked; main is published to GitHub Pages,
served at set.ruck.io through `static/CNAME`.
