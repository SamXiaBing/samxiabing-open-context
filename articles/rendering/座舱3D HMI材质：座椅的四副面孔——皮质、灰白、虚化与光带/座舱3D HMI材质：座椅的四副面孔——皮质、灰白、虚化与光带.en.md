---
title: "Cockpit 3D HMI Materials: Four Faces of the Seat — Leather, Gray-White, Ghosting, and Light Bands"
lang: en
date: 2026-09-15
series: rendering
no: 
status: published
visibility: public
wechat_url: ""
---

# Cockpit 3D HMI Materials: Four Faces of the Seat — Leather, Gray-White, Ghosting, and Light Bands

> The previous post covered where wheel metalness comes from. This one moves the camera off the wheel and into the cabin to talk about the seat. The same seat has three completely different faces: in the car model, in the seat app, and when a feature is turned on.

![fig_seat_normal](./fig_seat_normal.png)

Look at this image first. It isn't a photo of a seat; it's the seat's normal map. With the whole interior UV-unwrapped, the seats, dashboard, door panel stitching, leather grain and bevels are all drawn into this one texture. A good half of the "leather feel" in the car model is hiding in this purple image.

In a cockpit 3D HMI, the seat actually has to show up in three completely different places: the seat inside the car model's interior, the seat in the seat app, and the seat when a feature is active. The material approach differs in each. This post takes all three apart as they appear in one project, then looks at how the ventilation, heating and massage effects are layered on top.

# Car Model Interior: Leather Lives in the Normals

The interior seats in the car model use the engine's car paint and interior shader with a full set of PBR textures: a blackened base color map, a normal map, and a metallic-roughness map.

The interesting part is the base color map. Open it and the whole thing is nearly black, with only a little grayscale variation where parts meet. The leather feel isn't painted into the color at all.

So where does the leather feel come from? Normals. Stitching, leather grain and part bevels all live in the normal map, so once lighting hits them at render time the bumps appear on their own. That's also the upside of a dark interior: color hides weaknesses while normals supply the detail, and a single 2048 normal map carries the entire interior's texture quality.

There's also a practical consideration behind this setup. The interior is black and the base color map is nearly pure black, which means artists don't need to iterate on color at all; all the visual weight goes to the interplay of lighting and normals. The leather feel is lit into existence, not painted in.

# Seat App: One Gray-White Material Set with Three States

The seat app takes a different approach. Here the seat no longer aims for realism; it's a clean gray-white display model, paired with a switchable floor (carpet, sand, and wood grain sets).

The gray-white seat's own material comes in with the imported model. What actually decides its color is a set of three materials swapped by state. The project builds separate material directories per vehicle model and per day/night mode, and loads them at runtime according to state:

| Material | State | Color (as measured) | Smoothness | Look |
| --- | --- | --- | --- | --- |
| SeatHighlight | Highlighted | 0.95, 0.95, 0.93 | 0.4 | Near white, opaque |
| SeatChoosen | Selected | 0.53, 0.52, 0.52 | 0.52 | Mid gray, opaque |
| SeatIgnore | Ignored | 1, 1, 1 (alpha 0.15) | 0.4 | White, semi-transparent |

The three states map to three interaction meanings. The seat the user is adjusting is called out with the highlight state; the currently selected seat keeps its presence in mid gray; unrelated seats fade to translucent white so the eye focuses automatically.

![fig_seat_states](./fig_seat_states.png)

The essence of this approach is that the material is the state. Every part of the 3D seat — backrest, cushion, headrest, leg rest, armrest — is its own mesh, and interaction changes not just numbers but which "outfit" each part wears. The seat is further split into high-trim and low-trim prefab sets, with one material directory per vehicle model and per day/night, assembled into a path from signals at load time.

# Interaction Ghosting: The Translucent Ignored State

The ghosting is implemented right inside the ignored material. The three states use two shaders: highlight and selected go through the blended car paint shader, while the ignored state uses a dedicated transparent seat shader.

The ignored state's base color is white with an alpha of only 0.15. So while the user adjusts seat A, seats B, C and D all turn into a white ghost: you can still tell a seat is there, but it doesn't compete for attention at all. When the user taps to switch target seats, the new target goes from mid gray to white highlight and the old target drops back to translucent. The eye follows the material.

This costs almost nothing: no dissolve or blur effect is written at all, just a swap to a material whose color carries alpha. Translucency plus a light color naturally reads as "stepping back" against a dark background.

# Ventilation, Heating and Massage: A Light Band That Breathes

Switch to the 3D car model in another project and the seat has a fourth face: feature effects. When the user turns on seat ventilation, heating or massage, a visualization lights up at the corresponding position.

The implementation layers an effect material over the backrest and the cushion. In code, each seat position carries two effect controllers (one for the backrest, one for the cushion), and each holds two materials: one for heating and ventilation, one for massage and soothing. The effect itself is a light band: two floats in the material, an upper and a lower bound, define a range on the backrest, alpha controls visibility, and color is set per feature.

All colors come from a config table, and the dimensions fan out widely: four features (heating, ventilation, massage, soothing) times four levels, times day and night, times backrest and cushion, each combination with its own color, range and alpha.

| Feature | Daytime band (level 1, as measured) | Nighttime change |
| --- | --- | --- |
| Heating | Orange, range covering the whole backrest | Color shifts to HDR bright orange, alpha drops to 0.13 and increases with level |
| Ventilation | Light blue, slightly narrower range | Same hue family at night, alpha likewise increasing with level |
| Massage | Mint green, covering the backrest | Shifts to a low-alpha teal at night |

Daytime uses a solid color with alpha at full. Nighttime lowers the alpha and shifts the color to an HDR bright value so the band glows in a dark environment instead of looking painted on. Level changes show up in range and alpha: the higher the level, the tighter the band's boundaries and the brighter it gets.

Massage has one more layer: the band on the backrest has to move with the massage technique. The material has six mode keywords preset (default, upper back, waist, upper waist, mid waist, lower waist), and when the massage program switches technique, the code flips the corresponding keyword so the band lights up at a different height on the backrest.

![fig_seat_band](./fig_seat_band.png)

None of these changes snap: all four parameter groups — color, range and alpha — ease over 0.5 seconds, so when the level changes the band flows rather than jumps.

# Closing

One seat, four faces. In the car model the leather comes from normals; in the app the interaction comes from a three-state material set; ghosting comes from a single translucent white; feature effects come from a configurable light band. No approach is better than another; each is whatever the context demands. The car model wants realism, the app wants clarity, the features want perceptibility. Once you're clear about where this seat appears and what the user wants from it at that moment, the material plan follows on its own.
