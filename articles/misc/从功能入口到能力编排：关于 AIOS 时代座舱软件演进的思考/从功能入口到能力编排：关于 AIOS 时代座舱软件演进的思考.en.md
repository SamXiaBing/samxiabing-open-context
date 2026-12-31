---
title: "From Feature Entries to Capability Orchestration: Thoughts on the Evolution of Cockpit Software in the AIOS Era"
date: 2026-11-25
series: misc
no: 
status: published
visibility: public
wechat_url: ""
lang: en
---

After last week's EAC Next-Generation Cockpit Scenario Innovation Forum, I was going back over the talks and realized that at cockpit-related events over the past two years, the word "agent" has come up more and more often. So I wanted to pull together what I already know about AIOS, and look at where it stands today and what changes it might bring, from the perspective of cockpit application technology.

The most direct impression is that the industry is trying to reach this goal: **users no longer go looking for feature entries — they just wake the cockpit voice assistant and say what they want to do, and the cockpit system then organizes different capabilities to satisfy the request.**

For example, a user planning a weekend hike might say: "This Saturday I'm taking my family to xxx Mountain for a hike, help me plan the trip: what time should we leave, when should we head back? Where can we get lunch? And is the battery enough — I don't want to run out halfway."

At that point, we'd want the cockpit system to call navigation maps for route planning, timing, and charging-station and restaurant search; call the system calendar capability to set a reminder; and then combine that with travel-app capabilities to help sequence the schedule, recommend restaurants, and flag things to watch out for. This is obviously not a single feature — it's a task that requires several services working together.

So from the product directions the industry has made public so far, **cockpit AIOS is trying to shift the way software is organized: away from feature entries and toward orchestrating capabilities around the user's goal.**

![image](./图1.png)

Legacy cockpit interaction logic is mostly built around feature entries: the system shows its capabilities, the user finds and assembles the features, and the system finally executes the operation. What AIOS takes as its starting point is the goal the user expresses, and the system has to organize the capabilities needed to reach it.

One talk even claimed that the user doesn't need to say anything explicit — AIOS can proactively identify potential needs from the in-cabin environment, confirm them at an appropriate moment, and then carry out the task.

This means that in the future, an application not only has to consider what pages and operation flows it offers users, but also how to define and expose its own capabilities so that an Agent can understand them, call them, and get back a reliable result. So **what AIOS brings is a shift in the weight carried by the interaction entry, and also a shift in how application software is designed and implemented.**

Taking that trip task as the entry point: **how do we think about and assemble this service today?** Starting from a single sentence of voice input, an AIOS that can actually get things done needs at least these capabilities:

- **Multimodal perception:** understanding voice, vision, touch, and vehicle state.
- **Intent and context:** judging what the user actually wants, not just recognizing the literal command.
- **Memory:** retaining reasonable user preferences and past task information.
- **Task planning:** breaking a complex goal into executable steps.
- **Agent orchestration and tool calling:** dispatching different agents, calling vehicle, application, and third-party services.
- **Safety governance:** managing permissions, confirming critical operations, and handling exceptions.

![配图3_AIOS通用系统架构分层图](./图2.png)

Perception, understanding, memory, planning, execution — these are all functional-level divisions. But once you get into actual software engineering, **what is all of this, concretely?**

Every time I want to hear something more concrete, the speaker glosses over it because of the time limit. So I was left with a pile of questions: what service exactly is perception? Where does model inference run? How does an application expose capabilities to an Agent? How do permissions and safety management actually get implemented?

Learning as I wrote, and after going through a round of materials, I arrived at the understanding below. This is an engineering breakdown meant to make discussion easier; it does not mean every vendor uses exactly the same internal architecture.

From one utterance to one task execution:

1. **Perception layer** — for clarity, I'll unfold the voice pipeline on its own first, then discuss the other input sources and multimodal fusion.  
The system has to process the raw audio captured by the microphone array into recognized text carrying timing information, and complete wake-up and voice segmentation. That process usually includes front-end signal processing, low-power wake-word detection, voice activity detection and endpoint detection, and streaming speech recognition. The recognition result is not just text; it may also include timestamps, segmentation information, and so on.  
Then the system aggregates that information with context such as vehicle state and the current session, and hands it to the Agent Runtime.
    ![image](./图3.png)
2. **Multimodal input** — cockpit input is not voice alone. Cameras, vehicle signals, touch, and physical buttons can all be input sources, and each has to be processed in a different way.  
For example, images can go through a VLM and be turned into visual features or structured descriptions; vehicle signals can be subscribed on demand and formed into a state snapshot at a given moment; touch and buttons can be converted into UI events.  
Finally, the ASR text is combined with all of this, time-aligned and fused, to form a unified input handed to the Agent Runtime.
    ![image](./图4.png)
3. **Context and memory** — at this layer the system has to maintain the current session and task state, retrieve long-term memory as needed, and finally assemble the model input.  
For example, a Session Store can keep multi-turn conversations, the current task, and intermediate results; a Memory Store can keep, in structured form, preference information the user has explicitly authorized or that conforms to policy. Content suited to semantic retrieval can go further into a vector store, but not every memory needs to be vectorized.  
The Context Builder is responsible for filtering, ranking, and trimming the context according to relevance and token budget, so the prompt doesn't grow without bound. Here you also need to carefully distinguish long-term preferences from real-time state, and define clearly which area each kind of data lives in.  
This layer ultimately produces the Prompt / Context the model needs.
    ![image](./图5.png)
4. Moving on to the **model inference layer**: here the context has to be turned into structured decision suggestions — usually a tool name plus parameters, or a natural-language reply. On the vehicle side, a small language model may be used to handle high-frequency commands, while in the cloud a large language model takes on complex planning and long context.
    ![image](./图6.png)
5. Only from here does the system really organize concrete behavior.  
At the **Agent orchestration layer**, the model's suggestions become an executable task sequence. Concretely, a **Task Planner** first decomposes the multi-step goal and decides what runs serially and what runs in parallel. Then a **Task State Machine** handles state management per task, resuming from a checkpoint, and similar scheduling. Concrete tasks may call tools while executing, and the permission check is embedded right before the **Tool Executor**.  
So the Agent orchestration layer faces upward toward model decisions, connects downward through the tool-calling interface to vehicle services, application services, and external systems, and relies on the Policy Engine for permission and risk checks.
    ![image](./图7.png)
6. Below that is the **tool integration layer**: the vehicle's and applications' existing business capabilities need to be wrapped so that an Agent can discover and call them. There can be multiple MCP Servers here — for example an ADAS MCP Server, a Cockpit MCP Server, a TCU MCP Server, and so on.  
MCP gives agents a relatively uniform interface for tool discovery and invocation, but it does not replace the existing SOA service system underneath. Inside an MCP Server you can perfectly well keep calling existing business services and connect down to the underlying system through the original communication mechanisms.  
In other words, MCP handles the interaction at the tool discovery and invocation protocol level; it does not automatically solve tool permissions, vehicle control safety, transaction consistency, or business reliability.
    ![image](./图8.png)
7. Further down are the business services and underlying software systems that carry the actual vehicle functions. They can still use the existing SOA services, in-vehicle communication protocols, and ECU control system. Introducing AIOS does not mean all of these lower-layer capabilities have to be reimplemented.
8. As for **safety governance**, the Policy Engine was already mentioned at the Agent orchestration layer. In fact, safety governance should not happen only before a tool call — it runs through the whole process of task planning, tool selection, call execution, and result feedback.  
For example, the system can first validate tool parameters against a Schema, then check whether the current Agent holds the corresponding permission and whether the vehicle state satisfies the preconditions for the call, and grade the operation by risk. Low-risk queries can execute directly; operations that touch user rights or produce external side effects can require user confirmation; high-risk vehicle control operations, or ones an Agent is not allowed to initiate, should be refused, or handed over to a verified deterministic control path.

Stringing the above together gives a system chain that runs from multimodal input, context construction, and model inference through to task orchestration, tool calling, and safety governance:

![image](./图9.png)

With the above in place, the key parts of AIOS start to have some shape and feel. From the perspective of application software architecture, AIOS can be understood as: introducing agent-oriented understanding, planning, scheduling, and governance capabilities on top of the existing cockpit software system.

So quite a few **domestic** vendors are working on **AIOS** right now — is each of them doing something a bit different? Below is a summary based on public information. The advertised feature scope, maturity in the field, and underlying implementation are not identical across vendors, and you can't infer from this that they share the same internal architecture.

1. **GAC ADiGO Intelligence**:  
Offers services such as exit safety reminders, left-behind item reminders, route planning combined with user preferences, restaurant queue ticketing, and parking reservations. Its public description emphasizes the combination of multimodal perception, user memory, and emotional expression, and links the cockpit's sound, light, and screens to the user's state, showing how much weight it puts on "proactive perception." But when a proactive service appears, and in what form, is not just a model question — it's an interaction design question.
2. **IM Motors IM AIOS**:  
In cooperation with Banma and the Alibaba ecosystem, it emphasizes connecting more external services, such as AI food ordering. Users can order food by voice in the car, with payment and delivery timing worked into the itinerary. This points toward cross-application collaboration. The challenge is whether it can flexibly compose the capabilities of different applications and keep delivering value in more real-world scenarios.
3. **ThunderSoft Dishui AIOS**:  
Positions itself more distinctly as a system base and platform architecture, emphasizing the foundational modules and system capabilities needed to support complex AI business.
4. **XPeng Tianji AIOS 6.0**:  
Its public description covers all-weather proactive service, free-form conversation across all scenarios, SR scene modes, and lane-level navigation. Judging by product shape, it is also evolving toward proactive service and multi-scenario interaction.
5. **Foryou** showed an **on-device and cloud hybrid solution** based on AIBOX and AAOP: the device side handles high-frequency and privacy-sensitive tasks, the cloud side takes on complex inference, and the attempt is to extend AI capability without a large-scale refactor of the existing cockpit architecture.

Overall, **proactive service, intelligent conversation, and external ecosystem linkage** are the keywords that stand out most clearly in AIOS product evolution right now.

Having read this far, I don't think HMI's value is in any immediate danger. People's habits of operation and expression won't change overnight just because an Agent arrives; in many scenarios touch is still more direct and more precise than voice, and it makes it easier for users to confirm the current state. More importantly, users have not yet built sufficient trust in a system that can autonomously call services and execute tasks across applications, so they still need to see through the interface what the system is doing, what it is about to do, and what it eventually got done.

Still, AIOS will inevitably push HMI further along, from a "**feature entry interface**" to a "**control interface where people and Agents collaborate to complete tasks**". So what directions are worth serious consideration in application development?

1. **Visual expression of the AI's working state**

In the course of pursuing a complex task around a goal, there needs to be an area that shows the AI's working process, and through that visual expression the user understands the AI's current sub-goal and state. It might be a fixed card or a card implemented with A2UI, or a dynamic island, or some concretized entity in 3D space.

For example, once an Agent receives a goal like "take the family hiking on Saturday," the HMI should organize its information around that task. The interface can present:

- Goal and constraints: where on Saturday, how many people, what departure time they'd like, whether to avoid highways.
- Known information and items to confirm: vehicle range and departure point are known; the lunch budget, or whether a reservation is needed, is not yet clear.
- Execution progress: route planned, charging stations checked, restaurant query in progress, calendar reminder awaiting confirmation.
- Key results: recommended route, estimated arrival time, en-route charging options, restaurant candidates.
- Follow-up actions: change departure time, swap the restaurant, adjust the route, or cancel the whole plan.

This kind of interface doesn't have to cram everything into one fixed page. It can dynamically compose maps, cards, lists, vehicle state, and confirmation controls according to the task state. The key is to keep the user aware at all times: what the system is helping me accomplish, which step it has reached, and how I can still adjust it.

![image](./图10.png)

2. **Visual expression of proactive service**

Proactive service is easily understood as the system pushing information more aggressively, but pushing more is not the same as being smarter.  
So proactive service needs not only a model judging "should I remind the user," but also a set of interaction designs that expresses that proactive reminder.  
This is probably worth taking one step further than simply adding a proactive recommendation card — maybe an Agent persona "bubbling up" on the interface, maybe a special effect in the virtual 3D space. And for different vehicle-usage scenarios, the way a proactive service reminds you needs to differ as well.

![image](./图11.png)

3. **Opening up application business capabilities**

Going back from the tool integration layer to the application itself — this is, I think, where the change in how applications are developed is most direct.

In the past, an application organized its capabilities mainly around pages, controls, and user operations; facing an Agent, part of the business capabilities also need to be abstracted into interfaces with clear semantics that can be called independently.

Take **effect capability** as an example: when the user asks for it, or the agent determines it is necessary, specific targets in the SR view can get data annotation, contour highlighting, or a risk warning. It emits data like this:

```
{
  "tool": "show_sr_object",
  "parameters": {
    "object_id": "pedestrian_023",
    "highlight": true,
    "display_mode": "spatial_outline"
  }
}
```

![image_794999400714518](./图12.png)

Take **virtual camera viewpoint capability** as another example: the user wants to check tire pressure, and the Agent determines that the front-left tire pressure is low. The Agent can call a 3D HMI capability and send the following:

```
{
  "tool": "visualize_vehicle_status",
  "parameters": {
    "view": "tire_pressure",
    "focus_component": "front_left_tire",
    "show_values": true,
    "highlight_abnormal": true
  }
}
```

The expected result:

1. Switch the 3D car model to a viewpoint suited to inspecting the tires.
2. Highlight the front-left wheel.
3. Show the tire pressure value near the tire.
4. Express the abnormal state through color or another kind of visual encoding.

![image_060088380633238](./图13.png)

But this doesn't mean every UI button should become an MCP Tool. Something with no independent business value that merely switches a page or a visual state doesn't need one; something that is reused across multiple Agent scenarios and can be abstracted at the service layer doesn't need to be exposed by the application layer either.

We need to re-examine which of our own capabilities are worth being orchestrated from outside, where the boundaries of those capabilities lie, and how to guarantee a reliable result once they are called.

**Finally**

AIOS may bring a real change in how software capabilities are organized, rather than simply putting a large model into the cockpit.

In this change, HMI's responsibility expands from showing feature entries to presenting tasks, explaining state, offering choices, requesting confirmation, and letting the user correct or take over the Agent at any moment.

For application development teams, the HMI in the future cockpit can't just let users see what the system can do — it has to let users understand the Agent, trust the Agent, and appreciate the Agent.
