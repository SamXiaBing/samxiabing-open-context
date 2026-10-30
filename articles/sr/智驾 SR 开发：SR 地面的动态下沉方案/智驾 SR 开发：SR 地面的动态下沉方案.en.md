---
title: "ADAS SR Development: Dynamic Ground Sinking for SR Terrain"
date: 2026-09-29
series: sr
no: 
status: published
visibility: public
wechat_url: ""
lang: en
---

> Last post covered the flow of dashed lane lines. This one targets a much smaller problem — I genuinely could not find a broader topic, so I figured I would write up a small idea, which is probably easier on both writer and reader.

When SR constructs the relative relationships between objects in the world, it generally keeps the ego vehicle fixed at the origin. That design keeps the camera stable and the math simple. As a result, not only the ego vehicle but also the ground beneath it is pinned to the origin.

> Some designs have no ground at all and rely only on the lower hemisphere of the skybox. What we discuss here is the version that has ground.

That ground layer is a ground-hugging mesh plus a ring of skyline at the edge. The ego vehicle's sense of being planted on the road, and the nearby ground reflections, both depend on this layer.

But with memory parking, once the map is built, the garage floor really is underground — every road point's world height is negative. The ground would still sit at y=0 while the car and all the road points have sunk below it, and that obviously does not work.

# The solution

Compute the environment root node dynamically: position and scale are derived from the current road points' bounding box rather than being fixed values.

**Y axis: take the lowest road point**

```
private float ComputeDynamicEnvGroundY() 
{ 
  float minRoadY = 道路点最小Y; 
  return Mathf.Min(0, minRoadY) + dynamicEnvGroundOffsetY; 
}
```

`dynamicEnvGroundOffsetY` is a small adjustment for Z-fighting.

**XZ: uniform scaling by bounding box radius**

```
private float ComputeDynamicEnvScaleXZ() 
{ 
  float radius = Mathf.Max(xSpan, zSpan) * 0.5f + envGroundScalePadding; 
  float scale = radius / envGroundScaleBaseRadius / algorithmFactor; 
  return Mathf.Clamp(scale, envGroundMinScale, envGroundMaxScale); 
}
```

The scaling is computed in four steps:

First, take the road points' bounding box in the XZ plane, and use the larger of the two spans divided by 2 as the radius. Take the long side.

Then add a layer of padding around the outside, so the road does not look cut off at the edge.

Then divide that target radius by the base radius of the art asset to convert it into a scale multiplier in Unity.

Finally, clamp it between 0.6 and 6, so the disc does not shrink so small that the background shows through, and does not get blown up by a large map.

*[Figures omitted; see the original WeChat article]*

> Controlling the ground involves showing, hiding, and moving ground objects. It is very easy for the ground to end up not restored during a state transition. That is a side effect of this approach, I suppose.

# Closing thoughts

Earlier I also considered an inverted dome. Since a dome is a hemisphere, it gives the central region a limited space with adjustable depth. It would satisfy memory parking's visual requirements without any computation, without control code, and without side effects. In the end it was unusable, because the post-processing does something special with rendering below the ground plane.
