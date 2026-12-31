---
title: "Cockpit 3D HMI Effects: The Flowing Light Effect for Sport Mode"
date: 2026-11-11
series: rendering
no: 
status: published
visibility: public
wechat_url: ""
lang: en
---

> Driving mode is a business module where 3D effects get used a lot. This is where HMI designers usually place leaf particles, water, sand, flowing light and so on to express ECO, wading, off-road and sport modes. This post focuses on the flowing light effect of sport mode and looks at how it's done.

![运动模式流光](./流光扫光.png)

The design above is built around five red beams of light around the body, sweeping along the ground and the silhouette.

# The Path of the Light

Obviously the path the light travels is preset, so what's used here is a mesh: the mesh locks the light's path down.

First, the mesh design can vary with the design requirements. In production, vertical symmetry lets it be split into several mirrored groups of meshes.

The effect above uses three groups — bottom, middle and top along the vertical — and the top model is just a single strand.

![mesh](./mesh.png)

All three pieces are modeled in world space against the car's silhouette and positioned by hand, with UVs laid out along the length. That's what decides how the shader makes the light sweep later on. Each "line" is essentially a hexagonal tube.

![image](./图3.png)

# Shader

The chain runs like this: the main texture scrolls along UV0 → multiplied by HDR color → multiplied by mask → multiplied by vertex color and alpha → output through Blend.

## Flow

```hlsl
float2 speed = float2(_MainTex_SpeedU, _MainTex_SpeedV);
float2 uvMain = uv0 * _MainTex_ST.xy + _MainTex_ST.zw
              + _OffsetCtrl * speed + speed * _Time.y;
```

`_Time.y` is the number of seconds the scene has been running, so multiplying it by the speed gives the accumulated offset. Setting SpeedU to -1 makes the sample point retreat relative to the mesh, so the bright band looks like it's pushing forward. `_OffsetCtrl` offsets the phase of the three effect lines so they don't line up.

The `_MainTex` here needs a texture that reads like a torn strip of paper running across it.

## Mask

```hlsl
float2 uv_MaskTex_02 = input.ase_texcoord5.xy * _MaskTex_02_ST.xy + _MaskTex_02_ST.zw;
float cosTmp = cos( radians( Rotator参数 ) );
float sinTmp = sin( radians( Rotator参数 ) );
float2 rotatorTmp = mul( uv_MaskTex_02 - float2( 0.5,0.5 ) , float2x2( cosTmp , -sinTmp , sinTmp , cosTmp )) + float2( 0.5,0.5 );

float mask = tex2D(_MaskTex, uv0 * _MaskTex_ST.xy + _MaskTex_ST.zw).r
           * tex2D(_MaskTex_02, uv0 * _MaskTex_02_ST.xy + _MaskTex_02_ST.zw).r;
```

The two masks and the main texture share UV0, they just each have their own offsets. `_MaskTex` is driven by SpeedU/SpeedV to flow, which varies how dense or sparse things are; `_MaskTex_02` doesn't flow, it turns by an angle through the Rotator, which changes the shape while the light is flowing.

## Color and Blending

The HDR color is (6, 0.54, 0): the red channel goes past 1, producing a Bloom halo and a whitish wash that gives it a smouldering look. Blending is `Blend [_Src][_Dst], One Zero`, that is, OneMinusSrcAlpha SrcAlpha.

How Alpha is computed:

```hlsl
Alpha = saturate(1 - (顶点色.a * 颜色.a * MainTex_Alpha * Mask * Dissolve * SoftParticle * _Alpha * _AlphaInt_Tex));
```

Everything mask-related is multiplied together first, which gives where things are visible; then it's inverted once, so each mask gets a say in where things disappear.

# Closing

All in all, the flowing light effect is the main texture scrolling continuously along U, with the mask areas playing a supporting role and changing as the animation runs, plus the HDR color and blending math.
