---
title: "Cockpit 3D HMI Framework: Model Data Registration and the Query Mechanism"
date: 2026-09-23
series: framework
no: 
status: published
visibility: public
wechat_url: ""
lang: en
---

> On the MVC front, I already finished the piece on Command. This post goes back to the core of everything "M": Model (storing data) and Query (reading data). Once these two are covered, the MVC concept is more or less complete.

In this framework, a Model is **where business data lives**. Day/night mode, the state of each body part, open/close percentages, the vehicle model code, dynamic perception objects — all of it sits in its own Model class. Instances of these data classes are often read from several places at once, and when the data changes, the relevant UI has to be notified. If that data gets scattered across scripts, it spins out of control as time passes and the project grows.

The point of the Model interface is to give all these data-related objects a **single, unified home**, so that registration, reads, and change notifications all follow rules instead of convention.

---

# Interface design

The `IModel` interface:

```csharp
public interface IModel :
    IBelongToArchitecture,   // (1) knows which MVC module it belongs to
    ICanGetModel,            // (2) can read data from other Models
    ICanSendEvent,           // (3) can send events (tell others the data changed)
    ICanRegisterEvent,       // (4) can receive events (listen for other data changes)
    IDisposable              // (5) has a lifetime and can be disposed
{
    void Init();             // called once when registered into the module
}
```

**(1) Belonging**: a Model needs to know which MVC module it belongs to. The framework allows several MVC groups, and only by knowing its group can it find the other components inside that group.

**(2) Can read other Models**: for example, the vehicle-control Model may need to read day/night mode from the application Model. That is allowed.

**(3) Can send events**: when data inside a Model changes, the outside world has to be told. Sending an event is how we notify.

**(4) Can receive events**: if a Model cares about another Model's data changing, it can subscribe.

**(5) Has a lifetime**: `Init()` is called on initialization, `Dispose()` on destruction.

## Compared with Command

The `ICommand` interface is deliberately not given `ICanRegisterEvent` (receiving events). A Command cannot receive events; a Model can. I think this is because, by design, a Command is a **short-lived object** — it goes back to the reference pool as soon as it finishes executing. A Model, by contrast, is a relatively **long-lived object**: registered at application start, released only at application shutdown. It has both the lifetime and the need to subscribe to changes in other data.

---

# Registering a Model

Models are designed to be **registered** into an MVC module — mandatory. That registration is handled by the module's internal `Container`. The Container is essentially a dictionary where the key is the Model's type and the value is the Model instance.

```csharp
public class Container : IDisposable
{
    // A table registered by type: key is the type, value is the Model instance
    private Dictionary<object, IModel> _map = new Dictionary<object, IModel>();

    // Register a Model
    public void Register(object key, IModel item)
    {
        // Only the first registration of a given type counts; later ones are ignored
        if (_map.ContainsKey(key))
            return;

        item.Init();            // Initialize first (attach Context, subscribe to events, etc.)
        _map.Add(key, item);    // Then put it into the table
    }

    // Unregister a Model
    public void UnRegister(object key)
    {
        if (_map.TryGetValue(key, out IModel value))
        {
            value.Dispose();    // On unregister, release resources and unsubscribe
            _map.Remove(key);   // Remove from the table
        }
    }

    // Look up a Model by type
    public IModel Get(object key)
    {
        return _map.GetValueOrDefault(key, null);
    }
}
```

- One registration per type: one type maps to one instance.
- Init before registering: call `Init()` first so the Model can set itself up (attach Context, subscribe to events), and only add it to the table once initialization is done.
- Unregistering goes through Dispose. When the Container itself is disposed, it walks the table and calls `Dispose()` on every Model. Inside `Dispose`, the Model unsubscribes from events and clears its data.

This "Container" design is essentially an IoC container. Its purpose: **hold objects, manage their lifetimes, and provide lookup.**

---

# The business side and Models

The framework provides an `AbstractModel` base class that implements the outward-facing interface and the hooks you need to override:

```csharp
public abstract class AbstractModel : IModel, IContextAttachable
{
    // Holds the framework context; through it you can reach other modules
    public Context Context { get; private set; }

    // Called by the framework at registration time to attach the Context
    public void AttachContext(Context context)
    {
        Context = context;
    }

    // Explicitly implements IModel.Init and forwards to the protected OnInit
    void IModel.Init()
    {
        OnInit();
    }

    // Business subclasses override this to write initialization logic
    protected virtual void OnInit() { }

    // Called on release; forwards to OnDispose
    public void Dispose()
    {
        Context = null;
        OnDispose();
    }

    // Business subclasses override this to write cleanup logic
    protected virtual void OnDispose() { }
}
```

A business subclass only has to fill in two methods: `OnInit()` and `OnDispose()`.

Here is one of the application's data classes:

```csharp
public class ApplicationModel : AbstractModel
{
    // Reactive field: day/night mode
    // BindableProperty is the framework's reactive data primitive
    public BindableProperty<DayNightMode> DayNightMode =
        new BindableProperty<DayNightMode>() { Value = DayNightMode.Day };

    // Ordinary field: vehicle model information
    private VehicleInfo _vehicleInfo;

    // Expose a setter; the outside world changes the data through this method
    public void SetVehicleInfo(VehicleInfo info)
    {
        _vehicleInfo = info;    // Update the data

        // Send an event afterwards to notify everyone who cares
        App.Event.Send(this, StartGameEventArgs.Create(packageName));
    }
}
```

In actual delivery we **split Models by business module**: one for vehicle control, one for climate, one for seats, and so on — each manages its own data.

---

# Reading data with Query

Given that `GetModel` already lets you grab a Model's data directly — and it is that convenient — why do we still need Query?

```csharp
public TResult SendQuery<TResult>(IQuery<TResult> query)
{
    TResult result = query.Do();  // Execute the query
    ReferencePool.Release(query); // Return it to the reference pool
    return result;                // Return the result
}
```

Structurally it is the same as Command: execute, then release. The difference is that `Do()` on a Query has a return value, while a Command's does not. Also, a Query's capability set does not include state-changing abilities such as sending events or sending commands. It can only read Models.

So I read the Query design as the mirror image of Command: if a Command is a "write"-like action, then a Query is a read. Whether you actually use Query is a business decision, but the framework makes both paths available.

---

# The MVC chain

Stringing Command, Model, and View together — using the communication scenario, where the server pushes down vehicle model information and the application starts up after receiving it.

*[Figures omitted; see the original WeChat article]*

Data lives in Models; Models are registered into the MVC module, and the registering party owns their lifetime. Actions that change data are encapsulated as command objects, with an explicit execution entry point, timing statistics, and a reference-pool return mechanism. Data changes are propagated through events; the UI subscribes on its own and refreshes itself, staying decoupled from the command layer.

---

# Closing thoughts

Writing this, I still feel Controller deserves an article of its own. I have long thought of Controller as just a combination of different interfaces — sending commands, getting data, registering events, and so on. On top of that, it usually is not managed uniformly by the container inside the framework, which makes it look a bit messy. But if I skip it, MVC ends up looking like it is missing a piece.
