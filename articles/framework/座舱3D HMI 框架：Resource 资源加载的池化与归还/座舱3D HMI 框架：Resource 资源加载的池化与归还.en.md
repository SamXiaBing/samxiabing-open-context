---
title: "Cockpit 3D HMI Framework: Pooling and Returning in Resource Loading"
date: 2026-10-13
series: framework
no: 
status: published
visibility: public
wechat_url: ""
lang: en
---

> The resource module isn't much code -- a few hundred lines on the framework side -- but it's the hardest part of the whole framework to explain in one go. The difficulty is that it has many requirements and they constrain each other. So this post takes a different order: first lay out the questions the module has to answer, then look at what answers exist for each, which one was actually chosen and why, and finally get down to the concrete interfaces and methods.

---

# Questions a Resource Module Has to Answer

Let me list the requirements first. The following eight each correspond to a constraint that genuinely exists in the project.

**Where resources come from.** The engine offers more than one loading path -- the Resources folder, AssetBundles, Addressables -- each with its own fit. The same project may use different approaches at different stages, and different vehicle models in the same project may keep their resources in different directories.

**What one request looks like.** The business side says it wants this resource, and what does the framework hand back? The resource object directly, or something that represents this request? That choice determines almost every capability downstream.

**How many times the same resource loads when several places need it at once.** A UI screen is loading it, the car model is loading it, and it's the same material. If each loads its own, the same resource sits in memory several times over.

**Who releases a resource when it's no longer needed.** The framework has no way to judge when the business side is done with a resource; only the business side can decide that. So what does the framework need to provide to support it?

**What if something is needed again right after release.** A screen closes and reopens; a scene is switched away from and switched back. If release happens immediately, the second use has to load from scratch.

**Sync or async.** A config file is small and can be read to completion, so synchronous is fine. Screens and scenes run to several megabytes and must be async so they don't tie up the main thread.

**Are scenes just ordinary resources.** A scene has three states -- load, activate, unload -- plus two parameters, load mode and priority. That's a fair distance from an ordinary resource.

**How is the load observed, and what happens on failure.** Slow loads need to be accounted for, missing resources need a fallback, and you can't just show a blank screen.

Those eight are the design inputs. Below, the common approach at each step and the choice this project made.

# The Trade-offs at Each Step

Here's the summary table first, with the explanation following item by item.

| Question | Common approach | Choice in this project |
|------|---------|-------------|
| Loading source integration | Business code calls the engine API directly, or wraps it in a static utility class | Interface injection; the loading implementation is attached through `SetLoadHelper` |
| Shape of one request | Return the resource object directly, or return an engine handle | Return a loader object, with the resource in its `Result` |
| Duplicate requests | Each request loads on its own, or hand-rolled caching | Pool caches by type and path; one loader per path per type |
| Release responsibility | Framework reclaims automatically, or business destroys on its own | Business returns manually; the framework handles the cleanup that follows |
| Release versus reuse | Returning means releasing, or never releasing | Returning enters a pending-cleanup queue, cleaned after ten seconds; it can be revived inside that window |
| Sync and async | Two separate APIs, written twice | One mode switch; sync and async are two implementations of the same flow |
| Scene resources | Treat as an ordinary resource | A dedicated subclass with the scene-specific parameters |
| Observation and fallback | Log only, or throw on load failure | Timed logging, error severities, and a fallback path chain on failure |

**Loading implementation by injection.** If business code calls the engine API directly, then the moment the loading approach changes, every call site in the project changes. Injection means folding the loading action into an interface: the framework acknowledges the interface and nothing else. We swapped the loading approach once in this project, and not a single line of business code changed -- only the injected class. This is the most valuable boundary in the module.

**One request as an object.** This is the fulcrum of the whole design. Return a resource object and the framework has no access to the state of that request: nothing to count, nothing to attach callbacks to, nothing to release later. Return a loader object and the request now has a body -- it can keep accounts, keep time, queue, and be reused. Exactly the same motivation as Command turning an action into an object: a request is also something that can be managed.

**Only one loader per path.** The pool buckets internally by loader type, and keys by path within a bucket. The second request for the same path gets the same loader with the reference count incremented. That solves two problems at once: the same resource isn't loaded twice, and multiple consumers share one reference.

**Release belongs to the business; the framework handles cleanup.** The framework can't tell when the business is done, so returning is initiated by the business with a single `Put`. What the framework can do is catch everything after the return: recording the return time, judging whether the reference count has hit zero, and performing the actual release all happen inside the framework. Responsibilities are clearly split -- the framework doesn't overstep, and the business doesn't worry about the low level.

**Release delayed by ten seconds, revivable inside the window.** This one exists specifically to absorb thrash. If returning released immediately, a screen that closes and reopens would reload from scratch. The project's approach is to put the return into a pending-cleanup queue first, and let the ten-second periodic cleanup do the real release. Request the same path again inside the window and the loader is pulled out of the queue and reactivated -- not a single load has to run again.

**Sync and async behind a mode switch.** The loader has a mode property; sync and async are two implementations of one flow. Subclasses each implement one abstract method, and the rest of the flow is shared, so callbacks, timing, and error handling are written once.

**Scenes get a dedicated subclass.** The parameters a scene adds (load mode, activate after load, priority) don't belong in a general-purpose loader, so the project gives it its own subclass, with its own defaults and post-use reset logic.

**Observation through timing and severity; fallback through alternate paths.** Every load has a duration recorded, so slow loads are accounted for in the log. Errors come in two grades: ordinary failures are recorded, severe ones are additionally printed. When a resource is missing, the fallback path chain is used, replacing the directory prefix one at a time and retrying. That chain is what absorbs the directory differences across vehicle models.

# Overall Design

Put on code, the answers to those eight questions become the five-layer structure below.

```mermaid
graph TB
    BIZ["Business components<br/>Paint UI Scene DigitalHuman"] --> RC["ResourceComponent<br/>Context component, injection site"]
    RC --> RM["ResourceManager<br/>framework module, priority 0"]
    RM --> POOL["AssetLoaderPool<br/>singleton pool, ref counting and cleanup"]
    POOL --> L1["AssetLoader (generic loader)"]
    POOL --> L2["SceneLoader (scene loader)"]
    L1 --> HELP["IAssetLoadHelper<br/>loading implementation interface"]
    L2 --> HELP
    HELP --> IMPL["AssetLoadHelper<br/>Addressables implementation"]
    LIFE["AssetLoaderLifecycle<br/>attached to an object"] --> POOL
```

Division of labor, top to bottom. The business only knows `ResourceComponent`, a component accessor on the Context. The component forwards requests to the framework module `ResourceManager`. The module doesn't load anything itself; it takes a loader from the pool. The loader completes the actual load through the injected interface. The rightmost item, `AssetLoaderLifecycle`, is a side channel that ties loaders to an object's lifetime; more on that later.

Here's the full journey of one load. The business calls `Get`; the pool checks its cache, and on a hit it verifies whether the loader is in the pending-cleanup queue, pulls it out and revives it if so, and increments the reference count. On a miss it constructs a new one with a count of one. The business sets the mode, attaches callbacks, and starts it. The loader runs sync or async per the mode, gets the result from the injected loading implementation, fills it in, and fires the callbacks. When the business is done it calls `Put`, the reference count decrements, and at zero the loader enters the pending-cleanup queue. Ten seconds later the periodic cleanup releases it for real and removes it from the cache. If someone `Get`s the same path in the meantime, the revival flow runs again.

# Down to Interfaces and Methods

Let's go class by class.

## ResourceManager, an entry point that only hands off

| Member | Responsibility |
|------|------|
| `Get<T>(uri)` | Take a loader from the pool, create one if missing, and attach the loading implementation to it |
| `Put(loader)` | Return the loader to the pool, which decides when it is really released |
| `UnloadAll()` | Force-unload every loader; called when the framework shuts down |
| `CleanupAll()` | Immediately clean up loaders whose reference count has reached zero |
| `LoadFromStreamingAssets(path)` | Read bytes directly from StreamingAssets, for config-style text |
| `LoadFromPersistent(path)` | Read bytes directly from the persistent directory |
| `SetLoadHelper(helper)` | Inject the loading implementation, the single source of implementation for the whole module |
| `Priority` | Priority 0, an ordinary framework module |

This class is under a hundred and forty lines and every method hands off. It doesn't load, doesn't cache, doesn't count references -- it only guarantees the business has one single way in. If the loading implementation is missing it throws immediately, deliberately: better to expose it at startup than to discover halfway through a run that the injection was missed.

## AssetLoaderBase, the whole state of one request

The properties.

| Property | Meaning |
|------|------|
| `Uri` | Resource locator |
| `RefCount` | Reference count, incremented and decremented by the pool; going negative raises a warning |
| `Mode` | Load mode, sync or async |
| `Result` / `Error` / `IsDone` | Load result, error information, completion flag |
| `IsDisposed` | Whether it has been released |
| `IsReadyForDisposal` | Count is zero and it hasn't been revived, so it can be cleaned up |
| `IsSightlyError` | Whether the error is minor, which decides the log level |

The methods.

| Method | Responsibility |
|------|------|
| `Start()` | Begin loading, dispatching to the sync or async implementation by mode |
| `SyncLoad()` / `AsyncLoad()` | Abstract methods; subclasses do the real loading |
| `Finish(error, result)` | Fill in result and error, and fire all callbacks |
| `AddFinishCallback` / `RemoveFinishCallback` | Attach and remove completion callbacks |
| `Dispose(force)` | Release; warns if the reference count isn't zero, `force` is for forced scenarios |
| `Resurrect()` | Revive from the pending-cleanup state |
| `CreateFromPool` / `GetFromPool` / `ReturnToPool` | The three entry points the pool calls, handling count increments and decrements |

Two things in the base class deserve their own look. The first is `Stopwatch`: every load is timed automatically and the duration is written to the log on completion, so slow loads can be looked up. The second is error severity: `Finish`'s parameters distinguish ordinary errors from minor ones, and minor errors are only recorded rather than flagged red, keeping predictable missing resources from drowning the log.

## The Two Concrete Loaders

The generic loader's implementation is short -- one method per mode.

```csharp
public sealed class AssetLoader<T> : AssetLoaderBase
{
    protected override void SyncLoad()
    {
        T result = loadHelper.LoadAsset<T>(Uri);
        OnCompleted(result);
    }

    protected override async void AsyncLoad()
    {
        T result = await loadHelper.LoadAssetAsync<T>(Uri);
        OnCompleted(result);
    }

    protected override void OnDispose()
    {
        base.OnDispose();
        base.loadHelper.ReleaseAsset(Uri);   // releasing the underlying handle is left to the loading implementation
    }
}
```

That one line in `OnDispose` is the design point most worth remembering in this whole post. When the loader is released, it doesn't release the underlying resource itself; it hands the release action to the loading implementation. The reason is that the handle belongs to the implementation layer, and only the implementation layer knows how the handle retires. The loader keeps the request's books, the implementation layer keeps the handle's books, and neither crosses into the other.

Beyond the same two modes, the scene loader adds three chainable configuration methods -- `SetLoadSceneMode`, `SetActiveOnLoad`, `SetPriority` -- each with a default: single-scene load mode, activate after load, priority one hundred. It also adds a `Reset` that restores those three parameters on release, so reusing it for the next scene doesn't carry the previous scene's configuration.

## AssetLoaderPool, Three Sets of Books

The pool is the core of the design, keeping three sets of books internally. The first is a cache dictionary bucketed by loader type, keyed by path within a bucket. The second is the pending-cleanup queue, where loaders whose count has reached zero wait instead of being released at once. The third is periodic cleanup, which every ten seconds releases the queued loaders and removes them from the cache.

The key methods.

| Method | Responsibility |
|------|------|
| `Get<T>(uri)` | On a hit, revive and increment; on a miss, construct a new loader by reflection |
| `Put(loader)` | Decrement; at zero, enter the pending-cleanup queue; ignored outright when the application is quitting |
| `Cleanup()` | A single cleanup pass, taking from the queue and releasing; warns if it takes longer than a frame |
| `CleanupAll()` | Loop the cleanup, at most ten rounds, so a cleanup anomaly can't hang the app |
| `UnloadAll()` | Force-release everything, clearing both cache and queue |
| `CleanupInterval` | Automatic cleanup interval, ten seconds by default, adjustable |

Two details show the engineering experience behind this. Cleanup is spread across frames: a single pass exceeding sixteen milliseconds raises a warning, which says cleanup itself is being watched as a performance point. `CleanupAll` is capped at ten rounds so a loader that can't be released doesn't cause an infinite loop. Then there's the timing of `Resurrect`: revival can only happen out of the pending-cleanup queue, and a loader that has already been released won't come back, because it's no longer in the cache either.

## IAssetLoadHelper, the Contract for Loading Implementations

The interface has seven members in total, which is the full set of responsibilities a loading implementation takes on.

| Member | Responsibility |
|------|------|
| `LoadAsset<T>(uri)` | Load a resource synchronously |
| `LoadAssetAsync<T>(uri)` | Load a resource asynchronously |
| `ReleaseAsset(uri)` | Release the resource at a path |
| `LoadScene` / `LoadSceneAsync` | Load a scene, with mode, activation, and priority |
| `AddRedirector` / `RemoveRedirector` | Register and remove fallback paths |

The business project's implementation is the Addressables version, and care went into two places.

The first is handle caching. Handles that have been loaded are kept in a dictionary by path, so a second request for the same path reuses them instead of starting a new load. The pool's cache guards the loader layer; the handle cache guards the layer beneath it. Two lines of defense.

The second is the redirect chain. Before loading, it confirms the resource exists; if not, it retries backwards through the registered fallback directories, substituting the path's directory prefix and looking again. In the framework code this chain is commented out; the business side implemented it live, and it's what absorbs the directory differences across vehicle models.

## Two Supporting Players

`ResourceComponent` is the layer between business and framework. At startup it creates the loading implementation, calls `SetLoadHelper` to complete the injection, then forwards `Get`, `Put`, `CleanupAll`, `UnloadAll`, the two direct-read methods, and the two redirect methods one by one. The injection happens here, and the word Addressables doesn't appear anywhere in business code.

`AssetLoaderLifecycle` is a small component you attach to an object. It keeps a list of loaders internally and `Put`s them all back to the pool when the object is destroyed. Its existence solves one concrete scenario: resources a screen loads temporarily go away with the screen, and the business doesn't have to remember to add a `Put` at every destruction site. A companion extension method, `SetLifecycle`, binds a loader to this component, attaching one automatically if it can't be found.

# How Business Code Uses It

The standard usage is three steps.

```csharp
var loader = App.Resource.Get<AssetLoader<GameObject>>(assetPath);
loader.OnFinish(l =>
{
    var go = l.Result as GameObject;
    // got the resource, instantiate it
});
App.Resource.Put(loader);   // this business is done with it, return it
```

The real call sites in the project are scattered around: the paint skinning component gets an `AssetLoader<Material>` to swap materials, the digital human animation player gets an `AssetLoader<EvaAnimAsset>` for animation data, the scene entry point gets a `SceneLoader` to load a scene, and the car model manager gets an `AssetLoader<GameObject>` to load the car model resource. The type parameter determines the type of the result, and what you get is determined by the resource behind the path.

Three things to watch. First, a callback can arrive after `Put`; the safe pattern is to return only once you're certain it's no longer needed, or to do the instantiation inside the callback. Second, returning only gives the loader back to the pool -- the underlying resource is released by the cleanup ten seconds later, so if you need the memory back urgently, call `CleanupAll`. Third, loaders can be put in a mode: small config files can go synchronous, everything else should be async.

# Costs and Roads Not Taken

A few roads weren't taken, and they're worth spelling out.

The framework does not reclaim resources automatically. Automatic reclamation would require the framework to know who is using a resource and until when, and only the business has that information; forcing it would only produce wrong judgments. The cost is that manual `Put` can be missed, and the project backstops that with negative-reference-count warnings and release warnings.

The framework also does no resource dependency analysis. Dependencies like "loading A requires loading B first" are left to the underlying solution; Addressables has its own dependency management, and the framework doesn't rebuild it.

The ten-second cleanup window is on the long side for memory-constrained scenarios. It's an adjustable parameter and a known tuning point, not a defect. Async loading uses `async void`, so exceptions during the load can't be caught by the caller -- only the severity-graded logging covers them. That's the spot in this implementation to be most careful about.

# Wrapping Up

Look back at those eight questions. The loading source is isolated by injection, a request is made into an object, duplicate requests rely on two levels of caching, release responsibility goes to the business, thrash is absorbed by delay and revival, sync and async sit behind a mode switch, scenes get a dedicated subclass, and observation and fallback rest on timing and alternate paths. Eight questions, eight answers, and together they make up this few-hundred-line module.

Next up, as planned, the config trio: key-value pairs, the hierarchy tree, and the data table, and how the framework covers three shapes of data with three modules.

> Earlier in the series (links to be filled in after publication)
> [FrameworkLinkedList, a linked list with node pooling](replace-with-link) · [Reference pool](replace-with-link) · [Object pool](replace-with-link) · [BindableProperty and the start of data-driven design](replace-with-link) · [EventPool's event dispatch mechanism](replace-with-link) · [From the Fsm state machine to Procedure flow management](replace-with-link) · [Module abstraction, registration, and scheduling](replace-with-link) · [Entry design and startup flow of the application framework](replace-with-link) · [Putting MVC architecture into production](replace-with-link) · [The design and purpose of the Command mechanism](replace-with-link) · [Model data registration and the Query mechanism](replace-with-link) · [Splitting and tidying the responsibilities of the Controller](replace-with-link)
