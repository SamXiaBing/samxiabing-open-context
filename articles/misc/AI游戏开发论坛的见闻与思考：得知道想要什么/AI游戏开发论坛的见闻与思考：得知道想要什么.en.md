---
title: "Notes from the AI Game Development Forum: You Have to Know What You Want"
date: 2026-12-22
series: misc
no: 
status: published
visibility: public
wechat_url: ""
lang: en
---

Last week I attended the 2026 Game Industry Annual Conference held in Shanghai, and signed up for its AI Game Development Forum as well as the AI Game Development Workshop.

My original reason for going to this event was simply to see how other people use ADE, and how they collaborate with AI. As for developing games with AI, I also wanted to check whether my attribution of my earlier failures was adequate.

This post only covers what I got out of the morning forum talks. All in all, although this was essentially a Codely showcase, with a third of the content being about Tuanjie Cowork, that didn't stop me from picking up some inspiration from the other talks.

*[Figures omitted; see the original WeChat article]*

# 1. Integrating Capabilities

This idea is actually the same as what was done with the Unity engine before. If you've seen its marketing material in the HMI space, you may remember how it draws a line out of each different software icon and finally merges them all into Unity. Some of these software tools are for code development, some are DCC (digital content creation). The core idea behind it is: let every role in the project use the same tool to create and communicate, reduce the cost of crossing between applications, and improve the efficiency of product creation.

So in the morning's first talk, Gu Shenhua's presentation on Codely, I noticed that its product capabilities are working hard to encompass more scenarios, including:

- The connectivity and interaction between the Agent and the engine, mainly embodied in the Bridge module, which lets the engine's capabilities come under ADE's control.
- Asset generation and management. Relying on the asset generation module, you can make 2D images, 3D models, audio and video inside ADE. Of course, this mostly connects to external models and then does the interaction inside ADE. For example Seedream, Tripo, Seedance.
- The Inspiration Center, a marketplace of cases that users have built with AI, showing developers how to invoke image, 3D model, animation and sound generation capabilities through natural language. Each work's page also lists the reference token usage and the original prompt. That one is really nice.

Besides the Inspiration Center, which made my eyes light up, there was one design that left a fairly deep impression on me: Canvas.

*[Figures omitted; see the original WeChat article]*

It's a tab inside the asset generation module. Normally, when we use AI to assist development, the way we interact is a chat window: we state a requirement, the model works, we check the result, and then we keep talking. And I had assumed that only video production tools like LibTV really need a canvas feature — I didn't expect that the development workflow for games, or rather 3D applications, would need it too, and the feature really does look like a great fit.

For example, if you want to create a character, the way you eventually work may not be typing in a chat box but creating a new canvas. On the canvas you can first create an image generation node, turning the text describing the character's appearance into a character portrait. Then you pull a video node out from there, using the just-generated image as a reference or as the first frame, to generate a short clip of the character standing normally or cheering excitedly, and finally generate the model and its motion based on the video.

Canvas puts the content, tasks and results of the design and development process onto an operable canvas, letting people and the Agent collaborate in a more intuitive space. And the way you use it made me realize: multimodal assets should be used in combination during asset production — text is the input to an image, video has to be output based on an image, and models and motion in turn need video to achieve more precise control.

# 2. Hardcore! Model and Harness

*[Figures omitted; see the original WeChat article]*

There was a talk where Chang Heng explained how, in the course of building this ADE, he got the large model and the harness to work together. Since I don't work in that specialty, a lot of it I can only understand conceptually. What I wrote down comes to a few points:

1. Four major modules: planning, memory, action, tools.

- Planning (Planner): break the task down, then generate some breakdowns and execution plans, and finally filter out the suitable plan.
- Memory: the strategy is that facts produced during online operation are written directly into this module. Then, offline, the facts already written get split, merged and re-indexed.
- Action: corresponds to his execution capabilities inside the editor. He covered the execution and acceptance mechanisms in the two states EditMode and PlayMode, plus two scoring mechanisms used to evaluate actions during training.
- Tool: corresponds to engine tools and external calls such as MCP.

2. Scene construction tasks are the hardest tasks. Placing all kinds of objects in a Scene isn't hard; what's hard is getting spatial accuracy right and understanding the parent-child node relationships in the object hierarchy. Compared with particle and shader tasks, basic editor operation tasks and physics-engine-related tasks, scene construction tasks have the lowest pass rate.
3. To develop this kind of thing, you first need a set of standards for accepting it. That's UnityBench, the benchmark for Unity game development tasks introduced in the talk. It covers 77 tasks and 7 categories of scenes, contains 1178 checks, and runs acceptance in parallel through different approaches such as EditMode and PlayMode.

These contents made me feel that for an Agent to genuinely take on complex tasks, the problems it has to solve internally are very complicated — especially since it has to manage the model on one side while also letting the Harness co-evolve. The two need to keep adjusting and optimizing based on task execution results.

Actually, while listening to this talk I had a doubt in my mind: building an ADE tool is already this much trouble, so is it realistic if I want to build a multi-Agent collaborative ADE aimed at a specific business domain — say, an Agent tool specifically for developing one certain type of game? If we also start from planning, memory, tools and action, what is there to reference, and what absolutely has to change?

# 3. Games Are First Made for Yourself to Play

*[Figures omitted; see the original WeChat article]*

Yang Dong shared a demo he made, *Tianji Defense Line*, developed using Codely and domestic models.

From here on, I started learning from hands-on production experience. First, a development approach that has been widely validated and agreed upon: validate the core gameplay first, then gradually add art assets. For example, use rules and a simple greybox to verify whether the game mechanics hold up, rather than pouring a lot of time into making polished models right at the start.

Second, **keep records**. During development, you need to require the AI to continuously save logs, screenshots and key videos, so that the Agent can look back at what it did before, which makes later analysis and modification convenient.

Another experience worth noting: don't constrain the AI's implementation approach too early. He gave an example of moving from HDRP to URP: if the sea surface's visual effect looks wrong, rather than telling the AI directly which Volume or which lightmap it should modify, it's better to state clearly the difference between the current effect and the target effect, and let the AI find the implementation path on its own.

But what really moved me in this talk was a line Yang Dong mentioned: **a game is first made for yourself to play. Only when you can play it yourself, and like playing it, do you have any chance of sharing it with others.**

That line cleared up my confusion about choosing a subject. When I tried doing this kind of development before, I would always first think about which platform is popular, which type is trending on that platform, which story theme is hot lately. But the result of doing that is actually pretty agonizing, because I don't have much enthusiasm while making it, so when a decision about gameplay logic, UI or asset details comes up, I simply don't have the mental energy or the clarity to answer — I don't know what I want at all. And a line that also came up several times in the talks was: **you have to know what you want.**

When it comes to making games, there are still far too many places where the creator has to make their own judgment. The time investment here is still huge. For example, a relatively lightweight game like *Tianji Defense Line* still takes three days and three nights. And *Liaozhai: Lanruo Temple*, which I'll get to below, takes a whole week for just a single level.

# 4. How Far Is a Demo from Commercialization?

The last morning talk came from independent developer Dakui. Don't be fooled by how unfriendly my heading above looks — Dakui's talk was actually a very practical one, the richest of them, and the one that went deepest into execution. He showed his experience at every stage of making his game project *Liaozhai: Lanruo Temple* — from design and asset production to code development, scene building and acceptance.

*[Figures omitted; see the original WeChat article]*

A few of the practical methods are worth borrowing:

- At the design stage, he first has the AI generate several Markdown documents based on the game's background and gameplay goals, laying out the gameplay, systems, numbers and specific requirements.
- At the modeling stage, he batch-calls modeling tools through CLI and MCP. He stressed in particular generating reference images first and then making models based on the reference images, rather than generating all assets directly from text. That gives better control over the consistency of the overall art style.
- At the code development stage, he adopted a division of labor between a planning model and an execution model: a more capable model (you know the one~) takes charge of planning, then hands over to a lower-cost model (such as DS, or some versions of GLM) to execute, and after execution finishes the planning model reviews it.
- At the acceptance stage, he has the AI generate a web report, presenting screenshots and screen recordings grouped by feature, so he can quickly check what work the AI actually completed.

These few methods are actually all quite practical. From the perspective of an individual developer, being able to finish, in a relatively short time, a Demo that includes scenes, characters, combat and interaction is already very impressive. But the work itself still felt to me like it lacks finish, lacks stylistic consistency. Xiaoqian, for instance (or should I call her the Ghost Bride?) — she's clearly still a good distance from really launching and being sold, and **how much token cost, how much personal time still has to go into that**? That's something this forum couldn't tell me, and something I couldn't figure out either.

# Closing Thoughts

I have to say, AI has already affected the game industry at the level of how engineering gets done.

That day I sent a message to a friend of mine who is an art director, asking whether 3D art these days is already using tools like Rodin and Tripo in large quantities. His answer was: for some simple, unimportant models, they're already used heavily. But for the game type he's responsible for, core characters and NPCs still need experienced modelers to do them. He did say, though, that what AI has made most obvious is amplifying programmer efficiency, and since his team has very few programmers to begin with, for now it isn't about to turn into a threat to anyone's career.

In today's environment, one person's idea really does have a chance to turn faster into something runnable and playable. But whether the work can ultimately move players still depends on whether the creator truly understands what they want to make.

This post omits the talk content from Zhipu, Tripo and Viggle. **Arm's neural rendering** and the afternoon **AI Game Development WorkShop** will be covered in a later post.
