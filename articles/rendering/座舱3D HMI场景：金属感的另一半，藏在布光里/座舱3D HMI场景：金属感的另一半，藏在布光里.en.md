---
title: "Cockpit 3D HMI Scenes: The Other Half of Metalness Lives in the Lighting"
lang: en
date: 2026-09-15
series: rendering
no: 
status: published
visibility: public
wechat_url: ""
---

> The previous post covered the parameters and textures behind wheel metalness, and ended on a dangling thread: parameters can only decide how bright and how blurry the mirror is. This week I'm filling in the other half. What the mirror actually reflects comes from the scene lighting.

![fig_wheel_real](./fig_wheel_real.jpg)

Start with a photo of a real wheel. The same aluminum rim, shot in a studio versus snapped in a parking lot, looks like two completely different materials. The wheel didn't change. The light did.

The same holds for the 3D car model in the head unit. A metal material is essentially a mirror with sandpaper applied: metalness sets the mirror's reflectance, smoothness sets how blurry it is. Both parameters describe only the properties of the mirror. What shows up inside it depends on what the scene has prepared for it to reflect. When tweaking parameters won't give you metalness, the problem is usually not in the material inspector. It's in the scene lighting.

```mermaid
flowchart TD
    A[Two sources of wheel metalness] --> B[Material params define the mirror itself]
    A --> C[Scene lighting decides what the mirror sees]
    B --> B1[Metallic - reflectance]
    B --> B2[Smoothness - reflection blur]
    C --> C1[Light wall - array of area lights]
    C --> C2[Reflection probes bake the wall into a cubemap]
    C --> C3[Skybox and ambient light]
    C1 --> D[Metal surfaces reflect the light wall]
    C2 --> D
```

# Bringing the Photo Studio into the Engine

First, an example of lighting taken to its limit. In one vehicle model's desktop showcase scene, the wheel and paint read as unmistakably metal. Take the scene file apart and count: **34 lights are placed in this scene.**

Here's the breakdown:

| Light type | Count | Parameters | Role |
| --- | --- | --- | --- |
| Area Light | 31 | Each panel 3.95×1 m, split into upper and lower rows, intensity 12 / 10 | The curved light wall |
| Spot Light | 1 | Intensity 20, cone angle 106°, aimed down at the front of the car | Key light from above |
| Directional Light | 2 | Intensity 1 / 2 | Fill |
| Reflection Probe | 2 | One box 5×2×7 enclosing the car slot, one 100×20×100 enclosing the whole set | Baked environment |

Those 31 area lights are not placed at random. They run along an arc, sweeping from directly behind the car model around both sides for roughly 180°, so the car's spawn point sits at the center of that arc. At every position along the arc, two panels are stacked vertically, upper row at intensity 12 and lower row at intensity 10. Does the shape look familiar? This is exactly how car photography studios and high-end showrooms are lit in the real world: one big curved wall of light facing the car, painting bright bands across the paint and the rims.

![fig_light_rig_topview](./fig_light_rig_topview.png)

The light wall answers "where does the light come from." There's still one more step: getting that light delivered into the material. That's the job of the reflection probes. `Reflection Probe_Car_Day` has a 5×2×7 m bounds box sitting right at the car's spawn point, baking the light wall into a cubemap from the car's own position. The other, `Scene_Day`, wraps the entire scene in a 100×20×100 box.

That completes the chain: **the light wall is baked into the probe, the probe feeds the material, and the metal surface mirrors the wall back out.** Those bright spoke edges and dark gaps between spokes on the rim are simply the lit panels and the gaps between panels, imaged in that half-mirror.

This lighting structure has a second benefit: the lights are modular. If one panel is too bright or there's a hole in the wall, you adjust that single light's intensity instead of touching the whole rig.

# Two Light Walls, Day and Night

The same SceneHome also ships a Night variant. Take the night scene apart and count: 34 lights drop to 20, area lights from 31 to 16, and the same two probes remain.

The idea behind the light wall hasn't changed at night; the density has. Darkness at night comes from widening the gaps between light positions, while the spotlight over the roof stays. What night wants isn't uniform brightness but atmosphere: bright where there's a light, falling off to black where there isn't.

The Day and Night scenes sit side by side, so switching modes means switching scenes. At this point the lighting work has outgrown the category of "placing lights." Day and Night are two switchable stages.

# How the Desktop Scene Saves

A showcase scene can afford 34 lights. A desktop main scene may not. The desktop main scene in another project, the one the same rim lives in, goes to the opposite extreme:

**The whole scene has just 2 directional lights.** One is a "sun" at intensity 1 and a 12° pitch, handling the car's main light-and-shadow modeling. The other points almost straight down from overhead at an 80° pitch, intensity 1, brightening the top surfaces. No area lights, no spot lights, no light wall.

So where does the metalness come from? The environment. This scene's ambient light is configured in three bands (sky color, horizon color, ground color), and the zenith band is pushed to 1.21, above 1.0, deliberately over-brightened. Add an HDR panoramic skybox (exposure pulled down to 0.6, rotated 488 degrees) and the skybox becomes a free HDRI reflection sphere: every metal surface can sample the environment's light and color from it, with no extra lights at all.

One step further down is SR mode: **zero lights in the scene.** The car model and elements in the perception render rely entirely on emissive materials and custom shading, bypassing the standard lighting system altogether.

Put the three scenes side by side and you get a performance ladder:

| Scene | Lighting setup | What it's for |
| --- | --- | --- |
| Showcase scene | 31 area lights + spot + two probes | Maximum metal quality |
| Desktop main scene | 2 directional lights + three-band ambient + HDR skybox | The balance point between looks and performance |
| SR mode | 0 lights, fully emissive | Perception rendering first |

Lighting design is really budgeting: spend the performance budget on the scene most sensitive to metalness, and let ambient light and emissive materials cover the rest.

# Four Lighting Principles Worth Taking Away

Looking at both projects together, a few principles come out as general.

**One: set up the environment first, tweak parameters second.** For reflective materials like metal, glossy plastic and car paint, more than half the brightness on screen comes from reflections. Metalness and smoothness in the material inspector describe only the physical properties of the mirror; the contents come entirely from the scene. If a rim won't read as metal, first check whether it's reflecting a wall of light or an empty stretch of black.

**Two: a reflection probe is the camera that feeds the mirror.** At some position the probe bakes the surrounding environment into a cubemap, and nearby metal surfaces use it as their environment. Where you place the probe is where the mirror observes from: for showcasing a car model, size the probe's bounds to the car so it captures exactly the world as seen from the car's position. Note how the two probes divide the work: one encloses the car slot for close-ups, one encloses the whole set as a fallback.

**Three: area lights create metalness; point lights do not.** In the real world, the highlight streaks on metal are elongated images of long tubes and light strips stretched across a curved surface. A point light gives you a small dot; only an area light gives metal a streak. Each 4-meter-wide panel on the curved wall is imaged on the rim as a bright band. That's where the metalness comes from.

**Four: day and night are two lighting setups, not one setup with the brightness turned down.** Day wants evenness, night wants atmosphere: the night scene cuts the number and density of lights so the bright parts get brighter and the dark parts go darker. A scene-level Day/Night switch is switching between two complete lighting setups.

# Closing

Metalness on a wheel is a question with two halves. The previous post answered one: parameters decide the mirror's properties. This post fills in the other: lighting decides what appears in the mirror. The showcase scene builds a curved light wall from 31 area lights and bakes it into a probe wrapped around the car slot; the desktop main scene scales down to 2 directional lights plus an HDR skybox; SR mode drops to zero lights. Metalness is never dialed in; it's laid out. First decide what the metal surface should see, then decide where to put the lights.
