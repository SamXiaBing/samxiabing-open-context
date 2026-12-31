---
title: "When AI No Longer Needs Us to Do 3D This Way"
date: 2026-12-08
series: misc
no: 
status: published
visibility: public
wechat_url: ""
lang: en
---

Two weeks ago, a friend sent me a video of Tesla FSD V15's Reality View. Watching it, I felt shocked, excited, and also a bit anxious and at a loss. Two weeks have passed now, and I want to sort out some of what I've been feeling in that time.

![image](./图1.png)

Seeing the effect for the first time really was stunning. It felt a bit like opening a bronze gate and seeing the "**ultimate**" behind it. The cars and roads we used to see in SR always had a certain 3D-model feel to them. This time, the picture was already close to a street scene shot by a real camera. Even the clouds in the sky matched the real scene exactly.

My first reaction was: have they already pulled off real-time Gaussian splatting through a feed-forward Gaussian splatting model? It wasn't until the next day that I learned from X and other channels that this wasn't done with a game engine at all, but with a Pixel In Pixel Out approach. Honestly, that felt like being hit from a higher dimension.

Then I thought about the technical articles I've written, and the "traditional-craft" SR I'm still doing every day: modeling, deploying assets, building scenes, wiring up interactions, tuning rendering, optimizing performance. Suddenly it felt like the things we did in the past, are doing now, and will still be doing for a while, are being laughed at by AI.

What Reality View shows made me realize: maybe we won't need to build scenes the way we're used to, and maybe we won't need a traditional real-time rendering pipeline either. Starting from visual features, it can generate a picture close to the real environment directly.

That raises a very practical question:

**Do users just want a realistic enough visualization of the environment? If AI can already do that, will users still need our "traditional-craft" SR?**

I don't think we can comfort ourselves with "there's still 3D graphics under the hood" anymore. If the future really does use diffusion models or world models to represent and generate space, it simply won't need the production pipeline we used to have.

Of course, the car-model desktop, the AC and seat controls, scene modes — those businesses are still around. But we've lost a very important piece of ground: the driving-assistance visualization tied to the car's core functions.

# What's different about the technical approach?

Let me first briefly recap how the SR we're familiar with gets built.

The traditional SR pipeline goes roughly like this: the perception system recognizes vehicles, pedestrians, lane lines, traffic signs and other targets from camera, radar and other sensor data, organizes that information into structured data, and hands it to the cockpit. The cockpit creates or updates the corresponding objects in the 3D scene based on that data, and finally hands it to the real-time rendering engine to put the picture on screen.

Simply put:

**Camera/radar → perception results → structured objects → 3D scene → real-time rendering → screen**

In this system, 3D HMI has quite a lot to do. We have to map perception data to render objects, maintain vehicle, pedestrian and road models, and handle their positions, poses, occlusion and state changes. Beyond that, asset loading, frame rate, memory, GPU performance and adaptation across different car models are all daily work.

The biggest advantage of this approach is controllability. What each object is, where it is, and what state it's in are all explicit data. The final picture is fairly deterministic too.

But it comes with a precondition: **the system has to know what it wants to represent first, and then we figure out how to draw it.**

For example, adding a new kind of perception target might mean extending the interface, adding models and visual details, making assets, and then tuning the rendering until it looks right. Every new kind of thing comes with its own corresponding set of work.

Reality View appears to take a different path.

According to what's public so far, Tesla's Universal Vision Encoder (UVE) encodes camera frames into visual features. On top of that, besides the model used for driving decisions, there's a separate generative vision branch that produces the Reality View picture through a diffusion model.

So the two approaches can be roughly put as:

- Traditional SR: organize perception results into a structured 3D scene first, then draw it with a rendering engine.
- Reality View: start from visual features and generate a continuous picture of the environment directly with a generative model.

So far, Musk's public statements haven't explained UVE's exact network structure, training method, denoising process or full inference details. But the fact that the technical approach is completely different is obvious by now.

![image](./图2.png)

# What problems does it still have?

Reality View is not yet a polished product with no issues at all.

On X, Reddit and elsewhere, people have already reported some picture problems, such as blurry vehicle textures, misplaced positions, or an unstable picture. At the very least, these show that **generative visualization still has a lot of engineering problems to solve in frame-to-frame consistency, image stability and on-vehicle inference latency**.

That said, some users have also posted very clean footage, even in heavy rain and at night. What's interesting is that the car already warns that the current weather is bad, yet the road on screen still looks clear and natural.

That actually made me think of another question: **could there be some gap between the generated picture and what the car actually perceives and decides?**

After all, a picture looking clear doesn't mean the car really sees clearly, and an object appearing in the picture doesn't mean the system has necessarily recognized it as a target. I think these problems will most likely improve gradually — what we're seeing now is still an early product. But rather than staring at the flaws of one particular version, what I want to know is: **assuming generative vision gradually solves these problems and really matures, what does it actually give users compared with traditional SR, and what does it take away, from a product point of view?**

# On trust

I've always thought one important job of SR is to let the driver know what the car actually sees and what it's about to do.

Much of what happens inside a driving assistance system is invisible to the person sitting in the car. For example, has the system noticed the car and the pedestrian beside it? Why did it suddenly slow down? Is it about to change lanes, or keep going straight?

All of this needs to be expressed somehow so the user can understand it.

That's why traditional SR often uses white models, color blocks, outlines and simplified models. It isn't insisting on reproducing every detail of the real world; it wants to highlight the information the system considers important for the user to see.

From this angle, traditional SR is not just a 3D picture; it's also an interface that lets users understand the system's state.

Reality View, on the other hand, makes the picture look very close to the real world. For **ordinary users**, they may not know how these pictures are generated, and they don't much care about the technical approach behind them. Their experience comes mostly from direct perception.

So I think for most ordinary users, **Reality View will feel more trustworthy**. After all, facing a moving street scene made of real roads, cars and pedestrians, users more easily understand what kind of environment they're in. A concrete picture often resonates more than an abstract model.

But there's a subtle question here:

**The closer a picture is to reality, the more accurately it tells the user what the driving system actually understood — that doesn't follow.**

Based on the technical approach we can see so far, something appearing in Reality View may correspond to a target the system recognized, or it may just be picture content the generative model produced from visual information. The two can't be directly equated.

So the more realistic the picture, the more careful we need to be about this. We have to think clearly about the relationship between what's in the picture and the targets the driving system actually recognizes. Users need to see a natural environment, and also know what the car has actually recognized. Reality View may need to find a balance between the two as it goes.

![前方车辆_修正版](./图3.png)

Looking back at the two branches Tesla's driving system splits off from UVE, it suddenly struck me: one branch, Reality View, can make users believe in its driving system and buy its cars; the other is the driving system's own real capability, which keeps consolidating that trust. That's also why, alongside the V15 update, it simultaneously pushes the safety performance of its driving system.

# On interaction

At this point, another thought comes up: even if Reality View can reproduce the environment well, can it take over the things in traditional SR that relate to vehicle control and interaction?

For example, SR is usually tied together with the car model, vehicle control, cards and themes. We can tap the car model in SR to control the car's "four doors and two lids"; when a door opens or closes, the corresponding part on the model changes in sync. SR can also render the originally simplified perception targets in different visual styles.

So the value of traditional SR isn't just displaying a picture. Behind it there's a system of objects, interactions and visual expression. Can Reality View do those things?

I think it can do most of them, just with a different implementation.

Starting with the simplest: overlaying vehicle-control buttons, option panels or status text on the generated picture isn't much of an obstacle in itself. Even if the background is entirely output by a generative model, buttons, panels and text can be drawn separately by the traditional UI system and then composited with the background picture. And besides, we can already see its ability to overlay driving-arrow UI on the generated picture.

But if we want to tap a particular car in the generated picture directly, or tap a part on the car body, to trigger a precise interaction, that's not so simple.

A traditional 3D model has an explicit object hierarchy, part indices and collision areas. A door, for example, is an independent part, and we can tell whether the user tapped the front-left door or the rear-right door. But a car in a generated picture doesn't come with that information by nature. It is first of all a generated picture, not a mesh object you can pick up and operate on.

Future world models may gradually gain stronger spatial and physical understanding. Even if they can't yet, we could consider combining the generated picture with traditional 3D and UI systems. Not every capability has to be delivered by the same technology.

![03_vehicle_interaction_v3](./图4.png)

# On entertainment

One more thing I care about is the theming and stylization capability of traditional SR.

For example, an ordinary vehicle model can become a glowing wireframe with a tech feel; pedestrians can be highlighted with different colors and outlines; roads can be designed per theme and show a completely different visual effect. We can even make the whole environment change along with the cockpit theme and put together some more interesting scenes.

So can generative vision achieve these effects?

I think it can, but implementing them may not be so easy.

We want these style changes to be controllable. For example, after switching themes, all vehicles should change according to the same set of rules; pedestrians, roads and other elements should stay consistent too. It can't be a wireframe car in this frame and suddenly back to a normal car in the next one.

Traditional SR does stylization through explicit models, materials and rendering rules. The effects are designed in advance, so they're relatively stable and easy to control. Generative vision can of course achieve these effects through training and conditional control. But if we want it to do fine object-level control, such as changing only one car without affecting the other objects around it, we still have to solve object recognition, semantic constraints and frame-to-frame consistency.

So it's not that generative vision can't do stylization; it's that at least in the short term, traditional SR is still easier when it comes to controlling these effects exactly.

![image](./图5.png)

# On UI alerts

The alerts here mainly mean the visual effects in SR that overlay perception objects.

For example:

- When an obstacle is too close, a radar-shaped, color-gradient PDC effect appears around the vehicle.
- When an adjacent car is detected and opening the door could be dangerous, the door area is highlighted in red. In some designs, even if the door isn't actually fully open yet, the door on the 3D model is shown as open to alert the user.
- Under LCC, while the vehicle is decelerating, a deceleration-arrow animation is shown on the road.

In the end, all of these effects are about **turning the system state into information the user notices at a glance**.

![image](./图6.png)

Reality View can already show floating arrow indicators, and adding some other alerts later isn't unimaginable. But what worries me more is: **can these alerts be eye-catching enough in every environment, and understood at a glance?**

Think about it: the real road looks wildly different. Sometimes it's a clear sunny day without a cloud in the sky; sometimes it's heavy rain or night, with streetlights and headlights interwoven. A red alert effect we designed may behave completely differently against different backgrounds. Sometimes it's eye-catching enough; sometimes it may be interfered with by the background.

Generative vision could perhaps adjust alert styles dynamically based on the scene and object semantics. But that raises another question: should safety-related alerts be left to a generative model to improvise, or should a deterministic, controllable set of UI rules own them?

Also, I wonder: as driving assistance gets stronger and stronger, will drivers' reliance on these alerts in SR gradually decrease? They may still need to exist, but their importance in the user experience may not be as high as it is today.

So I can fully imagine generative vision gradually taking on more interaction and alert functions. But before that change actually happens, traditional SR still has its value, and may still be an important part of the driving-assist app software.

# Looking at ourselves

So what comes after that?

If that so-called future really arrives, what work that isn't easily replaced can we people who do 3D HMI still take on? After all, for AI the future may come very fast, and it won't necessarily wait until we retire.

> The friend who forwarded me the FSD V15 video got a soul-searching triple question from his "boss" the very next day:
>
> - Can your 3D do this effect? (No, this is done by the driving team)
> - Then can you build something on top of it? (Hard; adding anything probably means retraining the model)
> - Then what can you still do? (……)

And that's how I realized the anxiety from the start had actually stayed quietly in my mind all along. I realized that what we'd accumulated in the past suddenly didn't seem worth as much. Later I tried to rethink the boundaries of my own abilities, and I think there are at least a few things worth doing.

**First, don't tie yourself to a single technical approach.**

An understanding of the cockpit, the system, graphics and the engine will still carry a person who stays close to the business forward. It's just that along the way, you need some familiarity with generative vision and neural scene representation too. Know the boundaries of each, know which approach suits which problem.

**Second, shift from implementing effects to understanding the product.**

Whether it's "traditional-craft" SR or Reality View, what product requirements will push what technology to continue. Understanding the driving system, user perception and interaction needs surely has more of a future than taking a requirement and then "traditionally" coding it.

AI agents are changing how software gets produced. I think we need to be able to use AI to assist development, and go further: be able to break down a goal, choose a technical approach, organize agents to collaborate, and verify the quality of what's delivered. There's no doubt the bar for engineers will get higher — you'll need to be able to mobilize technology and resources to solve a complete product problem.

# Closing

Technology never advances along the work boundaries we're familiar with. And I don't think that means we should dismiss what we've accumulated in the past.

How much of it can keep working across a change in how things are produced, and how much of it only ever hung on particular tools and processes — that may be exactly what we need to spend time seeing clearly.

So don't worry too much. If you can't do SR anymore, go do HVAC. If you can't do any of it either, maybe go see which Chinese city GTA7 is interested in?
