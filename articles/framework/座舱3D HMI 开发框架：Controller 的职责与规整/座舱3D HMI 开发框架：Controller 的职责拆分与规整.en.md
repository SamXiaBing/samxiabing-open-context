---
title: "Cockpit 3D HMI Development Framework: Splitting and Tidying Controller Responsibilities"
date: 2026-09-29
series: framework
no: 
status: published
visibility: public
wechat_url: ""
lang: en
---

> Model and Command have both been introduced, but Controller has not had a post of its own. Looking at the project, there are a great many controller-related classes — over a hundred files implement `IController`. Controllers are the most widely used part, and yet the hardest to write well.

The day/night switch controller, the charging UI controller, the button and progress-bar controllers on the seat, the motion controller for the AI digital human, the SR parking controller, the map renderer — all of these are controllers. Some inherit the `IController` interface, some do not. So you could say that in the current framework, controllers are managed rather loosely.

# Interface definition

The definition of `IController` covers very little:

```csharp
public interface IController :
    ICanSendCommand,    // can send commands
    ICanGetModel,       // can read Models
    ICanRegisterEvent,  // can receive events
    ICanSendQuery       // can send queries
{
}
```

As you can see, there is no ownership declaration here (`IBelongToArchitecture`), while the Model, Command, and Query interfaces all have one. There is also no abstract class provided for controllers. The framework is almost unaware that controllers exist.

`IController` is just a bundle of four capability interfaces, and at the C# level you can absolutely implement one or two of them on their own as needed. A read-only class only has to implement `ICanGetModel` and can still use the `GetModel` extension method. Implementing the full `IController` is a convenience shortcut on the business side, not a hard requirement from the framework.

# Why there is no central class

In the usual reading of MVC, the Controller is the central class: it collects input, mutates data, and drives the view. That approach is definitely too heavy — it turns into a fragile thousand-line god class where every change is painful. And if each module maintains its own central Controller to spread the load, I think that is just a case of "fifty steps mocking a hundred." On top of that, a central class needs lifetime management — registration, initialization, destruction, dependency injection — each of which becomes a burden on both the framework and the business side.

So this design is deliberate. The goal is a relaxed environment for business development, with only a light constraint at the interface level.

# How it is implemented

Taking the day/night switch as an example:

```csharp
public class DayNightSwitch : MonoBehaviour, IController
{
    void OnEnable()
    {
        App.Event.Register(DayNightChangedEventArgs.EventId, OnDayNightChanged);
    }

    void OnDisable()
    {
        App.Event.UnRegister(DayNightChangedEventArgs.EventId, OnDayNightChanged);
    }

    private void OnDayNightChanged(object sender, DayNightChangedEventArgs e)
    {
        // Receives the switch event and refreshes its own display
    }

    public void OnSwitchClicked()
    {
        this.SendCommand(new SwitchDayNightCommand());   // State changes are delegated to a command
    }
}
```

This component runs in four stages, which shows the typical controller role:

*[Figures omitted; see the original WeChat article]*

# Controller categories

**Category 1: UI state control**

The largest group. Things like the day/night toggle, the progress and voltage readouts on the charging screen, vehicle control buttons, and the buttons and progress bars for seat adjustment. These control the visibility, color, and appearance of UI elements, refreshing as the data changes.

**Category 2: Body part control**

The animation and presentation of parts on the car model — doors, hood, lights, wheels, seats — and the charging gun and charging VFX also belong here. The objects being controlled are physical parts in the 3D scene.

**Category 3: Scene and environment control**

Skybox, reflection, post-processing, fog, light settings. These control global presentation parameters of the scene rather than any single object.

**Category 4: Channels and debugging**

The UDP unicast channel, the debug panel. Small in number, closer to basic tooling than to business logic.

**Category 5: State flow (deprecated)**

Earlier on, a place was reserved for the state machine among the controllers, and the FSM state classes used to implement `IController`, sending and receiving commands when a state was entered, held, or switched. But later I felt the state machine should converge on its own dedicated set of control classes rather than be made messier by `IController`, so it was deprecated.

# Difference from a plain MonoBehaviour

You can also skip `IController` and just write an ordinary `MonoBehaviour`. The difference comes down to two points:

- First, the capability entry points. Once implemented, the four sets of extension methods — `this.SendCommand`, `this.GetModel`, `this.RegisterEvent`, `this.SendQuery` — are directly available. Without it, you have to go through the global entry points `App.Event` and `App.MVC`.
- Second, semantic recognizability. Implementing the interface declares in code that this component participates in business orchestration, whereas with a plain MonoBehaviour you cannot tell whether it is a purely visual component or one carrying business logic.

`IController` does not change how a component runs. What it changes is which framework entry points it can call, and how recognizable it is within the codebase.

# Ideas for tightening it up

If we want to rein it in a little so it does not get completely out of hand, is there something we can do?

First, directory and naming conventions: file the `IController` implementation classes under each module's directory. Some modules already do this.

Second, paired checking of event subscriptions: subscribe and unsubscribe should appear in pairs, in `OnEnable` and `OnDisable`. This is just a rule, and you could also write an Editor validation script to scan for it. The point is to make controllers tidier.

Third, if some duplicated controllers appear, an `AbstractController` base class can be extracted. That depends on the specific business case.

These are the actions I can think of right now that might be worth taking.

# Closing thoughts

With this post, MVC is done. Next up I plan to write about the design around Service classes — looking at the resource module, UI, and entity classes.
