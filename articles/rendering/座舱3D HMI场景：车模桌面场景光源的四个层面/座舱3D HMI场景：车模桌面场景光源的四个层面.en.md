---
title: "Cockpit 3D HMI Scenes: The Four Layers of Lighting in a Desktop Car Scene"
lang: en
date: 2026-09-21
series: rendering
no: 
status: published
visibility: public
wechat_url: ""
---

> When I wrote about wheel materials earlier, I mentioned at the end that beyond the material parameters you also need the scene's lighting setup to get the most complete final render. This post uses the car desktop scene I built earlier as an example, sorts through the lighting configuration I landed on, and sums up **which layers you should at least think about when lighting a scene**.

The same aluminum rim has a different quality shot in a photo studio versus snapped in a parking lot, and that difference is ambient light. The 3D car model in the head unit is no different. Whether it's car paint or a wheel, these materials are best thought of as a mirror with sandpaper applied: metalness controls the mirror's reflectance and smoothness controls its blur. What appears in the mirror depends on what the scene has given it to reflect. So sometimes I feel like I've got the material parameters close to right, the look I want is nearly there, but the sense of realism still won't come out. That's the point where you should go work on the scene lighting.

![fig_demo_final](./fig_demo_final.png)

---

# The Four Layers

The Launcher scene's lighting setup is actually minimal: one HDR skybox, one set of three-band ambient light, two or three directional lights, and one layer of linear fog. It's nothing like the Template you might imagine, with a pile of light probes and many light sources. It taught me that a good-looking scene is not a matter of more lights.

By light type and meaning, the four dimensions are:

*[Figures omitted; see the original WeChat article]*

---

## Layer One: Sky Environment

To get the whole scene lit, the first thing to consider is not a directional light object but the sky environment.

**A skybox is not itself a light source; it's an environment map wrapped around the scene.** But it drives two lighting channels at once, and in a large scene like a car desktop the combined energy contribution usually far exceeds any real-time light, judging by the overall sense of light in the scene. So I think of it as the largest light source.

The skybox does three things in the scene at the same time:

1. **Background**: the distant sky the camera sees — purely visual, not part of the lighting calculation.
2. **The data source for environment reflections**: reflection content on surfaces is sampled from the skybox. This is the key to the richness and layering of every metal-related material. The light-to-dark variation across the wheel spokes, the reflections on the rim edges, the gradients across the car paint — all of these come mainly from the environment reflection channel.
3. **The data source for diffuse sky light**: when Environment Lighting's Source is set to Skybox, diffuse ambient light is also sampled from the skybox. Under Gradient or Color mode, the sky light has nothing to do with the skybox.

### Three Ways to Implement It


| Approach | How it's done | Best for |
| ------------------- | ----------------------------------------------- | ---------------------- |
| **Built-in Panoramic** | Use Unity's built-in Skybox/Panoramic shader and drop in an HDR panorama | Most realistic scenes; needs an HDRI image |
| **Custom multi-layer skybox shader** | Write your own shader supporting blended multi-layer cubemaps and dynamic clouds | Scenes that need day/night switching and weather transitions |
| **Procedural sky** | Generated purely from parameters, no textures, simulating atmospheric scattering | True dynamic day/night changes |


As for the custom multi-layer skybox, it skips the built-in Panoramic shader and instead writes a custom blended skybox shader that layers three cubemaps:

1. The primary layer (HDR panorama): provides the base sky environment and reflection content.
2. The second and third layers (environment maps): used to blend and transition between different sky states.

A single Panoramic can only represent one fixed sky state; multi-layer blending is what makes **day/night gradients and weather transitions** possible, letting you move smoothly between sky states without swapping materials.

### Key Parameters

- Exposure: globally darkens or brightens
- Rotation: controls the azimuth of the sun or bright region
- Tint: overall color grading
  ![fig_demo_1_skybox](./fig_demo_1_skybox.png)

---

## Layer Two: Ambient Light

Ambient light is the **diffuse sky light** across the whole scene: indirect light arriving from the entire sky hemisphere, with no defined source direction. Every face of an object receives it, but faces pointing at the sky receive more.

### Three Configuration Modes

In Unity's Lighting panel, Environment Lighting's Source has three options, corresponding to three ways of computing sky light:


| Source mode | Description | Best for |
| ---------------- | --------------------------------------------------- | --------------- |
| **Skybox** | Sky light is sampled from the skybox; both color and directional distribution come from it | Realistic scenes where it must match the skybox's tint exactly |
| **Gradient** | Three bands: Sky at the zenith, Equator at the horizon, Ground below, each given a color and interpolated by normal direction | Scenes where you need to control the light/dark distribution |
| **Color** | A single color for global ambient light | Performance-sensitive, stylized |


What I usually see is the Gradient (three-band) mode rather than Skybox. I think the point here isn't that artists expect it to do something obviously visible, but that by configuring a white-to-gray gradient they can pull out the layering between ground and sky. It doesn't need to actually match the light source the skybox presents.

> Typical values: Sky 1.1 to 1.3, Equator 0.5 to 0.7, Ground 0.3 to 0.4.

The zenith brightness above 1.0 is, I think, because most metal faces on a car model point upward: sky light from the zenith hits them and one notch of extra brightness lifts the reflections on the upper faces, keeping the top from looking heavy. The ground color has to be pushed down to 0.3 to 0.4 to keep the lower half from getting too bright, whitening the tires and making the bottom look like it's floating.

Three-band ambient light and the skybox are a pair: the skybox supplies reflection content, the ambient light supplies evenly distributed indirect illumination.

![fig_demo_2_ambient](./fig_demo_2_ambient.png)

---

## Layer Three: Direct Lights

Usually only one Directional Light is actually active in the scene: intensity around 1, white, angled down from overhead. If the art direction has specific requirements for the paint or the wheels, you can add another directional light that only illuminates those parts. You can also add lights at specific angles for day/night variation, simulating the feel of a low side light at dusk or dawn.

So on top of sky light, one or two directional lights are generally enough; most of the lighting information already comes from the HDR panorama. The directional light only needs to add what the skybox can't: directional shadows and sharp specular highlights on surfaces. If you add a second directional light, its Culling Mask is usually different from the first one. Otherwise the effect is just more highlights and shallower shadows.

![fig_demo_3_dirlight](./fig_demo_3_dirlight.png)

---

## Layer Four: Fog

The whole scene's sense of light can also be affected by fog. In a car desktop scene the role of fog isn't atmosphere for its own sake; it's to add a layer of air to the background. Without fog, there's a hard edge between the distant ground and the skybox, and the scene looks like two images jammed together at the horizon. With fog, the distance fades into the fog color while the car model stays crisp up close, and the whole scene gains depth.

- Color: the fog color, which needs to blend both sides of the horizon.
- Mode = Linear: linear fog, with density increasing linearly with distance.
- Start/End: the distances from the camera where fog starts and where the scene is fully covered.
  ![fig_demo_fog_pair](./fig_demo_fog_pair.png)

---

## Closing

Among the things above related to ambient light setup, I left out post-processing because it operates on the final screen image as pixels: it affects how the render looks but doesn't take part in the lighting calculation inside the render pipeline. I left out light probes because I didn't use them. Light probes approximate the continuously distributed indirect light field in an environment with multiple sample points, and they matter when dynamic objects need to sample different indirect light at different positions. In a car desktop scene, my feeling is that the precision gain from probes isn't that noticeable, so I saved myself the maintenance cost there.
