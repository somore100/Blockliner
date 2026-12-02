# Screenshots and recordings still needed

The README and website use two real screenshots (`nodes-layer.png`, `blocks-layer.png`). These are not captured yet; please take them from the current app on a real desktop, not mock-ups.

- [ ] Files layer (a project with a few files and import wires)
- [ ] Code layer (generated code, ideally showing an edit syncing back)
- [ ] UI designer with a window open
- [ ] The same node shown in two languages
- [ ] Demo recording (GIF or MP4, under 10 MB), in this order: open a project, create a node, add blocks, connect nodes, switch language, view the generated code, edit the code, export
- [ ] `docs/social-preview.png` at 1280x640 (see below)

## Social preview PNG

GitHub accepts PNG or JPG only. `docs/social-preview.svg` is the design. On Linux, from the repository folder:

    rsvg-convert -w 1280 -h 640 docs/social-preview.svg -o docs/social-preview.png

(`dnf install librsvg2-tools`), or open the SVG in a browser and save a 1280x640 screenshot. Then upload it under Settings > General > Social preview.
