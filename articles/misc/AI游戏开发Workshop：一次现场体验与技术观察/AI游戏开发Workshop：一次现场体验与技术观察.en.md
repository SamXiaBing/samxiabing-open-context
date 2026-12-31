---
title: "AI Game Development Workshop: A Hands-On Experience and Technical Observations"
date: 2026-12-28
series: misc
no: 
status: published
visibility: public
wechat_url: ""
lang: en
---

Continuing from the last post: [Notes and Thoughts from an AI Game Development Forum: Knowing What You Want](https://mp.weixin.qq.com/s?__biz=MzcwNzI4OTAyMg==&tempkey=MTQwNV9ZOWFPV1psTmFud2hZOXpSckxjSVVsQS1lWTJtTXJwY2lBNzhxcVZ4UXZob2RxLUpnenhOc3BEaEdxSk5WX0IxbHNxSkk2OFQ5VnVTUFJiTzZaUUN3MTFYVk5KSkFROEtqNHZiVjVfU09nYUhST1NxRXVZMHRuWFRNNGVJdmIzVUIxQzA3MDhqWTVEX0JtVFFTSkxkOWozWTlrdnI2V25pX2tETVJ3fn4%3D&chksm=f4c60dd5c3b184c349c3baa2b9f721502cc4b17394a254556f66a2c5efd1952f545234b8a951&token=1965971899&lang=zh_CN#rd)

I had never been to a workshop before. Since we were asked to bring a laptop, a charger and a mouse, my expectation going in was either a full-on group game jam or a hand-held walkthrough from zero to a working demo.

That is not what it was. There was no grouping and no zero-to-one; it felt more like a sharing session about experience and finished work.

![image](./1 现场.png)

The room had rows of long white office desks. Each was wide enough for two people side by side, but the depth and the legroom were actually pretty tight. Every seat had a power strip and a sheet of A4 paper with the Wi-Fi password written on it. (Wouldn't it have been better to put the Wi-Fi password up on the big screen?)

None of that was a big deal, of course. What was genuinely awkward was the network: I arrived early and at first the connection was fine, but as people opened their laptops and got online one after another, the venue Wi-Fi couldn't keep up and stayed dead for long stretches.

Oh well. I was already there, so I might as well sit down and listen to the talks.

## 1. The Overall Flow

You can get the materials for this workshop here: [base project](https://learn.u3d.cn/tutorial/ai-workshop-2026/?tab=materials)

There are three game projects here, all fairly small, some of them single-level demos. The materials also include the prompts the teachers provided.

The authors of the three games then each came up to share some of the key points from making them. Compared with the morning talks, the afternoon sharing was more casual, and there was a Q&A too. When the author of *Afterbeat* gave his talk, he used a web page in the same art style as the game he had made. I liked that format; it offers a bit more room for interaction and presentation than an ordinary slide deck. It's just that the page layout reminded me of the FPS browser game built with Fable 5.2.

![image](./2 PPT.png)

Then the activity itself was: open the project and Codely, type the prompts in step by step exactly as written, and, um, that's it. At the end you can share your work (your other work).

## 2. What I Took from *A Boat in Wind and Waves*

What TechFusion showed was a stylized top-down sailing exploration game. In the live demo you could see the cannons, fishing nets and sails on the ship, along with sharks, pirates and a kraken. The sails bulge according to wind strength and can be furled; pirates can climb aboard merchant ships or the player's ship. There's also 4-player LAN multiplayer, with several people running one ship together: someone fishes, someone picks up the fish, and when pirates show up someone has to man the cannon. The gameplay itself has a bit of cooperative, chaotic comedy to it.

![image](./3 一船.png)

### The Sea Surface

The sea looks like an endlessly stretching expanse, but rendering only needs to handle the part visible on screen — the water off screen gets culled. That way more mesh detail can be spent on the area where the player's attention is concentrated.

He also mentioned that the sea isn't built from a single layer of mesh: it's three layers stacked to add wave detail near the boat, since the waves at the edge of the screen don't need to be that fine.

### The Hull

The ship's motion on the water isn't just a matter of steering forward, back, left and right either. To give the hull that pitching and swaying feel as it rides the waves, you set several sample points on the hull and sample the water height at those points.

What's used here is the Gerstner wave (commonly called a G-wave), which is a kind of mathematical waveform. Its advantage is that you can work out the vertical height at a given position fairly conveniently on the CPU. Once several sample points on the hull each have their water height, you can go on to compute how the hull's pose changes from the height differences between those points.

This sampling logic is also used for buoyancy. You first have to determine whether a point on the hull is in the water before deciding whether buoyancy applies to it. So the same water-height calculation serves both the visual swaying of the hull and the interaction between the hull and the water surface.

### Ropes

The ropes on the ship aren't just a static model hung there either. TechFusion explained that the ropes use Verlet integration to simulate control points, and then the positions of the display points on the rope mesh are computed from those control points, so the ropes swing naturally with the hull and the wind.

Verlet integration is often used for real-time simulation of things like particles, ropes and cloth. It derives motion from the current position and the position at the previous step, then applies constraints to correct the distances between points. Compared with maintaining a full velocity state for every point directly, this is more straightforward to implement, and it suits effects like these that need dynamic motion without too much computation.

### Sails

I think the part of this talk most closely tied to AI behavior was the performance optimization of the sails.

At first the AI produced a version of the sails that looked great: the cloth deformed with the wind and looked right visually. But he found the game ran terribly, down to a dozen-odd frames per second.

At that point it felt rather like a counterexample to what Yang Dong said in the morning talk about "letting the AI go find the implementation". His approach was to first ask the AI how it had implemented it. The AI had been computing the sail mesh vertices one by one on the CPU — that is, every vertex on the cloth mesh had its wind-driven position calculated by the CPU. So he had the AI change its approach and use a vertex shader to compute the sail vertices on the GPU.

In the Q&A someone asked how developers without a technical background should keep AI from wasting performance. His advice wasn't to demand that everyone master every low-level implementation in depth, but to keep a "broad and shallow" familiarity with common technical points: know what it does, what its advantages are, what problems it's suited to solve. Knowing, for instance, that a vertex shader can move vertex computation onto the GPU and thereby reduce the CPU's load is already enough to help you judge whether a given approach is reasonable; you don't necessarily have to go straight down into how the shader is actually written.

I think this is a reminder too: knowing a little more always lets you spot problems faster and handle them better. At the current level of domestic models, knowing a little more most directly means saving more time, rather than spending it keeping the AI company in pointless chatter.

Writing this, I want to go back to the Q&A when Dakui presented *Travel Companions in Bloom*. Someone asked: AI is currently really bad at character motion tasks — is there any way to improve it? Dakui's answer: give the AI a video as reference. Where does the video come from? Generate it with a smarter model.

Dakui's "there's no problem a reference can't solve" approach was quite an eye-opener for me. And not only for character motion: when answering "how does UI keep production quality under control", he also suggested having GPT generate a concept image referencing some game, then having a domestic model break it down and reproduce it.

So what I'm saying is: if you have TechFusion's rendering experience, you can solve the problem in one step — at least that way you save time and tokens. If you don't have professional technical experience, then you'd best have eaten it and seen it; at least you need to know what the thing is supposed to look like, and what in the world can be used as a reference.

## 3. The Prompts

After the explanations were over, everyone started typing in the prompts prepared in advance, and the hands-on part began for real.

Dakui's prompt felt fairly normal to me, because it's long and has a strong wish-list feel — it's basically all saying "here's what I want". It doesn't read like a work order. For example:

```
Please turn the Travel Companions in Bloom teaching project I have open into a PC fantasy-beast adventure game that can be played all the way through. Work directly in this project and use Codely to drive Tuanjie Engine. Start by looking at the existing scenes, characters, animations, UI, fonts and audio, and put them to use. The gameplay code is yours to write in this project. Move values, story dialogue and implementation are all yours to decide freely. I want a student playing for the first time to get through one adventure in about ten minutes.
```

Right after that comes a section from the player's point of view:

```
The first time I open the game, I want to see the protagonist and the five fantasy beasts in the same frame. The title screen has "New Journey", "Continue Journey", "Settings", "Exit Game". When there is no valid save, grey out "Continue Journey". Clicking "New Journey" starts the game directly. With a few lines of dialogue that can be clicked to advance or skipped, tell me where I'm taking the Stardust Meow and why we're setting out. When the dialogue ends, let me control the protagonist right away.
```

These two passages feel a lot like the work we hand an agent: tell it where to work, what's already there to use, what result you want, and then admit you haven't figured out some of the details yourself. At the same time, you can learn from his prompts: give context rather than just issuing commands; you can organize the requirements around how the player goes through the game, rather than listing features like a checklist; include acceptance descriptions; deliberately set up stages and complete it step by step in phases.

![花间旅伴_运行时展示](./4 花间.png)

By comparison, TechFusion's prompt for *A Boat in Wind and Waves* is kept much tighter.

Reading his prompt, you always get a sense of "I know what I have, so I believe you can do this". For example, step 04, where two players press E at the same time to grab the helm:

```
My partner and I walk to the helm at the same time and press E. A ship can only have one helmsman. Whichever valid request the host processes first succeeds, and the other player can't take the helm. After the original helmsman leaves or disconnects, the other player can take over.
```

And then he immediately pins down the "how":

```
Read the general part and 04 of 《接口约定.md》, and check Voyage.Act, Occupy, Ports.cs. Write only Assets/Multiplayer/Step04Helm.cs. Use the existing voyage validation for both the host's own input and client requests. Clients send reliable VoyageAction; the host trusts only the sending connection, and rejects stale rounds, duplicate requests, out-of-range requests, and an already-occupied helm.
```

To be honest, this prompt is a bit fake too. It doesn't sound like something a person would say the first time they open the project; it's more like a lesson plan that has already been scheduled. But never mind whether it's fake — I think it can remind us to do as much of the following as we can:

- Say clearly what can be changed and what must not be touched.
- Define clearly what needs my decision and what the agent can just do itself.
- What it has to look like to count as done, and be ready for me to verify.
- A few things to keep in mind during development, like how to handle errors and how to leave a development record.

As for *Afterbeat*, the game looks the most mature, but the prompt is the most fake; there's no way it's something you could say off the cuff in the middle of normal development.

For example, the first line of the boss fight prompt:

```
Wire the current empty hall up into a boss fight with a tutorial. Do it in one pass, changing only the four lesson methods at the top of Assets/MidnightMusicRoom/Scripts/Runtime/BossWorkshop.cs. Keep the moves the project already satisfies.
```

And then the roguelike part:

```
Only fill in the body of BuildRogueBoonOffer. The base project already clears rogueOffered when entering a new node, and reopening in the same room reuses it directly — keep both of those pieces of logic. Use a local List<RogueBoon> inside the method to collect the boons not yet owned, shuffle with UnityEngine.Random.Range(0, i + 1), and put at most three into rogueOffered for the first room and at most two for subsequent ones. Reuse the existing fields and the Random alias; no new member fields needed at all.
```

It even spells out how to shuffle with `Random.Range(0, i + 1)`, which two pieces of logic to keep, and that no member fields may be added anywhere along the way. That isn't stating a requirement — it's dictating a git diff. Sitting there, I felt the prompt was basically a cheat code.

So you can't learn prompts from *Afterbeat*; you learn gameplay and design:

- Gameplay: its highlight is turning the beat into readable combat information, linking rhythm-game notes with Souls-like combat combos.
- Design: letting AI take part in design — though the teacher used Codex — in the move design around "what you can do when you hear the drumbeat".

![image](./5 余拍.png)

## In Closing

Judging by the works the teachers showed, the directions people are trying are quite varied, and that's also the information help the afternoon session gave on what kinds of games can be attempted. Later I listened to two more creators introduce their own small demos, and then left early.

So I'd rather understand this afternoon as an experience and an exchange: it showed us the tools and the workflows, and also some of the directions creators are exploring.

What's a shame is that I still didn't learn any experience about getting to the commercial stage, such as: all the way to a stable launch, roughly how much does a game of each type consume in personal time, token cost, and subscription cost for related services (music, modeling and so on)? After the gameplay is validated, as you expand the game's content, how do you control quality, how do you keep the style consistent throughout, and will AI keep accumulating technical debt? What subject matter or genre is best suited to an initial attempt?
