---
title: "ADAS SR Development: Height-Based Trimming of the Cruise Trajectory to Avoid Multi-Floor Overlap"
date: 2026-10-29
series: sr
no: 
status: published
visibility: public
wechat_url: ""
lang: en
---

> Beyond the loop-back segment trimming covered in the previous post, SR memory parking has another problem: trajectory lines from multiple floors can occlude one another when rendered. The mapping result stores lines per floor, so when the car cruises on one floor and the whole line is drawn, segments belonging to other floors show up as well.

![](./fig_cruise_problem.png)

The left figure shows one merged line spanning three floors; the right figure shows the consequence of drawing all of it: the car is on B2, and the B1 segments still make it into the picture.

> In the mapping result, each floor has its own trajectory line. That one is for the overview and single-floor views. The line shown during cruise is a different one: it takes the trajectory points of every floor, joins them in the floor order and road order recorded during mapping, and stitches them into one very long line.

# The Approach

The current approach trims the trajectory line to a height band above and below the ego car — generally, measured from the car's center, 1 m down and 2 m up. The numbers can be tuned against real test results, aiming for a configuration that doesn't trip the problem easily. The trimmed window moves with the car (in fact the car isn't moving; the environment is).

![](./fig_cruise_solution.png)

The left figure shows where the height band sits and its upper and lower limits; the right figure shows the stretch that remains after trimming: take the point closest to the car horizontally, then extend forwards and backwards.

## Finding the Point Range

Step one filters by the car's height: points outside the band are dropped. Step two finds the point closest to the car in the horizontal plane among those left, and takes it as the anchor. Then expand from the anchor in both directions, a point at a time, until the band is exceeded. What you end up with is one continuous run of points.

```csharp
// filter by height first, then pick the point closest to the car in XZ as the anchor
int anchor = -1;
for (int i = 0; i < worldPoints.Count; i++) {
    Vector3 p = worldPoints[i];
    if (p.y < minY || p.y > maxY) continue;   // skip
    float d2 = (p.x - car.x) * (p.x - car.x) + (p.z - car.z) * (p.z - car.z);
    if (d2 < bestDistSq) { bestDistSq = d2; anchor = i; }
}

// expand forwards and backwards from the anchor
int start = anchor, end = anchor;
while (start > 0 && inWindow(worldPoints[start - 1].y)) start--;
while (end < worldPoints.Count - 1 && inWindow(worldPoints[end + 1].y)) end++;

```

If not a single point falls inside the band, hide the whole line.

## Drawing

Copy that run of points out, subtract the first point from each of them to turn them into local coordinates, then draw. The drawing method is the same one described for SR lines in earlier articles.

> To avoid Z-fighting, lift it a little more, 0.03 say.

![](./fig_cruise_downhill.png)

Here's how it looks: the car is on a downhill curve, the line extends forward with it, and the already-driven part — the head of the line — gradually hides, instead of dragging a whole-floor line behind the car.

# Closing

Besides this method, there are other ways to avoid multi-floor trajectory lines overlapping, especially on downhill turns. For example, bounding the length of the line in front of and behind the car, or fading the line according to the virtual camera's view angle.
