---
title: "智驾 SR 开发：不用补间库的车身部件动画"
date: 2026-10-12
series: sr
no: 
status: published
visibility: public
wechat_url: ""
---

> 这篇准备把车模上的部件动画是怎么驱动的写一下。我也知道，这部分内容其实不是SR的专属，只是SR会融入车控的部分，所以就借着这个系列讲一讲了。

对于一个3D世界中的物体，要给它做个位移、旋转的动画，可能会想到的就是补间动画（Dotween之类）。但是在此前项目中，补间库的使用是比较克制的。现在想来主要是因为：

- 补间库并不是编辑友好的。如果要用起来友好，需要为了所实现的对象去做专门的编辑面板。
- 补间库更适合去管理比较单一的，而非复合的动画需求。如果要管理的维度和属性变多了，写起来会失控。

所以我用的是引擎自带的 Animation/Timeline 工具。

*[配图见公众号原文]*

---

# 组件与部署

比如一个能开合的车门节点上，挂三个组件：

- **Animator**：挂 AnimatorController，里面放一个状态，状态里是美术做的开门动画 Clip。状态名默认配成 `Main`，也可以在 Inspector 上改。
- **TransformAnimator**：组件变换动画的控制脚本，定位为Animator控制的基础组件，要求同级有Animator  `[RequireComponent(typeof(Animator))]`。
- **CarDoorController**：车门控制器，这里是个例子，不同的部件有不同的控制器，带 `[RequireComponent(typeof(TransformAnimator))]`。挂它时会顺着链条把上面两个一并带齐。定位为业务逻辑层面的控制器。

所以部署一个部件动画，实际操作就是在物体节点上挂一个车门控制器，再回 Inspector 编辑好动画Clip，状态名、选择这个部件类型的 enum（左前门、右后门、后备箱等）

---

# TransformAnimator 

## 初始化

获取到 Animator 组件：

```csharp
void Awake() {
    _mAnimator = GetComponent<Animator>();
    _mAnimator.speed = 0;
}
```

## 循环

在Update中逐步推进动画帧，根据指定的进度去驱动动画，这里的进度就是根据开合度的信号值转换来的：

```csharp
void Update() {
    // 当前进度按速度推进
    _curTime += (_animateForward ? 1 : -1) * Time.deltaTime * _tmpSpeed;
    _mAnimator.Play(animationStateName, 0, _curTime);
}
```

给它一个 0 到 1 的浮点数，对应这段动画的进度百分比，它将动画播放到具体的一帧。如果信号给的值是连续的，那么据此播放的动画也会显得连续。

## 数据驱动

动画驱动是依赖信号数据，当收到了相关数据之后，用这个方法来驱动动画：

```csharp
// param: 0~1 的目标进度；canLerp=false 或 aniSpeed 传 10f 时瞬间到位
UpdateProcess(float param, bool canLerp = true, float fixedSpeed = -1f, float _aniSpeed = 1f);
```

`fixedSpeed` 传 -1 表示按剩余距离自适应速度，传具体值则匀速；`aniSpeed` 传 10f 是"瞬间跳变"，直接把当前进度设为目标，不做过渡。

配合速度对于进度变化的控制：

```csharp
if (_fixedSpeed == -1f) {
    _tmpSpeed = Mathf.Abs(_targetTime - _curTime) * 2f;   // 离目标越远走得越快
    if (_tmpSpeed < _minSpeed) _tmpSpeed = _minSpeed;     // 最小 0.25，避免收尾拖沓
}
```

## 其他方法

```csharp
SetCallback(Action onStart, Action onComplete);   // 设置开始/结束回调
PauseAnimation();  // 暂停推进（进度保留）
ResumeAnimation();  // 恢复推进
DisableAnimator();  // 直接禁用 Animator 组件
UpdateRecordValue(float value);  // 记录一个值
ResetAnimation(string exceptAnimationTransformName);  // 记录当前值，然后压回 0
RecoverAnimation(string exceptAnimationTransformName); // 恢复记录值
```

---

# 结语

这套做法不是什么特别的技巧，其主要的思想是尽量利用3D引擎自身的动画控制工具，而不过度依赖补间库。