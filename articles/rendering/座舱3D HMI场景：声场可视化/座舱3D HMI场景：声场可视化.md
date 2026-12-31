---
title: "座舱3D HMI场景：声场可视化"
date: 2026-11-04
series: rendering
no: 
status: published
visibility: public
wechat_url: ""
---

> 当车辆设置app的右半边需要使用3D来呈现动画的时候，其中一个tab页—— 声音，就需要用3D渲染将看不见的声场刻画出来。每一家的HMI设计在这个设计需求上表现不一，以下分享的是一种比较简单的。

整体上看，3D表现车内声音，是为了营造出整个室内的声场布局。每个声场单元都是一个独立的物体，在最终交付的应用中，在此基础上会提供声场焦点的自定义能力。从下图可以看到，具体来说就是几组大小不一的环、几处光晕，以及不同的配色。

![28bb2672-1330-4645-b376-55f4099045d4](./图1.png)

在设计上可以看到，听音区域做了以下视觉信息的表达：

- 喇叭：每个听音区域的底部圆环
- 声场：每个听音区域向外扩散的锥形。

此外，还会通过Animation组件，动态控制喇叭和声场物体的Scale和Position，形成一段K帧的Clip，呈现出一段声音播放的动画。

# 声场单元

![image](./图2.png)

## 第一部分

第一个部分是底部的圆环，用来表达喇叭源头的那一个面。这部分主要由三个物体组成。

![image](./图3.png)

- 一个圆环，图中白色部分即是

![image](./图4.png)

- 一个更宽的圆环，mesh使用的是一样的资源，但是在Z轴方向上给它拉大，用来作为提供光晕效果的基础。
- 一块背部的圆盘，图中最宽大的向外扩散的橙色物体就是它。用来提供整个物体的光晕背景感。

![image](./图5.png)

## 第二部分

![image](./图6.png)

同理，你能很轻易地发现，这里也有三个部分，且有两个都是圆环，只不过这两个圆环不再是厚薄的差异，而是在X和Y轴上的缩放差异。且一前一后。

中间这部分是一个截取的锥体 mesh，用来表现场域：

![image](./图7.png)

# Shader

用了两份 shader，有明确形体的圆环用一种，带有光晕效果的，有渐变诉求、要从里到外化开的，用另一种。

## 圆环Shader

```hlsl
// 日夜底色
float3 tint = lerp(BaseColor_Day.rgb, BaseColor_Night.rgb, IsNight);
// 图案与遮罩
float3 pattern = pow(abs(tex2D(BaseMap, uv).rgb), BaseMapPower);
float  mask    = pow(abs(tex2D(MaskTex, uv).r),  MaskTex_Power);
// 透明度逐级相乘
float a = saturate(pattern.r * mask * vColor.a * Alpha);
// 深度淡化，开关打开时按边缘值收边
float fade = saturate((sceneDepth - fragDepth) / Edge);
a = DepthFadeSwitch ? a * fade : a;
```

- 白天和夜里各有一套底色，同一个材质用 0 到 1 的系数在两者之间插值。这是为了切换昼夜时不用换资产。
- 图案和遮罩本来就是灰度图，直接相乘会让边缘糊成一片。所以先取绝对值，再做一次幂运算，这样使得亮部凸显，边界感更强。指数越大，亮的区域越往中间扩散，环看起来就越厚。
- 图案亮度、遮罩、顶点色和整体透明度乘在一起。乘顶点色是为了让网格数据可以被动画控制，实现同一材质，不同表现。
- fade的计算使得越靠近地面或车身越透明，这个可以根据Switch开关来选择性使用。

## 渐变Shader

```hlsl
// 菲涅尔当渐变权重
float ndv  = dot(normalize(worldNormal), viewDir);
float fres = _Bias + _Scale * pow(max(1.0 - ndv, 0.0001), _Power);
// 内外两层颜色按菲涅尔插值
float4 col = lerp(_GlassInColor * blurColor, _GlassOutColor * blurColor, fres);
// 菲涅尔的屏幕导数做扭曲
float2 offset = float2(ddx(fres), ddy(fres)) * _DistorIntensity;
```

- 菲涅尔当做权重，正对镜头时 dot 接近 1，1 - ndv 接近 0，看到的是内侧颜色；越往边缘权重越高，颜色混向外侧。指数控制过渡范围，越大越集中在边缘。这层渐变由几何算出，物体转动或缩放时始终贴住轮廓，不会被 UV 贴图那样拉伸。
- 两层颜色按权重混合，内外两层各乘一张模糊背景，再按权重 lerp：中央偏内色，边缘偏外色，过渡就出来了。
- 用导数偏移采样坐标，ddx、ddy 取权重在屏幕上的变化率当偏移量，沿渐变最快的方向扰动。幅度小只是边缘不规整，大一点就是热气扭曲。偏移量来自菲涅尔，所以扭曲只落在轮廓附近，中央几乎不动。

# 结语

这个效果给我的感受和空调出风类似，就是那种使用看得见的东西去描述看不见的东西的奇妙。让我觉得，真正有价值的是用什么形状，什么效果，什么组合，可以把声音表达清楚，让人能看懂声音在哪。