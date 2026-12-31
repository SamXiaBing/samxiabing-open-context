---
title: "座舱3D HMI特效：运动模式流光特效"
date: 2026-11-11
series: rendering
no: 
status: published
visibility: public
wechat_url: ""
---

> 驾驶模式，是一个常用到3D特效的业务模块，HMI的设计师一般会在这里布置一些树叶粒子、水、沙地、流光等效果来表达ECO，涉水，越野，运动模式。本篇就聚焦运动模式的流光特效，看看是怎么实现的。

![运动模式流光](./流光扫光.png)

上面所展示的设计方案，就是围绕车身的五道红光，顺着地面和轮廓扫过去。

# 光的轨迹

很明显，光流动的轨迹是预设的，所以这里用到的就是网格，用网格把光的路径给锁定。

首先，根据设计需求，网格的设计可能不同，制作上可以根据纵向对称，分成多组镜像的 Mesh。

上述效果用到了三组，分别是纵向上的底部、中部和顶部，其中顶部模型，只有单根。

![mesh](./mesh.png)

三片都在世界坐标里按车的轮廓建模并手工摆好，UV 沿长度方向展开，这一点决定了后面 shader 怎么让光扫动。每条“线”本质上是六边形管道。

![image](./图3.png)

# Shader

逻辑链路是：主贴图沿 UV0 滚动 → 乘 HDR 颜色 → 乘遮罩 → 乘顶点色与透明度 → 按 Blend 输出。

## 流动

```hlsl
float2 speed = float2(_MainTex_SpeedU, _MainTex_SpeedV);
float2 uvMain = uv0 * _MainTex_ST.xy + _MainTex_ST.zw
              + _OffsetCtrl * speed + speed * _Time.y;
```

`_Time.y` 是场景运行秒数，乘速度就是累计偏移。SpeedU 给 -1 让采样点相对网格后退，亮带看起来就往前推。`_OffsetCtrl` 用来给三条特效线条错开相位。

这里的 _MainTex 需要配一张横向有撕碎的纸条感的贴图。

## 遮罩

```hlsl
float2 uv_MaskTex_02 = input.ase_texcoord5.xy * _MaskTex_02_ST.xy + _MaskTex_02_ST.zw;
float cosTmp = cos( radians( Rotator参数 ) );
float sinTmp = sin( radians( Rotator参数 ) );
float2 rotatorTmp = mul( uv_MaskTex_02 - float2( 0.5,0.5 ) , float2x2( cosTmp , -sinTmp , sinTmp , cosTmp )) + float2( 0.5,0.5 );

float mask = tex2D(_MaskTex, uv0 * _MaskTex_ST.xy + _MaskTex_ST.zw).r
           * tex2D(_MaskTex_02, uv0 * _MaskTex_02_ST.xy + _MaskTex_02_ST.zw).r;
```

两张遮罩和主贴图共用 UV0，只是各有偏移。`_MaskTex` 由 SpeedU/SpeedV 影响流动，变化疏密程度；`_MaskTex_02` 不流动，靠 Rotator 转角度，影响流动时的形状。

## 颜色和混合

HDR 配色 (6, 0.54, 0)，Red通道超过 1，形成 Bloom 光晕并泛白，营造发烫的观感。混合是 `Blend [_Src][_Dst], One Zero`即 OneMinusSrcAlpha SrcAlpha。

Alpha的计算：

```hlsl
Alpha = saturate(1 - (顶点色.a * 颜色.a * MainTex_Alpha * Mask * Dissolve * SoftParticle * _Alpha * _AlphaInt_Tex));
```

与遮罩有关的都先相乘，得到哪里可见；再取一次反，让每个遮罩都能决定哪里消失。

# 结语

总的来说，流光效果由主贴图沿 U 的方向持续滚动，遮罩区域作为辅助，跟着动画变化，再配 HDR 颜色混合计算。