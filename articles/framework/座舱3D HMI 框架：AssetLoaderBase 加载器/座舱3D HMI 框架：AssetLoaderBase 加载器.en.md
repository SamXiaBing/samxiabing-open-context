---
title: "Cockpit 3D HMI Framework: The AssetLoaderBase Loader"
date: 2026-10-23
series: framework
no: 
status: published
visibility: public
wechat_url: ""
lang: en
---

> Last time I mentioned a few classes I hadn't explained yet. This article covers `AssetLoaderBase`, the base loader class of the resource module — and how that module models a loader so it can carry resources.

Business code gets a loader from `ResourceManager`, and the loader goes off and does the loading itself. The loader is the most basic role in the resource module. It has no real business logic; in essence it's a container for an object. It holds the asset path, the load result, the load state, the count, the timing, and so on.

*[Figures omitted; see the original WeChat article]*

# Design Requirements

The resource module needs an asset loading base class, mainly because of the following requirements:


| What the module needs | How the loader is designed |
| ------- | ----------------------------------- |
| Carrying a request | `Uri` and `Result` — the request itself becomes a concrete object |
| A way to release resources | `Dispose`, warning if the count is not 0 |
| Resource reuse | `IsReadyForDisposal` and the `Resurrect` method |
| Sync and async support | A `Mode` switch with two implementations |
| The loading process | Error grading, timed logging |


Getting the state of each request, plus the ability to count loads, attach callbacks, delay release and return a loader object — that's what produced the design above, giving every request an entity that can be recorded, timed and used.

> To avoid thrashing, a returned resource cannot be released immediately, so a loader whose count has hit zero first goes into a pending-cleanup queue; if it gets taken again within the window, it can still be resurrected.

# Properties

They split into the ones business code can see and the ones used for internal management.


| Visible to business code | Meaning |
| ----------- | -------------------------- |
| `Result` | The load result; take it out and that's the asset |
| `Error` | Error info; null means nothing went wrong |
| `IsOk` | Whether the load succeeded, equivalent to `Error == null` |
| `IsDone` | Whether the load has completed |
| `IsStarted` | Whether the load has been started |
| `Mode` | Sync or async |
| `Uri` | The asset locator; one loader maps to one path |



| Internal management | Meaning |
| -------------------- | -------------------- |
| `RefCount` | Reference count; the pool increments and decrements it. |
| `IsReadyForDisposal` | Count is zero and it hasn't been resurrected; the pool uses this to decide whether it can be cleaned up |
| `IsDisposed` | Whether it has been disposed |
| `IsSlightlyError` | Whether the error is at the minor level, which decides the log level |


# Methods

## Start

```csharp
public void Start()
{
    _watcher.Restart();          // start the timer
    _isResurrected = false;      // clear the resurrected flag
    if (IsDone)
    {
        PerformCallbacks();      // already done before, replay the callbacks
        return;
    }
    if (IsStarted)
        return;                  // already loading, ignore the duplicate start
    IsStarted = true;

    if (Mode == LoadAssetMode.Sync)
        SyncLoad();
    else if (Mode == LoadAssetMode.Async)
        AsyncLoad();
}
```

The point of this first function is to start the timer, check where the load stands, and drive the matching load method.

## Callbacks

Callbacks live in a delegate list; they run one by one and the list is cleared afterwards, and they can be revoked partway through.

```csharp
// delegate definitions, one generic and one non-generic
public delegate void AssetLoaderCallback<in T>(T loader) where T : AssetLoaderBase;
public delegate void AssetLoaderCallback(AssetLoaderBase loader);

// the list in the base class, storing the Delegate base type
private readonly List<Delegate> _mFinishCallbacks = new List<Delegate>();

private void PerformCallbacks()
{
    foreach (var callback in _mFinishCallbacks)
        callback.DynamicInvoke(this);   // dynamic invoke, with the loader itself as the argument
    _mFinishCallbacks.Clear();
}
```

> `in T` is contravariant, so a base-class delegate can stand in for a derived-class delegate — which is why what goes into `_mFinishCallbacks` is the base form. `DynamicInvoke` matches the argument at execution time, so business callers just write their own type.

## Pool

`CreateFromPool`, `GetFromPool` and `ReturnToPool` are responsible for writing the path, incrementing and decrementing the reference count, and firing `OnGet` and `OnPut`.

```csharp
// called after the pool constructs a new loader by reflection; writes the path and starts the count at one
internal void CreateFromPool(string uri)
{
    _uri = uri;
    RefCount++;
}

// called when the pool hits the cache; bumps the count and runs the get hook
public void GetFromPool()
{
    RefCount++;
    OnGet();
}

// called when the pool receives a return; drops the count and runs the put hook
public void ReturnToPool()
{
    RefCount--;
    OnPut();
}
```

## Disposal

```csharp
public void Dispose(bool force = false)
{
    if (IsDisposed)
        return;

    if (RefCount > 0 && !force)
        _log.Warning($"Disposing a loader whose ref count is not 0 ref={RefCount} uri={Uri}");

    _mFinishCallbacks.Clear();
    Disposing?.Invoke(this);
    OnDispose();

    IsDisposed = true;
}
```

`OnDispose` is a virtual method; subclasses add the release of the underlying resource there. When a loader is disposed it doesn't release the underlying resource itself — it hands that job over to the load implementation.

# Business Sequence

*[Figures omitted; see the original WeChat article]*

# Business Usage

Get a loader, pick a mode, attach a callback, start it.

```csharp
var loader = App.Resource.Get<AssetLoader<GameObject>>(assetPath);
loader.SetMode(LoadAssetMode.Sync).OnFinish(l =>
{
    Instantiate((GameObject)l.Result);
}).Start();
```

# Closing

Next time we'll look at the loader pool.
