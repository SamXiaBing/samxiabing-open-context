---
title: "ADAS SR Development: Detecting and Trimming Loop-Back Segments on the Trajectory Line"
date: 2026-10-22
series: sr
no: 
status: published
visibility: public
wechat_url: ""
lang: en
---

> Earlier posts in the SR series covered how we handle the trajectory line for memory parking. During the learning phase, the trajectory drawn from the positions the car has driven can show some anomalies. The trouble is that along the way the car may reverse, yield to traffic, or even loop around in a small circle.

The figure below summarizes the anomaly cases:

*[Figures omitted; see the original WeChat article]*

The first two handling approaches from earlier posts:

*[Figures omitted; see the original WeChat article]*

The first two steps resolve most of this "frayed" trajectory problem. Earlier posts described merging neighboring points and deleting sharp corners.

# The Third Case

The third case happens to slip past the dot-product check. It is admittedly an extreme one, and it would be reasonable for the product side to decide it isn't worth solving. But if you do want to solve it, read on:

**Data characteristics**

- The angle between adjacent segments is 10 to 45 degrees, with the sharpest segment at 61 degrees and a dot product of 0.48. It looks like an ordinary turn — except that after turning, the car turned back.

The first two steps, especially the second, never trigger.

## A Different Data Dimension

Change the way you look at it: instead of asking how things change between each pair of points, ask how far along the main direction of travel the car has gone. In the figure, the horizontal axis is the point index and the vertical axis is projected progress along the main direction of travel in meters. The whole curve keeps going up, which means the car kept driving forward — only one stretch of it wobbles. And that wobbling stretch is the loop-around segment.

*[Figures omitted; see the original WeChat article]*

# The Solution

## 1. Pick an Anchor and a Main Direction

```csharp
Vector3 dir = current[i] - current[i - 1];
dir.y = 0f;    // flatten; ramp height should not take part in the horizontal test
if (dir.sqrMagnitude < minSegmentLengthSqr) continue;  // data that is too short is not a reliable direction
dir.Normalize();

float anchorProj = Vector3.Dot(current[i], dir);  // the anchor's reading along this direction
```

`i` is the anchor, `dir` is the forward direction at the anchor, and `anchorProj` is the baseline for progress.

## 2. The Trimming Test

```csharp
for (int j = i + 1; j <= maxJ; j++) {
    float p = Vector3.Dot(current[j], dir);
    if (p < minProj) { minProj = p; lowestIdx = j; }
    bool enough = (anchorProj - minProj) >= 1.2f; // went far enough back
    bool back   = p >= anchorProj - 0.35f; // has already come back
    if (lowestIdx > i && enough && back) {
        removeStart = i + 1;
        removeCount = j - removeStart;
        break;
    }
}
```

- **It went far enough back**: within the next 24 points, find the moment when the car is "furthest behind". If that lowest reading is more than 1.2 m below the anchor, the car really did back up a stretch — this isn't the small wobble of a normal turn (during a normal turn the reading barely dips).
- **It has already come back**: then look at the current point; its reading has returned to within 0.35 m of the anchor. This condition confirms that the car "went out and came back" rather than "went out and never returned".
- If both conditions hold, trim the segment `[i+1, j)`; `j` itself is kept as the join point.

## 3. Scan Again

After trimming one segment, rescan from the head: once the two sides are joined, another trimmable stretch may appear. A single pass only handles the first matching run of points.

> That is the behavior of the third step. It builds on the first two, and it applies only under the fixed memory-parking state and the given data variations.

# Closing

This third pass may still have problems:

- If the car loops most of the way around and heads off elsewhere, so the reading never returns near the anchor, the segment is kept.
- Sharp turns and detours overlap numerically, which makes the threshold hard to pin down clearly.
- The density of trajectory points also matters: dense areas may span only a few meters, while sparse ones stretch to ten-plus meters. Using the point index rather than distance can make trimming behave inconsistently.

Stepping back, I would rather draw exactly the line the ADAS system gives us, without heavy post-processing.
