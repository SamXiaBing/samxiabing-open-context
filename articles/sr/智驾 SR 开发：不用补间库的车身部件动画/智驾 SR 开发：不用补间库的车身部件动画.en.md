---
title: "Smart Driving SR Development: Body Part Animation Without a Tween Library"
date: 2026-10-12
series: sr
no: 
status: published
visibility: public
wechat_url: ""
lang: en
---

> This post is about how body part animation on the car model is driven. I know this isn't strictly SR-specific -- it's just that SR incorporates the vehicle control side, so I'm covering it under this series.

When you need to animate an object in a 3D world -- move it, rotate it -- the obvious thought is a tween library (Doozy, DOTween, and the like). But in my previous projects, tween libraries were used sparingly. Looking back, the main reasons were:

- **A tween library isn't editor-friendly.** To make it comfortable to use, you'd have to build a dedicated editor panel for each object you animate.
- **A tween library suits fairly simple animation requirements, not compound ones.** Once the dimensions and properties you need to manage multiply, the code gets out of hand.

So I used the engine's built-in Animation/Timeline tools instead.

*[Figures omitted; see the original WeChat article]*

---

# Components and Deployment

For example, a car door node that can open and close carries three components:

- **Animator**: holds an AnimatorController with one state, and that state contains the door-opening animation clip made by the artist. The state name defaults to `Main`, but you can change it in the Inspector.
- **TransformAnimator**: the control script for transform animation on the component, positioned as the base component that Animator controls. It requires an Animator on the same GameObject: `[RequireComponent(typeof(Animator))]`.
- **CarDoorController**: the car door controller. This is just an example -- different parts have different controllers -- and it carries `[RequireComponent(typeof(TransformAnimator))]`. Adding it pulls the two components above along the chain. It's positioned as the business-logic-level controller.

So deploying a part animation in practice means: add a car door controller to the object node, go back to the Inspector and set up the animation clip, the state name, and the enum for that part type (front left door, rear right door, trunk, etc.).

---

# TransformAnimator 

## Initialization

Get the Animator component:

```csharp
void Awake() {
    _mAnimator = GetComponent<Animator>();
    _mAnimator.speed = 0;
}
```

## Update Loop

In Update, step the animation frame forward and drive the animation according to a specified progress. That progress here is converted from the open/close signal value:

```csharp
void Update() {
    // advance the current progress by speed
    _curTime += (_animateForward ? 1 : -1) * Time.deltaTime * _tmpSpeed;
    _mAnimator.Play(animationStateName, 0, _curTime);
}
```

Give it a float from 0 to 1 as the percentage progress through the clip, and it plays the animation to that specific frame. If the signal supplies continuous values, the resulting playback looks continuous too.

## Data-Driven

Animation driving depends on signal data. Once the relevant data arrives, this method drives the animation:

```csharp
// param: target progress 0~1; canLerp=false or aniSpeed=10f snaps there instantly
UpdateProcess(float param, bool canLerp = true, float fixedSpeed = -1f, float _aniSpeed = 1f);
```

Passing -1 for `fixedSpeed` means the speed adapts to the remaining distance; passing a concrete value means constant speed. Passing 10f for `aniSpeed` means "snap": set the current progress directly to the target with no transition.

Here's how speed controls the change in progress:

```csharp
if (_fixedSpeed == -1f) {
    _tmpSpeed = Mathf.Abs(_targetTime - _curTime) * 2f;   // the farther from the target, the faster it moves
    if (_tmpSpeed < _minSpeed) _tmpSpeed = _minSpeed;     // floor of 0.25 so the finish doesn't drag
}
```

## Other Methods

```csharp
SetCallback(Action onStart, Action onComplete);   // set start/complete callbacks
PauseAnimation();  // pause advancing (progress is kept)
ResumeAnimation();  // resume advancing
DisableAnimator();  // disable the Animator component outright
UpdateRecordValue(float value);  // record a value
ResetAnimation(string exceptAnimationTransformName);  // record the current value, then push back to 0
RecoverAnimation(string exceptAnimationTransformName); // restore the recorded value
```

---

# Wrapping Up

This approach isn't any special trick. The main idea is to lean on the 3D engine's own animation control tools as much as possible rather than depending heavily on a tween library.
