---
title: "Cockpit 3D HMI Scenes: Visualizing the Sound Field"
date: 2026-11-04
series: rendering
no: 
status: published
visibility: public
wechat_url: ""
lang: en
---

> When the right half of the vehicle settings app needs to present animation in 3D, one of the tabs — Sound — has to use 3D rendering to depict a sound field you can't see. Every HMI design handles this requirement differently; what follows is a fairly simple one.

Broadly, rendering the in-car sound in 3D is about conveying the sound field layout of the whole cabin. Each sound field unit is an independent object, and in the delivered app this becomes the base for letting the user customize the sound field focus. As the image below shows, concretely it comes down to a few groups of rings at different sizes, a couple of glow spots, and a few different color schemes.

![28bb2672-1330-4645-b376-55f4099045d4](./图1.png)

In the design you can see the listening area expressed through the following visual cues:

- Speaker: the ring at the bottom of each listening area
- Sound field: the cone spreading outward from each listening area.

On top of that, an Animation component dynamically drives the Scale and Position of the speaker and sound field objects, forming a keyframed clip that plays out as a segment of sound playing animation.

# Sound field unit

![image](./图2.png)

## Part one

The first part is the ring at the bottom, which expresses the plane the speaker source sits on. This part is made up of three objects.

![image](./图3.png)

- A ring — the white part in the image

![image](./图4.png)

- A wider ring, using the same mesh asset but stretched along Z, serving as the base for the glow effect.
- A disc at the back — the widest orange shape spreading outward in the image. It gives the whole object its glowing backdrop.

![image](./图5.png)

## Part two

![image](./图6.png)

Similarly, you'll easily spot that there are three parts here too, and two of them are rings again — except these two rings no longer differ in thickness but in their scale on the X and Y axes. And one sits in front of the other.

The middle part is a clipped cone mesh, used to represent the field:

![image](./图7.png)

# Shader

Two shaders are used: one for the rings with definite form, and another for the things that glow, that need a gradient and have to dissolve from the inside out.

## The ring shader

```hlsl
// day and night base color
float3 tint = lerp(BaseColor_Day.rgb, BaseColor_Night.rgb, IsNight);
// pattern and mask
float3 pattern = pow(abs(tex2D(BaseMap, uv).rgb), BaseMapPower);
float  mask    = pow(abs(tex2D(MaskTex, uv).r),  MaskTex_Power);
// alpha multiplied step by step
float a = saturate(pattern.r * mask * vColor.a * Alpha);
// depth fade; with the switch on, clip by the edge value
float fade = saturate((sceneDepth - fragDepth) / Edge);
a = DepthFadeSwitch ? a * fade : a;
```

- Day and night each have their own base color, and the same material interpolates between the two with a 0 to 1 factor. That way switching between day and night doesn't require swapping assets.
- The pattern and the mask are grayscale images to begin with, and multiplying them directly would smear the edges into one blur. So they take the absolute value first and then a power, which makes the bright parts stand out and sharpens the sense of a boundary. The larger the exponent, the further the bright region spreads toward the middle, and the thicker the ring looks.
- Pattern brightness, mask, vertex color and overall alpha are all multiplied together. Multiplying in vertex color lets the mesh data be driven by animation, so one material can produce different looks.
- The fade calculation makes the surface more transparent the closer it is to the ground or the car body, and it can be used or skipped with the Switch toggle.

## The gradient shader

```hlsl
// Fresnel as the gradient weight
float ndv  = dot(normalize(worldNormal), viewDir);
float fres = _Bias + _Scale * pow(max(1.0 - ndv, 0.0001), _Power);
// inner and outer colors interpolated by Fresnel
float4 col = lerp(_GlassInColor * blurColor, _GlassOutColor * blurColor, fres);
// Fresnel's screen-space derivatives for distortion
float2 offset = float2(ddx(fres), ddy(fres)) * _DistorIntensity;
```

- Fresnel works as the weight: facing the camera head-on, the dot product is close to 1 and 1 - ndv is close to 0, so you see the inner color; toward the edges the weight rises and the color blends toward the outer one. The exponent controls the range of the transition — the larger it is, the more the gradient concentrates at the edge. This gradient is computed from geometry, so it always sticks to the silhouette when the object rotates or scales, instead of stretching the way a UV texture does.
- The two layers of color blend by that weight: inner and outer each multiply a blurred background, then get lerped by the weight. The center leans toward the inner color and the edge toward the outer one, and the transition comes out of that.
- The derivatives offset the sampling coordinates: ddx and ddy take the weight's rate of change on screen as the offset amount, perturbing along the direction where the gradient changes fastest. At small amplitude it's just an uneven edge; a bit larger and it's heat haze. The offset comes from Fresnel, so the distortion only lands near the silhouette and the center barely moves.

# Closing

This effect feels to me a lot like air conditioning airflow — that same odd pleasure of using something visible to describe something invisible. It left me feeling that what really has value is which shapes, which effects, which combination can express sound clearly enough that people can tell where the sound is.
