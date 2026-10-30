---
title: "Cockpit 3D HMI Materials: Paint Material for SR-Perceived Vehicles"
date: 2026-09-28
series: carpaint
no: 
status: published
visibility: public
wechat_url: ""
lang: en
---

> I recently noticed that in SR, the material on the ego vehicle differs from the material on other perceived vehicles. So I want to take the other-vehicle material as the main thread and dig into how its shader is put together.

The image below is a side-by-side comparison. Both materials are applied to the same car model: other-vehicle material on the left, ego-vehicle material on the right. The ego-only normal map and mask map have been removed here, leaving only the UV-independent parts — MatCap, reflection, and Fresnel.

*[Figures omitted; see the original WeChat article]*

Comparing them closely, the right side has stronger contrast, a more translucent body, and a soft studio-style reflection layered inside the paint. Both use MatCap, so why does the visual difference still come out this pronounced?

---

# How the other-vehicle material is positioned

1. It has to fit many types of perceived objects — even among cars, there are trucks, sedans, and so on. It also has to be able to appear in a semi-transparent form when interaction calls for it, and to show a fake shadow when the art direction requires it.
2. As an other-vehicle material, it needs to be able to change color for ACC/LCC requirements: blue, red.
3. Performance is very sensitive, because these objects often appear in large numbers, so its GPU cost has to be as small as possible.

---

# Shader structure

To keep the cost low, the first thing to do is make it **independent of the engine's real-time lighting system**, which means it has to be an Unlit shader.

*[Figures omitted; see the original WeChat article]*

## Layer 1: MatCap

MatCap bakes the effect of environment lighting into a spherical texture ahead of time. At runtime, a single sample gives you the look of highlights and reflections without computing lighting. The MatCap here uses a fairly grey sphere, and the resulting look is matte metal. The ego vehicle is similar — the two shaders share the same origin on this point.

```hlsl
// Step 1: compress the view-space normal direction into the 0-1 range and use it as UV
float2 uv = normalize(normalInView).xy * 0.5 + 0.5;
// Step 2: use that UV to look up the MatCap texture, then multiply by a tint parameter
float3 matcap = SAMPLE_TEXTURE2D(_MatCap, s_MatCap, uv).rgb * _MatCapTint;
// Step 3: this is the base color of the other vehicle
base = matcap;
```

> The ego vehicle does one extra step here. Before sampling the MatCap, it perturbs the normal once with its own dedicated normal map, so the ego body has real surface relief. The other vehicle skips this because it has no such detail requirement. And with multiple other vehicles, you would not build a normal map for each of them.

## Layer 2: BaseMap albedo + AO

Next, a BaseMap (base color texture) distinguishes vehicle type and color — sedans, trucks, and so on each have their own texture. The albedo is then multiplied by the AO texture. Once that is applied, the sense of volume shows up.

## Layer 3: Reflection cubemap

A complete reflection path is left in place: sample a cubemap, with blurriness controlled by the sample LOD.

In actual use the reflection texture is empty — this is a **reserved channel**. If some other vehicle needs to be brighter and more contrasty, you can supply a reflection map for it alone without swapping shaders, and day to day it costs no performance.

## Layer 4: Tinting

To meet the color-change requirement, the shader has a keyword. When it is enabled, the body color gradually shifts toward red. The gradient is controlled by a set of Smoothsteps, and it can be made into a **color band distributed by body height**, for example a redder roof that transitions back to the base color further down.

```hlsl
// Smoothly transition between the lower and upper thresholds by height factor to get a gradient band
float band = smoothstep(rampLow, rampHigh, heightFactor);
// Use that band to interpolate the current color toward the alert color
col = lerp(col, _AlertColor * _AlertIntensity, band * _Fade);
```

The alert switch and color are **passed in from code at runtime**. The same material can satisfy different tinting requirements on different vehicles.

## Layer 5: Fresnel rim color

A color is layered onto the body edges with a Fresnel effect, so the silhouette always carries a brighter ring.

```hlsl
// Compute Fresnel: the larger the angle between normal and view direction (the closer to the edge), the larger the value
float fres = pow(1 - saturate(dot(normal, viewDir)), _FresnelPow);
// Interpolate between the day color and the night color, then blend with the base color by the Fresnel weight
col = lerp(col, lerp(_FresnelColor, _NightFresnelColor, _IsNight), fres);
```

## Layer 6: AlphaTest

The base material sits in the Opaque render queue, but the same shader also carries AlphaClip capability. Every model in the perceived-object library ships with a Transparent variant; with the transparency keyword enabled, the render queue switches to 3000.

As I mentioned in the earlier post on ego-view occlusion detection, a perceived object switches to a semi-transparent material when the ego vehicle blocks it — and that is the variant it uses.

---

# Closing thoughts

Looking at the ego-vehicle material in the SR application, you can see it was slimmed down from the car paint shader used in the desktop vehicle configurator, relying on a normal map, MatCap, and studio cubemap working in three layers to produce the look. The other-vehicle material is built to be more data-controllable, more flexible, and more variable.
