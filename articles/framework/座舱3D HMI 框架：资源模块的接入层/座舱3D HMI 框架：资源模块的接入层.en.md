---
title: "Cockpit 3D HMI Framework: The Integration Layer of the Resource Module"
date: 2026-11-13
series: framework
no: 
status: published
visibility: public
wechat_url: ""
lang: en
---

> The previous four posts covered the five roles inside the resource module: the entry point `ResourceManager`, the loader `AssetLoaderBase`, the pool `AssetLoaderPool`, the subclasses `AssetLoader` and `SceneLoader`, and the implementation `AssetLoadHelper`. All of those were implementations inside the framework. This post covers the integration layer between business code and the framework.

![image](./图1.png)

`ResourceComponent` is the component that `Context` holds. Business code gets it through the `App.Resource` accessor, and it then calls down into `ResourceManager`. That layer between business code and the module is made up of `Context` and this component it holds.

`AssetLoaderLifecycle` is attached to a GameObject. It has no direct call relationship with the loader; it only returns the loader at the moment the object is destroyed. Business code never sees it.

# ResourceComponent

It inherits the framework's component base class and hangs off the Context; business code reaches it through `App.Resource`. On startup:

```csharp
protected override void OnStart()
{
    _resourceManager = Context.ResourceManager;
    _loadHelper = new AssetLoadHelper();
    _resourceManager.SetLoadHelper(_loadHelper);
}
```

First it grabs the framework module, second it creates the load implementation, third it injects it. The injection of the load implementation happens only in these three lines across the whole project — that is the physical spot where the resource scheme becomes replaceable. Swapping out Addressables means changing the class that gets new'd here.

After that comes a group of forwarding methods, each matching one public interface of the entry point.

```csharp
public T Get<T>(string uri) where T : AssetLoaderBase
{
    return _resourceManager.Get<T>(uri);
}

public void Put(AssetLoaderBase loader)
{
    _resourceManager.Put(loader);
}
```

# AssetLoaderLifecycle

A UI panel loads a resource temporarily, and when the panel is destroyed the resource should go back. If every panel has to remember to return it once more on destroy, someone will forget sooner or later. This component solves exactly that scenario.

```csharp
public class AssetLoaderLifecycle : MonoBehaviour
{
    public void AddTarget(AssetLoaderBase loader)
    {
        _assetLoaders.Add(loader);
    }

    public void RemoveTarget(AssetLoaderBase loader)
    {
        _assetLoaders.Remove(loader);
    }

    private void OnDestroy()
    {
        foreach (var loader in _assetLoaders)
            AssetLoaderPool.Put(loader);
    }

    private readonly HashSet<AssetLoaderBase> _assetLoaders = new HashSet<AssetLoaderBase>();
}
```

It keeps a set of loaders internally, and returns all of them when the object is destroyed. Attaching doesn't happen automatically; you have to explicitly call the matching extension method to register a loader with it.

# On the Business Side

A panel object's temporary resources are handed over to the object, registered with `SetLifecycle`, and returned automatically when the object is destroyed.

```csharp
var loader = App.Resource.Get<AssetLoader<GameObject>>(assetPath);
loader.OnFinish(l => Instantiate((GameObject)l.Result))
      .SetLifecycle(gameObject);
```

# Closing

Loading schemes change, and that's isolated at the one `SetLoadHelper` call; subsystem usage changes, and that's isolated behind the forwarding in `ResourceComponent`; the return timing changes with the panel, and that's isolated in `AssetLoaderLifecycle`'s `OnDestroy`. Everything that can change is allowed to change in exactly one place, and then wrapped one layer over to keep it at arm's length.
