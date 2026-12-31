---
title: "智驾 SR 开发：演算出的天空"
date: 2026-11-05
series: sr
no: 
status: published
visibility: public
wechat_url: ""
---

> SR的选题似乎越来越难找了，想了很久，今天也就只能想到这个题材，它看上去既属于周三的技术美术又属于周四的SR。它就是SR的天空，这个天空的制作方式比较特别，它没有贴图，没有云，也没有立方体贴图，它是很朴素地算出来的天空。

![上午中午](./fig_sky_noon.png)

![fig_sky_dusk](./fig_sky_dusk.png)

![深夜](./fig_sky_night.png)

上面三张图是同一公式、三组配色实现的不同时段的天空。第一张用的是日间参数，深蓝天顶加一条被过曝拉亮的地平线；第二张把颜色换成暖的，实现黄昏；第三张在原材质近乎纯黑的底色上往深蓝过渡，让夜里也有层次。

# 实现

有意思的是，这里并不使用贴图，而是用Shader算，真正参与计算的是四个 HDR 颜色和三段代码及参数：

## 一、天顶到地平线

```hlsl
float3 sky = lerp(_SkyColor, _SkylineColor, pow(1.0 - uv.y, _Gradient));
```

`_SkyColor` 是天顶颜色，`_SkylineColor` 是地平线颜色。日间参数里，天顶是 `(0.02, 0.11, 0.45)` 深蓝，地平线是 `(2, 2, 2)`，超过 1 的 HDR 值。夜晚模式天顶是纯黑 `(0, 0, 0)`，地平线是 `0.024`。

uv.y 是天空球的纵向坐标，1 在天顶，0 在地平线。取 1 减之后，天顶是 0，地平线是 1，再用 `_Gradient` 次幂拉出变化曲线。其中，日间模式 `_Gradient` 是 20，曲线很陡，使得过曝的白色被控制在地平线附近很窄的范围里。

![](./fig_sky_gradient.png)

## 二、太阳

```hlsl
float2 p = float2(abs(uv.x - 0.5), uv.y);
float d = clamp(distance(_GradientUV, p) * _LightScale, 0.0, 1.0);
color = lerp(sky, _LightColor, pow(1.0 - d, _LightPower));
```

`_GradientUV` 是一个二维的点，用来指定光源在天空上的位置。然后每个像素计算它自己到这个点的距离，乘 `_LightScale` 并转换到 0 到 1区间，再用 1 减、取 `_LightPower` 次幂，得到光晕的权重。`_LightColor` 是光晕颜色。

日间材质里 `_GradientUV` 可以配 `(0.5, -0.02)`，y 是负的，那么太阳被压在地平线以下。所以正午的画面上看不到太阳的圆盘，故意呈现完全湛蓝的天空。黄昏就会把光源抬到 `y = 0.12`，露出一点光晕，营造暖光的区域，当然你也可以不这么配。

![](./fig_sky_sun.png)

## 三、地平线以下

```hlsl
float s = smoothstep(0.0, _GroundStep, uv.y);
color = lerp(_GroundColor, color, s);
```

地平线以下的颜色也可以纳入计算，日间模式下可以使用 `_GroundColor` 配置浅灰，`_GroundStep` 配0.01，即在最底下很窄的一条里透出来，给远处的白线一个过渡，避免天地之间出现硬边。

这三段就是片元着色器里跟颜色有关的全部计算。

# 切换

切换不同的天空配置，存在两个跨度极大的断点：0.02 到 2.0，这就是差了两个数量级，还越过了 1.0 这条 HDR 分界线。如果直接 lerp，中点是 1.01，已经落在过曝区，就会出现一条发白的过渡带。

这些颜色在材质面板上按 sRGB 调的，作为普通 Color 属性，引擎在传进 shader 时会把它们转成线性值。所以这里先转回 sRGB，等于回到美术调色时的那个感知维度上，过渡带更窄也更干净。算完再转回线性，是因为后处理、混合、色调映射都按线性输入工作。

```hlsl
float3 groundColor  = FastLinearToSRGB(_GroundColor.rgb);
float3 skyColor     = FastLinearToSRGB(_SkyColor.rgb);
float3 skylineColor = FastLinearToSRGB(_SkylineColor.rgb);
float3 lightColor   = FastLinearToSRGB(_LightColor.rgb);
// ……三段计算都用这四个转换后的颜色……
float3 color = FastSRGBToLinear(lerpResult42);

```

![](./fig_sky_colorspace.png)

# 结语

如果不需要结合全天时段和天气特效，这种做法大概率是可以满足SR天空的设计需求的。它不采样贴图，可以省一次纹理的读取和相应的带宽。