# Liquid metal with no simulation, using Geometry Nodes

This tutorial explains how the liquid metal effect of my logo works, how to use it with the Liquid Metal Morph add-on, and how to rebuild a simple version by hand so you understand the principle and can adapt it to your own projects.

![The four stages of the animation: the droplets, the blob, the pour, the settled shape](img/stages.jpg)

## The idea

A fluid simulation is heavy, slow to compute, and it does what it wants: getting a liquid to draw a logo exactly takes hours of trial and error. Here we do the opposite. We start from the final shape, and we decide ourselves where each piece of matter is at every moment.

The liquid is nothing more than a cloud of points. Each point carries a radius. Geometry Nodes turns these points into one continuous surface, as if each of them were a small ball of metal merging with its neighbours. Move the points and the surface follows. Nothing has to be computed in advance: you can scrub the timeline back and forth, and the result is always the same.

Three building blocks are enough:

1. Points placed on the shape to reach.
2. An empty object that decides, by its distance, which points are already in place and which are still in the blob.
3. A conversion of the points into a surface, smoothed while the metal is liquid.

## Using the add-on

### Install

You need Blender 4.3 or newer. I developed it on Blender 5.3 and tested it on Blender 4.3, 5.0, 5.2 and 5.3.

Download the file `liquid_metal_morph-1.1.0.zip` from the [releases page](https://github.com/lburdier/liquid-metal-morph/releases/latest), without unzipping it. In Blender, open Edit > Preferences > Get Extensions, click the arrow in the top right corner, choose Install from Disk and select the zip. You can also drop the zip onto the Blender window.

The panel is in the sidebar of the 3D viewport (N key), in the Liquid tab.

![Install in three steps: download the zip as it is, drop it onto the Blender window, press N and open the Liquid tab](img/install-en.svg)

![The add-on panel in the sidebar](img/panel.jpg)

### Create the animation

1. Add the shape to reach: a curve, a text or a mesh. A logo drawn with Bezier curves is the ideal case. Place the camera if you already have one, the add-on turns the front of the effect towards it.
2. In the Liquid tab, pick the object in Target, then click Create Liquid Metal.
3. Click Add Studio. Chrome only shows what it reflects: with nothing around it, it is black. The studio adds a black background for the camera, a blurred set kept for the reflections, blue and purple panels on the sides and a band of light that sweeps across the metal.
4. Switch the render engine to Cycles, press Space to play, and render.

![The four steps: pick the target, Create Liquid Metal, Add Studio, render with Cycles](img/usage-en.svg)

### The panel settings

Trace chooses how the shape is filled. Outline lays tubes along the curves and around the outline of flat shapes, which gives the look of a metal neon. Surface covers the faces of a mesh with a skin of metal. Auto chooses for you.

Thickness is the radius of the tubes, relative to the size of the shape. If neighbouring letters touch, lower it.

Start and Duration set the first frame and the length, in frames. The internal timing is always the same and stretches over the chosen duration: the droplets arrive in the first quarter, the pour takes the middle, and the shape is settled at five sixths.

![The timing between Start and Start + Duration: the droplets arrive, the metal pours, the shape is settled](img/timeline-en.svg)

Front Angle is the side the metal comes from, seen from the front.

Droplets, Mist and Sparks set the number of droplets that build the central blob, of micro-droplets that travel with them, and of sparks that leave the blob to join the shape. Seed gives another draw.

### The modifier settings

Once the animation is created, the liquid object carries a Geometry Nodes modifier. Its settings act live.

Voxel Size is the fineness of the surface. It is the setting that weighs most on speed: raise it to work in the viewport, lower it for the final render.

Wave Height and Wave Frequency set the waves that run across the metal while it is liquid. Smoothing rounds the junctions.

Shape Near and Shape Far are the two key distances. Closer to the control object than Shape Near, the matter is in place in the shape. Further than Shape Far, it is in the blob. In between, it is on its way. Bring the two values together for a sharp front, spread them apart for a long, stretched pour.

### The control object

It drives everything. The add-on animates it from outside towards the centre of the shape, and nothing stops you from replacing that animation with your own. The Select Control button selects it.

![The control object: matter closer than Shape Near is in place, matter beyond Shape Far stays in the blob](img/control-en.svg)

Move it: the metal front follows. Rotate it: the bands of the waves turn with it. Scale it up: the waves stretch. Send it back from the centre outwards and the shape melts into a blob again.

One rule to remember: the shape is only exact and still when the control object is at the centre.

![Other targets: a closed curve and a mesh](img/examples.jpg)

## Rebuilding the principle by hand

The add-on's node group is long, but its core fits in a few nodes. Rebuilding it once is the best way to understand what you are tuning.

### 1. Points on the shape

Add a curve, give it a Geometry Nodes modifier and create a new tree. Plug the geometry into a Resample Curve node set to a length of a few millimetres, then into Curve to Points. You get a tight row of points along the curve.

### 2. From points to a surface

Add Points to SDF Grid, then Grid to Mesh. The first one builds a distance field around the points: its Radius setting is the radius of each ball, Voxel Size the fineness of the grid. The second one turns it into a mesh. Finish with Set Shade Smooth.

You get a smooth tube along the curve. So far this is nothing more than a curve bevel, but what follows changes everything: since the surface is rebuilt from the points on every frame, two tubes that come close merge on their own, and a ball that moves away detaches.

Keep the radius above one and a half times the voxel size, otherwise the points slip between the cells of the grid and the tube disappears.

### 3. An empty that shapes the metal

Add an empty object to the scene. In the tree, add an Object Info node set to Relative and pick the empty.

Just before Curve to Points, or just after, insert a Set Position. You need a weight between 0 and 1 for each point: connect Position and the Location output of the empty to a Vector Math node set to Distance, then run the result through a Map Range in Smooth Step mode, with for example 1 for From Min and 2.5 for From Max. The weight is 0 near the empty and 1 far from it.

With a Mix node in Vector mode, blend two positions by this weight: in A the original position of the point, in B that same position multiplied by 0.2, in other words folded back towards the centre. Plug the result into Set Position.

Far from the empty, all the points are packed at the centre and form a ball. As you bring it closer, the nearest points go back to their place and the curve draws itself. Animate the empty, and you have your pour.

### 4. The radius follows the same weight

Multiply the radius by a second Map Range driven by the same weight, so the points folded at the centre are thinner than those of the tube. Without it, the central ball is huge. In the add-on, a separate ball plays the core of the blob, and its size depends on the share of points that have not joined the shape yet: the volume of metal seems to be conserved.

### 5. Smooth while it is liquid

After Grid to Mesh, add a Blur Attribute in Vector mode on the position, with about ten iterations, and write the result back with a Set Position. Plug the proximity weight, recomputed on the new surface, into the Weight input. The junctions round off where the metal is still flowing, and the shape stays sharp where it has arrived.

### 6. Waves

Add a last Set Position and this time use its Offset input. The offset is the normal multiplied by a height. For the height, take the sine of one coordinate of the position, add the current frame so the bands travel, and multiply everything by the proximity weight. The waves then die out on their own on arrival.

### 7. Tell the material what is settled

With a Store Named Attribute, save the inverse of the weight under a name, for example `set`. In the material, an Attribute node reads it back. Use it to blend two roughness values: almost zero for the liquid, a little higher and uneven for the settled metal. This shift from mirror to polished metal is what makes the matter look like it solidifies.

## What the add-on adds on top

The principle is exactly that. The add-on adds what makes the difference on screen:

- the droplets at the start, each on a Bezier arc that starts off screen, with three trailing points that stretch it when it moves fast;
- the micro-droplets, too fine for the grid, which are small instanced spheres;
- the liquid on its way, which winds instead of going straight, thanks to a noise scaled by the weight;
- the scaling: the whole system lives in a normalised space, and the object that carries it is placed, oriented and sized on your shape. The settings therefore keep the same meaning whatever the size of the scene.

## Lighting chrome

A perfectly polished metal has no colour of its own. What you see is the set around it.

A black background visible to the camera and a blurred set visible only in the reflections are done in the world nodes, with the Is Camera Ray output of the Light Path node.

Large light panels are better than small powerful lamps: a panel gives a long soft reflection along a tube, a lamp only gives a white dot. Make them invisible to the camera.

A gradient panel placed behind the camera draws the white line in the middle of the tubes. Two coloured panels as back lights draw the edges.

Finally, set the colour management to Standard. AgX and Filmic soften the highlights, which is welcome for a realistic scene but turns the white of chrome grey.

## Troubleshooting

The shape disappears or has holes: the tube is too thin for the grid. Raise Thickness, or lower Voxel Size in the modifier.

The viewport is slow: raise Voxel Size while you work.

Neighbouring strokes merge: lower Thickness, or move the strokes apart.

The metal is black in the render: it has nothing to reflect. Click Add Studio, or add your own set.

The metal is grey instead of white: the colour management is not set to Standard.

## Credits

The method builds on two tutorials: Fluid Morphing effect in Blender (No Simulation), by StreetSmartStudios, for the single empty and the proximity weights, and Fluid on PATH, by Cleverpoly, for the liquid that follows curves.

Lucas Burdier, [lburdier.fr](https://lburdier.fr)
