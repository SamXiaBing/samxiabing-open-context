---
title: "Cockpit 3D HMI Framework: Caching and Release in AssetLoaderPool"
date: 2026-10-27
series: framework
no: 
status: published
visibility: public
wechat_url: ""
lang: en
---

> The previous post in this series said that once the loader base class `AssetLoaderBase` was covered, the asset loader pool `AssetLoaderPool` would come next. What's worth watching is how it manages this cache: the shape of the data, object reuse, and release.

For an asset loader pool, the requirements are:

- The same asset is loaded only once.
- Multiple consumers share it.
- A returned loader isn't released right away.
- Release timing is centralized.
- Everything is cleaned up on shutdown.

So in design, the pool class caches separately by loader type, and each type keeps its own dictionary keyed by asset path. When something needs an asset, it should go through the cache; on a hit, the pool needs reference counting. Once the count reaches zero, the loader goes into the cleanup set and is cleaned up on a timer.

# Shape

The asset loader pool is a singleton, initialized when the framework starts. All its public methods are static: business code never holds an instance of the pool, it just calls through the type.

```csharp
[MonoSingletonPath("[AppRunner]/AssetLoaderPool")]
public class AssetLoaderPool : MonoSingleton<AssetLoaderPool>
{
    private static bool s_IsInitialized;

    [RuntimeInitializeOnLoadMethod]
    public static void Initialize()
    {
        if (s_IsInitialized)
            return;
        var temp = AssetLoaderPool.Instance;   // create the singleton instance
        s_IsInitialized = true;
    }

    private void Update()
    {
        // timed cleanup: run a round once the interval has passed
        if (s_LastCleanupTime < 0 || Time.time - s_LastCleanupTime >= CleanupInterval)
        {
            Cleanup();
            s_LastCleanupTime = Time.time;
        }
    }
}
```

`MonoSingletonPath` decides which node it hangs under; `Initialize` carries the runtime initialization attribute, so it runs the moment the framework starts, and `s_IsInitialized` prevents a second build. Reading `Instance` is what creates the singleton — the creation logic lives in the `MonoSingleton` base class.

# Three Pieces of Data

The internal data structures:

```csharp
// 1. the cache table, split by type
private static readonly Dictionary<Type, AssetLoaderCache> s_LoaderCache
    = new Dictionary<Type, AssetLoaderCache>();

private class AssetLoaderCache : Dictionary<string, AssetLoaderBase>
{
    public AssetLoaderCache(Type assetLoaderType)
    {
        // the constructor is resolved once, when the cache is initialized
        _constructor = assetLoaderType.GetConstructor(Type.EmptyTypes);
    }

    public AssetLoaderBase CreateLoader<T>(string uri)
    {
        var ret = (AssetLoaderBase)_constructor.Invoke(null);
        this[uri] = ret;
        ret.CreateFromPool(uri);   // writes the path; the count starts at 1
        return ret;
    }

    private readonly ConstructorInfo _constructor;
}

// the second piece: the pending-cleanup set
private static readonly HashSet<AssetLoaderBase> s_PendingDisposeLoaders
    = new HashSet<AssetLoaderBase>();

// the third piece: the cleanup interval and the time of the last cleanup
public static float CleanupInterval { get; set; } = 10f;
private static float s_LastCleanupTime = -1;
```

# Get

On a cache hit it does two things. First it checks whether the loader is sitting in the pending-cleanup set; if it is, it pulls it out of the set and marks it resurrected, so the next cleanup round won't release it. Then it increments the count, representing one more consumer.

On a miss it creates one. A new loader starts its count at one, representing the single consumer that created it, so there's no need to call `GetFromPool` a second time afterwards.

# Put

The return method. Normally it decrements the count, and once the count is zero and the loader hasn't been marked resurrected, it enters the pending-cleanup queue.

# Cleanup

It first copies the set into a temporary list and then clears the original set, so it iterates over a snapshot. If a loader gets resurrected during the release pass, or a new return comes in, neither disturbs this round of iteration. It's the same approach `FsmManager` takes in the state machine module.

# Sequence

*[Figures omitted; see the original WeChat article]*

# Closing

Of the methods above, the ones business development actually uses day to day are `Get` and `Put`. The cleanup and unload methods never come up in business code, which is why I haven't gone into them much.
