---
title: "智驾 SR 开发：SR 地面的动态下沉方案"
date: 2026-09-29
series: sr
no: 
status: published
visibility: public
wechat_url: ""
---

> 上一篇写了道路虚线的流动，这篇瞄准的问题更小，确实也是没能找到更宏观一些的题材了，想着写点小巧思，可能对作者读者都轻松吧。

SR 在构造世界中物体的相对关系的时候，一般会以自车固定在原点不动，这样的设计下，相机稳定、计算简单。于是，不光是自车，还有它下方的地面也都被固定在原点。

> 有些设计没有地面，只依靠天空盒的下半球，这里谈论的是有地面的。

这一层地面，是一张贴地网格加一圈天际线环组成。自车的接地感、附近的地面反射，都依赖这层地面。

但是，记忆泊车功能在建图完成之后，车库地面在真实世界里就在地下，道路点的世界高度全是负值。这时地面还停在 y=0，而车和所有道路点都沉在地下，肯定是不行的。

# 解法

环境根节点动态计算：即位置和缩放从当前道路点包围盒动态算出，而非固定值。

**Y 轴：取道路最低点**

```
private float ComputeDynamicEnvGroundY() 
{ 
  float minRoadY = 道路点最小Y; 
  return Mathf.Min(0, minRoadY) + dynamicEnvGroundOffsetY; 
}
```

dynamicEnvGroundOffsetY 是用于 Z-fighting 微调的。

**XZ：按包围盒半径等比缩放**

```
private float ComputeDynamicEnvScaleXZ() 
{ 
  float radius = Mathf.Max(xSpan, zSpan) * 0.5f + envGroundScalePadding; 
  float scale = radius / envGroundScaleBaseRadius / algorithmFactor; 
  return Mathf.Clamp(scale, envGroundMinScale, envGroundMaxScale); 
}
```

缩放计算分四步：

先求道路点在 XZ 平面的包围盒，取横纵两个方向里更大的跨度除以 2 得到半径。取长边；

然后在外圈加一层 padding，避免道路贴边产生裁切感；

再用这个目标半径除以美术资源的基准半径，换算成 Unity 里的 scale 倍率；

最后用 0.6 和 6 做上下限的控制，防止圈缩太小露底、或被大图撑爆。

*[配图见公众号原文]*

> 对于地面的控制，会涉及地面物体的显示、隐藏和位移。很容易出现状态流转的过程中，地面没有复原的情况。这也算是个副作用吧。

# 结语

早前还想过一个方案，就是做一个倒扣的穹顶。由于穹顶是半圆，它给了中心区域这块一个纵深可调的有限空间。可以在不计算，不控制代码，不触发副作用的情况下满足记忆泊车建图的视觉要求。后来由于后处理对地面以下的渲染做了特殊处理，导致不可用。

