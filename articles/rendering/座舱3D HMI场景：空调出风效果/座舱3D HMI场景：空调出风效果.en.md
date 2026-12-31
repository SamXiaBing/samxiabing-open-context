---
title: "Cockpit 3D HMI Scenes: The Air Vent Airflow Effect"
date: 2026-10-28
series: rendering
no: 
status: published
visibility: public
wechat_url: ""
lang: en
---

> This post is about the airflow effect at the air vent. In an earlier project it was a stack of two things. One is a mesh hugging the vent, where the material scrolls a texture and moves vertices — that handles shape and flow. The other is a particle effect, which supplies the misty feel in the immediate neighbourhood of the vent.

The visual side of this requirement has a few points to hit. The air has to read as flowing, it can't look stiff. It also can't look thin as paper: seen from the side it needs thickness and a sense of gas. And the boundary has to be soft, because real air has no crisp outline.

Functionally there are requirements too. When the user turns or drags the airflow direction, the ribbon has to follow visibly, so you can tell at a glance where the air is headed. Air stopping (closing) and air coming out (opening) both need a sense of process: after the tap the air pushes out slowly. When it's switched off, it draws back slowly; no instant show and hide.

![1](./1.png)

# Implementation

So the implementation uses both a mesh and a particle system: the shape and flow of the air depend on the mesh, the thickness and mist depend on the particles.

The mesh is a curved sheet that sits against the vent. Material animation scrolls a texture across it to give the visual sense of flow, while the vertices are displaced along the normal by a noise texture, so the ribbon billows and contracts. A layer of misty particles is then placed at the root of the vent, hugging it.

```mermaid
flowchart TB
    subgraph S1[one air vent]
        M[airflow sheet mesh<br/>material scrolls a texture, vertices jitter along the normal]
        P[mist particles<br/>around the vent and the ribbon, adding thickness]
    end
    C1[zone control<br/>writes material params, switches mode]
    C2[direction control<br/>converts a percentage into an angle, adds a sway animation]
    C3[particle control<br/>writes size, lifetime, emission rate]
    C1 --> M
    C2 --> M
    C3 --> P

```

# The Mesh

![出风片网格](./fig_air_mesh.png)

It's a curved sheet, a pre-made asset; what changes at runtime is the material parameters. There are five sets of models — face, left and right footwell, front screen demist, rear row — matching a dozen or so airflow zones. Each zone gets its own material, so every vent's speed, colour and on/off can be controlled independently.

## Shader: Jitter

If only the texture moved, the air would still read as a flat sheet, with no volume from the side. So the ribbon's vertices have to move too.

```hlsl
float n = 噪声采样(uv);
float w = smoothstep(_strengthA, _strengthB, n);
position.xyz += normal * w * 位移;
```

The noise value goes through smoothstep to become a displacement weight between 0 and 1. Those two strength parameters tune how violent the jitter is.

> Since the orientation of a vent in the scene layout isn't known in advance, a `_flip` can be added here to decide whether the displacement runs along the normal's positive or negative direction, so it adapts either way.

The cost of this layer is one extra noise sample in the vertex shader — and in exchange the jitter comes out more random and more natural looking.

## Shader: Scroll

You can see the air travelling forward, and the essence of it is that the texture's sampling position on the mesh moves along its length.

```hlsl
float2 uv = uv0 * _airtilling;
uv.y += _LastDistance + _SpeedVar * (_Time - _LastStartTime);
```

`_airtilling` is the tiling count; it can be set to (1, 2), tiling twice lengthwise, so two bands of rhythm can scroll along one ribbon. The scroll amount is a sum of two terms: the distance already travelled, plus the current speed times the time since the speed last changed.

## Shader: Finishing

The effect has to blow out and also draw back in, and the edges at both ends have to be soft.

```
// _size goes from 0 to 1; the length window stretches from [0,0] to [-0.5,1]
float len = smoothstep(-0.5 * _size, _size, uv.y);
alpha *= len;

// soften the tail, transitioning between 0 and _FadeEdgeStart
float soft = smoothstep(0.0, _FadeEdgeStart, uv.y);
alpha *= soft;
```

`_size` is a ratio from 0 to 1, and it feeds the threshold along the length. At runtime a tween library pushes it from 0 to 1 and the ribbon unfurls outward from the vent. Run the other way, easing slowly back to 0, and the ribbon retracts.

# Textures

![出风材质的两张关键贴图](./fig_air_textures.png)

The left image is darkened top and bottom with a bright band through the middle; tiled twice lengthwise and scrolled, what you see is two bright bands pushing outward along the airflow. That one is for the scrolling.

The right one is a mask: a white circle, bright in the centre, radially decaying to transparent at the edge.

The pattern gives the light and dark rhythm along the length; the mask handles the sideways edging, so the two sides and the tail of the ribbon go from solid to soft with no hard edge.

# Mist

What the particles add is the thickness of the airflow effect: they form a layer of mist around the vent and the ribbon. Configuration-wise it's set up as thin mist, with a soft puff of smoke as the texture and alpha blending. Specific parameters omitted.

# Closing

Real air is invisible by nature. The air here, though, is really a concrete representation for the user to watch and steer.
