---
title: "Cabin 3D HMI Materials: Seat Comfort Feature Effects"
date: 2026-10-21
series: rendering
no: 
status: published
visibility: public
wechat_url: ""
lang: en
---

> The previous post covered the seat materials. This one introduces the feature effects tied to seat comfort: heating, ventilation, and massage.

Unlike the earlier approach, what we do here is deploy a transparent mesh — a quad — over the backrest and cushion surface, rather than layering more effects into the seat's own shader. There is nothing special about the technique itself; the art team just has to be willing to produce an extra quad. The benefit is that it is easy to extend later with more complex work, instead of cramming too much business logic into a single seat material.

*[Figures omitted; see the original WeChat article]*

---

*[Figures omitted; see the original WeChat article]*

- Heating and ventilation use the same material. In essence, the two effects differ only in `_BaseColor`.
- Massage uses a different material, though that material is not the main body of the effect; massage generally comes with all sorts of other animated effects.

---

# The Quad

*[Figures omitted; see the original WeChat article]*

The quad's shader is a simple gradient shader whose main job is computing opacity. The fragment alpha is the product of several terms:

```hlsl
// negate the absolute distance to the center, then smoothstep the transition
float d = abs(uv.y - center);
float band = smoothstep(_LowerBound, _UpperBound, 1.0 - d);
alpha = _Alpha * 颜色 * band * modeBand;

```

The `_LowerBound` and `_UpperBound` parameters frame the boundary of the transparent region on the backrest. Day and night mode, and likewise heating and ventilation, are driven by interpolated changes between different `_BaseColor` values.

---

# Mask

The backrest effects rely on a mask texture to reveal and occlude different regions. Business needs — certain massage effects, for instance, or comfort effects — call for switching between roughly the upper lumbar, mid lumbar, lower lumbar and upper back areas. So we use a single texture.

*[Figures omitted; see the original WeChat article]*

The red, green and blue channels correspond to the upper, upper-middle and lower-middle parts of the backrest. Different lumbar positions read the same texture, and a keyword decides which segment to sample — a design that saves a few textures.

> Once the shader is ready, different heating and ventilation levels are achieved purely by changing the configured parameters.
>
> At runtime, the business logic uses DOTween to tween color, lowerBound, upperBound and alpha dynamically.

---

# Effects

So far we have talked about the quad, but seat massage generally layers various small effects on top of it.

There are a few common approaches:

- Material particles: attach a particle emitter to the seat surface and use particles to express things like airflow or rising heat.
- Sprite-sheet particles: bake the effect's frame sequence into an atlas and have particles play atlas frames one by one. Good for effects with a clear shape, such as ripple propagation or heat shimmer.
- Pure material animation: animate material parameters so that surface color or opacity cycles, producing a pulsing or gradient effect.

Which one to use depends on how the art team designs the effect.

---

# Closing

Most of the time, seat effects are built by technical artists and 3D motion designers. The shader is only responsible for turning parameters into pixels; how you tune those parameters may well be the more important part.
