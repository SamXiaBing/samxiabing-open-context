---
title: "ADAS SR Development: Flowing Lane Dashes"
lang: en
date: 2026-09-22
series: sr
no: 
status: published
visibility: public
wechat_url: ""
---

> The SR app displays the road lines on the road: single dashes, solid lines, white lines, yellow lines and so on. And as we know, when SR renders, the ego vehicle's position in game world coordinates never changes — it always sits at the origin. So if the car is to look like it's driving forward, that has to come from something other than the ego car: the movement of other perceived vehicles, and the road lines on the ground (the dashes).

First picture the lane dashes on a real highway: a white line, a gap, another white line, another gap, repeating forward in segments. As you drive, you see those dashes flow backward past the underside of the car, one segment after another.

In SR (ADAS rendering) we need to fake that same effect on screen. But **during rendering the ego vehicle doesn't actually move in the game world — it stays at the origin forever**. So how do we make the player feel the car is moving forward? Through those dash lines on the ground flowing backward.

And how do the dashes "flow"? It isn't the geometry of the whole line moving; **it's the texture that moves**.

# Step One: The Dash Texture

Imagine a tall, narrow image that runs top to bottom like this: a white segment, then a transparent segment, then white again, then transparent again, repeating all the way down.

This image is the dashes' texture. One property matters: its **Wrap mode is set to Repeat**, meaning that if you apply this texture to a very long surface and the image isn't long enough, it automatically tiles over and over.

In UV coordinates the V axis is the vertical one. As V goes from 0 to 1 the texture plays through once; as V goes from 1 to 2 it plays through again, exactly as it did from 0 to 1. **So every increment of 1 in V repeats the dash pattern once.**

# Step Two: Converting Distance into UV

But the texture repeats on a UV scale of 0 to 1, while real road dashes are measured in meters. How do we map one to the other?

**When laying out the UVs, compute V as accumulated distance divided by the dash cycle length.**

Concretely, when generating the lane line mesh we walk point by point along the lane centerline, and at each point we record how many meters we've traveled from the start — the **cumulative arc length**. Dividing that by a number gives the V coordinate for that vertex:

```csharp
// Strip UV: V = cumulative arc length / dash cycle length
uvs[i] = new Vector2(uvx, distance / unit);
```

Here `unit` (configured at 9 meters) is the length of one full dash cycle. It doesn't strictly follow real highway markings (typically a 6-meter line with a 9-meter gap). Nine meters per cycle is chosen to give the right visual density and sense of flow in SR's top-down view, and it can be adjusted through the DashedLength config entry.

So you can think of it this way:

- The car moves forward 9 meters
- The corresponding V value increases by 1
- Which corresponds to exactly one full loop of the texture
- Visually, one group of dashes flows past you

# Step Three: Flow

The "flow" part is easy. The dash mesh itself doesn't move, and the vertices' V coordinates don't move. But when we sample the texture, we simply **add a number that keeps growing over time to the V value across the board**.

Think about it:

- Where V=0, we originally sample the very top of the texture
- Add 0.5 across the board and V=0 now samples the middle of the texture
- Add 1 and V=0 is back at the top of the texture (because of Repeat, adding 1 changes nothing)

So as long as this offset grows gradually over time, the texture slides along the V axis bit by bit, and visually the dashes flow backward.

Here's what the mechanism looks like in action (same camera, offset advancing 5 meters every 0.5 seconds, equivalent to a flow speed of 36 km/h, rendered with the project's LaneMarker shadergraph and the Dashed texture):

![Flow in motion](./fig_flow_demo.png)

Across the four frames, the break positions of the two lane dash lines keep moving forward, while the solid edge line on the left of the frame doesn't budge — a solid line has no periodic pattern, so translating it means nothing.

## The Phase of the Flow

The flow formula is `V_final = V_initial + offset(t)`. Where does this time-varying `offset` come from?

There are two routes in practice: hand the phase down from the ADAS stack, or accumulate it locally on the client. The steps are broadly the same:

**Step one, lay out the UVs.** When generating the lane line mesh, accumulate arc length point by point along the centerline and divide the cumulative distance by the dash cycle length to get each vertex's V coordinate. The U direction corresponds to line width and is usually 0 to 1.

**Step two, compute the phase.** The offset can be a phase value delivered every frame by the vehicle-side protocol, or it can be integrated locally on the client from time and vehicle speed. Each approach has its own dependencies and its own risks.

**Step three, write it into the material.** Once you have the offset, you normalize it into the 0-to-1 cycle range in either case (anything beyond 1 behaves the same as its fractional part under Repeat mode, so there's no visible difference) and write it into the material's offset parameter. The shader uses that offset to sample the main texture and the dash pattern starts moving.

**Step four, handle the edge cases.** For example, solid lines don't participate in the flow, whether seams between segments need to be aligned, and whether multiple lane lines should have staggered phases. Both routes hit these details, and the thinking is similar.

### Route One: Phase Delivered by ADAS

Lane line data is delivered every frame by the vehicle-side protocol. Each lane line carries an array of segments, and each segment has its own line type, color, point list and `offset`:

```csharp
// offset comes from the protocol; all segments in the same frame share it
float laneOffset = laneMarker.offset;
for (int i = 0; i < count; i++) {
    laneline_piece_offset[i] = laneOffset;
}
```

The client normalizes the offset and writes it into the material:

```csharp
// Divide the offset by the dash cycle and take the fractional part
public void ChangeOffset(float offset) {
    if (laneMarker.data.LaneEdge) return;    // Edge lines don't participate in the flow
    float normalized_offset = (offset / 9f) - MathF.Floor(offset / 9f);
    mr.material.SetFloat("_LaneLineAnimOffset", normalized_offset);
}
```

The upside of this route is that **it's one less thing to worry about**: the phase is computed centrally by the ADAS stack and in principle aligns exactly with real distance traveled. The risk is that it isn't very robust: the protocol has to carry the offset, the shader has to consume it, and if anything is wrong or late, the "flow" stutters.

### Route Two: Local Computation, Vehicle Speed as Flow Speed

The other approach hands the offset calculation to the 3D side. The lane dashes update their offset once per frame:

```csharp
// Locally driven by time; flow speed = real vehicle speed
private const float m_SpeedFactor = 3.6f;

public void SetUVOffset()
{
    if (m_UVAnimMat.Count <= 0) { yOffset = 0; return; }

    yOffset += Time.deltaTime * (_carInfoModel.Speed.Value / m_SpeedFactor); // in meters
    if (yOffset > 100)
        yOffset = 0;

    foreach (var item in m_UVAnimMat.Values)
    {
        float scaleY = item.Item1.GetTextureScale(ShaderProperty.BaseMap).y;
        item.Item1.SetTextureOffset(ShaderProperty.BaseMap,
            new Vector2(0, yOffset * scaleY + item.Item2 * scaleY));
    }
}
```

The formula: `yOffset += Time.deltaTime * (Speed / 3.6)`. The 3.6 is the km/h to m/s conversion (since 1 m/s = 3.6 km/h).

This ties the dash flow speed strictly to real vehicle speed: cruising at 60 km/h, the dashes flow backward at 16.7 meters per second; the faster the car, the faster they flow, which matches the feel of actually driving.

Once the offset is computed, each dash material converts meters into a UV displacement and translates the main texture. There are two refinements for smoothness:

**One, staggered phase.** Each dash line's offset includes its own starting X coordinate (`item.Item2` is the X value of that line's first point). Adjacent lane lines therefore have their dash patterns offset from each other, so you don't get dashes across the whole screen marching in lockstep.

**Two, tiling takes part in the conversion.** Artists may well adjust this texture, so to guarantee the animation feels the same speed no matter how the texture is tweaked, I read the texture's vertical tiling from code first and multiply it by the real offset distance, using that result as the UV's V value. That way, whether an artist increases or decreases the texture density, the flow speed still follows real meters per second.

> The accumulated offset resets to zero at 100 to prevent floating-point precision loss from causing jitter over long runs;
>
> Only dash types (normal dashes, short dashes, double dashes, and dash-solid combinations) go into the flow list. Solid lines have no repeating pattern and don't participate.

## Closing

Each approach has its strengths: if ADAS can supply the data, its version is obviously more real, since a locally computed phase is animation-friendly rather than fact-friendly. But if the quality of that ADAS data really can't be guaranteed, then with product and design aligned, the second option is worth considering. Generally speaking, even if the local integration doesn't match reality, users won't care enough for it to matter.
