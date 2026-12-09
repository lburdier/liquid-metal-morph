# Liquid Metal Morph

A Blender add-on that turns any curve, text or mesh into liquid chrome: droplets fly in, gather into one blob, then pour into the shape and set. It is built entirely with Geometry Nodes. There is no fluid simulation, nothing to bake, and you can scrub the timeline freely.

![The four stages: droplets, blob, pour, set shape](docs/img/stages.jpg)

I made it for the animation of my own logo, then turned the setup into an add-on so it works on any shape in one click.

## Install

You need Blender 4.3 or newer. I developed it on Blender 5.3 and the test suite passes on Blender 4.3, 5.0, 5.2 and 5.3. Blender 4.2 and older are not supported.

1. Download `liquid_metal_morph-1.1.0.zip` from the [latest release](https://github.com/lburdier/liquid-metal-morph/releases/latest). Do not unzip it.
2. In Blender, open Edit > Preferences > Get Extensions, click the arrow at the top right and choose Install from Disk, then pick the zip. Dragging the zip into the Blender window works too.
3. The panel is in the 3D viewport sidebar (press N), in the Liquid tab.

![Install in three steps: download the zip as it is, drop it onto the Blender window, press N and open the Liquid tab](docs/img/install-en.svg)

## Quick start

1. Add a curve, a text or a mesh. A logo drawn with a Bezier curve is the ideal case.
2. Open the Liquid tab, pick the object as Target and click Create Liquid Metal.
3. Click Add Studio to get lights, a black background and a camera that make chrome read. Chrome only shows what it reflects, so this step is most of the look.
4. Switch the render engine to Cycles, press Space, and render.

![The four steps: pick the target, Create Liquid Metal, Add Studio, render with Cycles](docs/img/usage-en.svg)

![The panel in the sidebar](docs/img/panel.jpg)

## Settings

| Setting | What it does |
| --- | --- |
| Target | The curve, text or mesh the metal pours into. |
| Trace | Auto picks for you. Outline draws tubes along curves and around flat shapes. Surface covers the faces of a mesh with a skin of metal. |
| Thickness | Radius of the tubes, as a share of the size of the target. |
| Start, Duration | When the animation starts and how long it lasts, in frames. The timing inside is always the same and is stretched to fit. |
| Front Angle | The side the metal pours in from, seen from the front. |
| Droplets, Mist, Sparks | How many droplets build the blob, how many tiny ones drift in around them, and how many leave the blob for the shape. |
| Seed | Another draw of the same animation. |

Whatever the duration, the timing inside stays the same: the droplets arrive in the first quarter, the pour takes the middle, and the shape is settled at five sixths.

![The timing between Start and Start + Duration: the droplets arrive, the metal pours, the shape is settled](docs/img/timeline-en.svg)

Once the liquid exists, its modifier holds the live settings: wave height and frequency, voxel size (raise it if the viewport is slow, lower it for the final render), smoothing, and the distances that decide where the shape starts and ends around the control empty.

## The control empty

One empty drives the whole morph. Far from it the matter stays in the blob, close to it every point takes its place in the shape. The add-on animates it from outside to the centre, and you can replace that animation with your own: move it, turn it or scale it and the front follows. Use Select Control in the panel to find it.

![The control empty: matter closer than Shape Near is in place, matter beyond Shape Far stays in the blob](docs/img/control-en.svg)

Shape Near and Shape Far are two settings of the modifier. Bring them together for a sharp front, spread them apart for a long, stretched pour.

![Other targets: a closed curve and a mesh](docs/img/examples.jpg)

## How it works

The liquid is a cloud of points, each with a radius. The node group moves and sizes those points, turns them into a signed distance field (Points to SDF Grid), then into a mesh (Grid to Mesh), smooths the surface while it is liquid and adds waves along the normals. A `set` attribute tells the material which parts have set: liquid metal is a perfect mirror, set metal gets polish patches and fine scratches.

The full walk-through, including how to rebuild a small version of the node tree by hand, is in the tutorial: [docs/tutorial.md](docs/tutorial.md) (also in French: [docs/tutoriel.md](docs/tutoriel.md)).

## Limits

- Very thin tubes need a small voxel size, which gets slow. If a shape disappears, raise Thickness or lower Voxel Size in the modifier.
- Letters or lines that sit closer together than the tube thickness merge into one.
- The studio is made for a shape seen from the front. For another angle, turn the studio empty.
- Add Studio replaces the world of the scene and switches the view transform to Standard. Both are options you can untick.

## What is in the zip

Before you install an add-on, you are entitled to know what it contains. The zip holds four text files and nothing else: `blender_manifest.toml`, `__init__.py`, `core.py` and `studio.py`. They are the files of the `liquid_metal_morph` folder of this repository, readable in any editor.

The code does not connect to the Internet, runs no other program and writes nothing to your disk. It asks Blender for no permission. The only file it reads is a lighting image that ships with Blender.

SHA-256 checksum of `liquid_metal_morph-1.1.0.zip`:

```
e752d47fc482382b3697d1c8b0c99b4e357316dd079707637a24e176fa57fc51
```

To check it, run `Get-FileHash liquid_metal_morph-1.1.0.zip` in PowerShell on Windows, or `shasum -a 256 liquid_metal_morph-1.1.0.zip` on macOS and Linux. If the result is the same, the file is exactly the one I published.

## Credits

The method follows two tutorials: "Fluid Morphing effect in Blender (No Simulation)" by StreetSmartStudios for the single control empty and the proximity weights, and "Fluid on PATH" by Cleverpoly for liquid that follows curves.

The reflections use the interior HDRI that ships with Blender (CC0, Poly Haven), clamped and blurred.

## License

GPL-3.0-or-later, like Blender itself. See [LICENSE](LICENSE).

Made by Lucas Burdier: [lburdier.fr](https://lburdier.fr)
