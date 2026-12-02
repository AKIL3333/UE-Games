# Walkthrough: a family of stylised tiles for four rooms

1. **Start from an example.** Pick the bundled example closest to the look (tiles, bricks, a stylised wall), and list its
   parameters: `python scripts/mm_edit.py <install>/examples/tiles.ptex --list`. Never edit the example itself: every
   `--set` writes a new file with `-o`.
2. **Set the palette.** Replace the colour and gradient values with the game's palette (hex values from the art plan),
   for example `--set "colorize_1.gradient=#2b1d14@0,#8a5a3a@0.45,#e0b98a@1"`. Keep albedo within ~30-240 per channel.
3. **Change the shapes, not just the seed.** For each variant, change the tile pattern, the tile size, the grout width,
   and the wear or edge damage amount, with more `--set` arguments. Write each as its own `.ptex` (`tiles_kitchen.ptex`,
   `tiles_bath.ptex`...). Seed changes alone give near-identical results. An example made for one material can become
   another: a stone-wall graph recut as a pane grid, a paper weave as sailcloth.
4. **Export** them all at once (one call per file). If the command crashes, use the in-app fallback (setup). Copy
   any example to `C:\work\mm\throwaway.ptex` and export it first, so a lost load race costs nothing:
   ```bat
   for %f in (throwaway tiles_kitchen tiles_bath tiles_hall tiles_cellar) do material_maker.exe --export-material --target "Unreal/Unreal Engine 5" -o C:\tmp\mm\%f C:\work\mm\%f.ptex
   ```
5. **Lit tile sheet:** copy the maps to where Blender runs, then
   `blender -b --factory-startup -P scripts/mm_tiles.py -- <dir with the maps> sheet.png 4 tiles_kitchen,tiles_bath,tiles_hall,tiles_cellar`.
   Look at relief, roughness and colour side by side under a low sun, and write down what each tile looks like. If
   earth reads as wood or glass as scales, re-author that graph before going on.
6. **Import into Unreal:**
   - albedo with sRGB on;
   - normal as a normal map;
   - ORM with sRGB off and compression "Masks";
   - height only if the master material uses it (parallax or displacement).

   Plug them into the game's master material.
7. **Check in the game:** a still at play distance and one close. If the repeat shows, raise the tiling scale in the
   material, add a macro variation mask, or rotate the UVs between surfaces.
8. **Record it:** keep the `.ptex` files in the game's raw assets, and note in the asset ledger that the textures were made
   with Material Maker (MIT).
