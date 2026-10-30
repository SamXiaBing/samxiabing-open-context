---
title: "Cockpit 3D HMI Materials: Material States for Seat Adjustment"
date: 2026-10-10
series: rendering
no: 
status: published
visibility: public
wechat_url: ""
lang: en
---

> This post is about seat materials. Most of the 3D seat applications you see today render the seat in grey-white and use another color to highlight the parts being operated. That material doesn't look like much on the surface, so what I need to do here is just lay out the basic approach clearly.

Depending on the interaction state (selected, part highlighted, ignored), a seat needs at least three different materials -- six if you count day and night modes separately.

![fig_seat_states_day](./fig_seat_states_day.png)

# Why It's Designed This Way

Real seats obviously have their own colors and textures, so why do seat applications like to make the material grey-white? Here are my guesses:

- **The style came over from the 2D era.** Seat adjustment screens already existed in the 2D era, and users are already used to this visual language for observing the seat and interacting with the UI. Moving to 3D has to account for a smooth transition in learning cost.
- **A realistic 3D seat is hard to ship.** If the seat were made of realistic leather, it would have to match the materials of the car's interior. That adds implementation cost just for the sake of realism.
- **Grey-white is friendly to interaction and iteration.** The core content of a seat app is the adjustment controls and the effect of the features -- massage, heating, ventilation. If you lay a blue light strip over realistic leather, the leather's texture and specular highlights swallow most of it. But on a grey-white matte base, that light strip comes out almost pure color, so it reads immediately.

# Materials

The three states are selected, highlighted, and ignored, written as an enum.

```csharp
public enum MaterialState
{
    SeatChoosen,   // currently selected seat, grey-white
    SeatHighlight, // part being adjusted, orange
    SeatIgnore,    // all other seats, semi-transparent
}
```

Each state has its own tuned material asset, and each is split into a day and a night group, six in total.

The three materials actually use only two shaders, both generated from the same ASE URP Lit template. The selected and highlighted states use the opaque Lit_blend, and the ignored state uses the transparent version, Seat_Tran. The two shaders expose an identical set of material parameters; the only difference in rendering form is opaque versus transparent.

The transparent version takes its alpha from the a channel of BaseColor (0.149 by day, 0.31 at night), combined with Blend SrcAlpha OneMinusSrcAlpha and ZWrite Off to produce the semi-transparent effect. It also comments out the multi_compile variants for the main light shadows and SSAO, so it receives no shadows and applies no occlusion.

Switching state means swapping materials, done directly through sharedMaterial so that no material instances are created and no GC is generated.

## Parameters

Parameters for day mode:


| State            | BaseColor             | Metallic | Smoothness |
| ------------- | --------------------- | -------- | ---------- |
| SeatChoosen   | (0.88, 0.88, 0.90) grey-white | 0.1      | 0          |
| SeatHighlight | (1.00, 0.67, 0.50) warm orange | 0.1      | 0.4        |
| SeatIgnore    | (1, 1, 1, a=0.149) white  | 0        | 0.1        |


No textures are used at all: the selected state is pure grey-white, the highlighted state is orange, and the ignored state is pure white with an alpha. The seat's sense of volume comes from lighting, and the scene uses one directional light aimed at the seat from 45 degrees above and to the side of the front row.

Night mode parameters are a little different:


| State            | BaseColor           | Metallic | Smoothness |
| ------------- | ------------------- | -------- | ---------- |
| SeatChoosen   | grey-blue                  | 0.9      | 0.25       |
| SeatHighlight | warm orange                  | 0.5      | 0.2        |
| SeatIgnore    | (0, 0, 0, a=0.31) black | 0        | 0.1        |


Ambient light is weak at night, and a matte surface looks lifeless. Raising metallic and smoothness gives the seat surface a flowing sheen, so it feels more present.

---

# Wrapping Up

There's no real trick to seat materials. If you want a better result, it's probably mostly a matter of tuning the lighting and the material parameters.
