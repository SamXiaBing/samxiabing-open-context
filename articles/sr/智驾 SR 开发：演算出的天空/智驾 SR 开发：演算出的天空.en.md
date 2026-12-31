---
title: "ADAS SR Development: The Computed Sky"
date: 2026-11-05
series: sr
no: 
status: published
visibility: public
wechat_url: ""
lang: en
---

> Topics for SR posts seem to get harder and harder to find. I thought about it for a long time, and today this was all I could come up with. It looks like it belongs both to Wednesday's technical art and to Thursday's SR. It's the SR sky, and the way it's made is a little unusual: no texture, no clouds, no cubemap. It's just a sky that gets computed, plainly.

![Morning, noon](./fig_sky_noon.png)

![fig_sky_dusk](./fig_sky_dusk.png)

![Late night](./fig_sky_night.png)

The three images above are the same formula with three color sets, giving the sky at different times of day. The first uses the daytime parameters: a deep blue zenith plus a horizon blown bright by overexposure. The second swaps in warm colors for dusk. The third transitions from a near-black base of the original material into deep blue, so the night has some layering too.

# Implementation

The interesting part is that no textures are used here; the sky is computed in the shader. What actually goes into the calculation is four HDR colors, plus three snippets of code and their parameters:

## 1. Zenith to horizon

```hlsl
float3 sky = lerp(_SkyColor, _SkylineColor, pow(1.0 - uv.y, _Gradient));
```

`_SkyColor` is the zenith color, `_SkylineColor` is the horizon color. In the daytime parameters the zenith is a deep blue `(0.02, 0.11, 0.45)` and the horizon is `(2, 2, 2)`, an HDR value above 1. In night mode the zenith is pure black `(0, 0, 0)` and the horizon is `0.024`.

uv.y is the vertical coordinate of the sky sphere: 1 at the zenith, 0 at the horizon. After subtracting from 1, the zenith is 0 and the horizon is 1, and the `_Gradient` power pulls out the curve. In daytime mode `_Gradient` is 20, which makes the curve very steep, so the overexposed white is confined to a narrow band near the horizon.

![](./fig_sky_gradient.png)

## 2. The sun

```hlsl
float2 p = float2(abs(uv.x - 0.5), uv.y);
float d = clamp(distance(_GradientUV, p) * _LightScale, 0.0, 1.0);
color = lerp(sky, _LightColor, pow(1.0 - d, _LightPower));
```

`_GradientUV` is a 2D point that specifies where the light source sits on the sky. Each pixel then computes its own distance to that point, multiplies by `_LightScale` and clamps into the 0 to 1 range, subtracts from 1 and raises that to the `_LightPower` power to get the halo weight. `_LightColor` is the halo color.

In the daytime material `_GradientUV` can be set to `(0.5, -0.02)`: y is negative, so the sun is pushed below the horizon. That's why the noon frame shows no sun disc, deliberately giving a fully blue sky. For dusk you raise the light to `y = 0.12`, which lets a little halo show and creates a warm light area. Of course you don't have to configure it that way.

![](./fig_sky_sun.png)

## 3. Below the horizon

```hlsl
float s = smoothstep(0.0, _GroundStep, uv.y);
color = lerp(_GroundColor, color, s);
```

The color below the horizon can be brought into the calculation too. In daytime mode you can set `_GroundColor` to a light gray and `_GroundStep` to 0.01, so it only shows through in a very narrow strip at the very bottom. That gives the distant white line a transition and avoids a hard edge between sky and ground.

Those three snippets are all the color-related math in the fragment shader.

# Switching

Switching between sky configurations spans two breakpoints that sit very far apart: 0.02 to 2.0 is two orders of magnitude, and it crosses the 1.0 HDR line along the way. If you lerp directly, the midpoint is 1.01, already in the overexposed region, and you get a whitish transition band.

These colors are tuned in sRGB in the material inspector. As plain Color properties, the engine converts them into linear values when passing them to the shader. So here they get converted back to sRGB first, which puts them back in the perceptual space the artist painted in, and the transition band ends up narrower and cleaner. After the math they're converted back to linear, because post-processing, blending and tone mapping all work on linear input.

```hlsl
float3 groundColor  = FastLinearToSRGB(_GroundColor.rgb);
float3 skyColor     = FastLinearToSRGB(_SkyColor.rgb);
float3 skylineColor = FastLinearToSRGB(_SkylineColor.rgb);
float3 lightColor   = FastLinearToSRGB(_LightColor.rgb);
// ...all three snippets use these four converted colors...
float3 color = FastSRGBToLinear(lerpResult42);

```

![](./fig_sky_colorspace.png)

# Closing

If you don't need to tie the sky to a full day-night cycle and weather effects, this approach will most likely meet the design requirements for an SR sky. It samples no textures, which saves a texture read and the bandwidth that goes with it.
