---
title: "Cockpit 3D HMI Framework: Loader Subclasses and Load Implementations"
date: 2026-11-06
series: framework
no: 
status: published
visibility: public
wechat_url: ""
lang: en
---

> The previous three posts covered the entry point, the loader, and the pool. This one finishes off the two remaining roles together: the concrete loader subclasses, and the load implementation class that actually does the work down at the bottom. The subclass decides what to load; the implementation decides how to load. Two concerns, kept in two layers.

![image](./图1.png)

The subclass owns the object being loaded and its parameters.

The implementation layer owns the scheme used to fetch the resource.

# AssetLoader<T>

The asset loader, the general-purpose one.

```csharp
public sealed class AssetLoader<T> : AssetLoaderBase
{
    protected override void SyncLoad()
    {
        T result = loadHelper.LoadAsset<T>(Uri); //...
    }

    protected override async void AsyncLoad()
    {
        T result = await loadHelper.LoadAssetAsync<T>(Uri); //...
    }

    protected override void OnDispose()
    {
        base.OnDispose();
        base.loadHelper.ReleaseAsset(Uri);   // releasing the underlying handle is left to the load implementation
    }
    
    private void OnCompleted(T result) //...
    {
        //...
        Finish($"Asset for {Uri} failed to load.", null);
    }
}
```

The generic parameter is what does the work: ask for `AssetLoader<GameObject>` and what comes back is a GameObject asset, ask for `AssetLoader<Material>` and it's a material. When the loader is disposed, it hands the underlying release over to the load implementation.

# SceneLoader

The scene loader is a special one. A scene differs from an ordinary asset loader mainly in its parameters, so it got a class of its own. Besides the same two load methods, it adds reset logic.

```csharp
public sealed class SceneLoader : AssetLoaderBase
{
    private LoadSceneMode _loadMode = LoadSceneMode.Single;
    private bool _activateOnLoad = true;
    private int _priority = 100;

    public SceneLoader SetLoadSceneMode(LoadSceneMode mode) { _loadMode = mode; return this; }
    public SceneLoader SetActiveOnLoad(bool isActive) { _activateOnLoad = isActive; return this; }
    public SceneLoader SetPriority(int value) { _priority = value; return this; }

    protected override void SyncLoad() //...
    protected override async void AsyncLoad() //...
    protected override void OnDispose()
    {
        // ...
        Reset();
    }

    private void Reset()
    {
        _loadMode = LoadSceneMode.Single;
        _activateOnLoad = true;
        _priority = 100;
    }
}
```

The load mode decides whether the new scene replaces the current one or stacks on top of it; activate-on-load decides whether the scene starts running the moment it's in; priority sets the queue order for async loads. The `Reset` step is specific to the scene loader: parameters configured for one scene must not be carried into the next, so all three are put back to their default values on dispose.

# IAssetLoadHelper

The interface that the load implementation classes implement. It has seven member methods in total.


| Member                             | Responsibility                |
| ------------------------------ | ----------------- |
| `LoadAsset<T>(uri)`            | Load an asset synchronously            |
| `LoadAssetAsync<T>(uri)`       | Load an asset asynchronously            |
| `ReleaseAsset(uri)`            | Release the asset at a path          |
| `LoadScene(...)`               | Load a scene synchronously, with mode, activation and priority |
| `LoadSceneAsync(...)`          | Load a scene asynchronously            |
| `AddRedirector(redirector)`    | Register a fallback path            |
| `RemoveRedirector(redirector)` | Remove a fallback path            |


# AssetLoadHelper

The implementation class in the business project is called `AssetLoadHelper`, and it uses Addressables to get the loading done.

It uses a **handle cache.** Every handle that has been loaded is kept in a dictionary keyed by path. A synchronous load checks the dictionary first: on a hit it returns the result and doesn't start a new load; an asynchronous load on a hit returns the continuation of the same operation.

```csharp
public T LoadAsset<T>(string uri)
{
    if (_handleMaps.TryGetValue(uri, out AsyncOperationHandle handle))
        return (T)handle.Result;              // cache hit, return directly

    string newUri = GetValidUri(uri);         // existence check and fallback paths first
    handle = Addressables.LoadAssetAsync<T>(newUri);
    _handleMaps.Add(uri, handle);
    handle.WaitForCompletion();

    return handle.IsDone ? (T)handle.Result : default;
}
```

About `GetValidUri`: it's the validation of the asset path before loading. Inside this function, following your own asset path rules, you can write the logic for different special cases — for instance, if the path doesn't exist, retry one by one down the registered fallback directories.

# Closing

Take loading a car-paint material as an example. Business code first declares `AssetLoader<Material>`; if the loader pool doesn't have one, it builds a loader by reflection and attaches `AssetLoadHelper`. Then `AssetLoader`'s `SyncLoad` calls `AssetLoadHelper.LoadAsset`. If there's a cache hit, the Result comes straight back; if not, the Uri goes through validation, and once that passes, `Addressables.LoadAssetAsync` is called *and* `WaitForCompletion`. That's the asset loading process.
