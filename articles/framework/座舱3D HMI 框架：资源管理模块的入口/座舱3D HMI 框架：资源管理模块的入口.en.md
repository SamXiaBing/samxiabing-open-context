---
title: "Cockpit 3D HMI Framework: The Entry Point of the Resource Management Module"
date: 2026-10-16
series: framework
no: 
status: published
visibility: public
wechat_url: ""
lang: en
---

> This post starts on the resource management module. That module touches too many things and is coupled to the engine's resource management approach, on top of its own loading, implementation, pooling, and business integration -- one post definitely can't cover it. So I'll describe it in outline first, then introduce `ResourceManager`. The parts below relate to Unity's Addressables.

# What the Resource Module Should Do

To my understanding, the resource module in the framework serves on one hand as the single entry point through which the business acquires resources, and on the other hand takes on managing the acquisition and return of resource loaders. In the process, it isolates the loading implementation outside the module.

*[Figures omitted; see the original WeChat article]*

As the figure shows, a request comes from the business, the access layer forwards it, the entry point takes a loader from the pool, and the loader completes the load through the implementation interface. On return, the same link hands the loader back, and the object pool decides when to release it.

That's the rough flow, and in it are the Context role, the Manager role, the Pool role, the loader, and the loader's Helper implementation. This post covers the module entry point, `ResourceManager`. The other four roles get their own posts later; here I want to go all the way through the entry point. The properties and methods of the loader base class `AssetLoaderBase` go in the second post, the loader pool `AssetLoaderPool` in the third, the two concrete loaders and the loading implementation interface `IAssetLoadHelper` in the fourth, and the business access layer's `ResourceComponent` plus the lifecycle component in the fifth.

# About the Entry Class

`ResourceManager` implements the `IResourceManager` interface with priority 0. As earlier framework posts described, that makes it an ordinary framework module. The interface defines the module's entire external contract, and the business side depends only on the interface, never on the implementation class. Its responsibility is to hand out a resource loader, to load a resource through that loader, and to have `Put` called to release the loader when it's no longer needed.

So in implementation, every method of this entry class hands off. It doesn't load resources, doesn't really cache objects, doesn't increment reference counts. The actual work happens in the pool and the loaders. Its reason to exist is to give the business side a stable call site, isolating business usage from the deeper implementation.

That said, when the framework starts up it's the first module constructed in the module chain, earlier than all the others, because the modules after it more or less need to load things, so resources have to be in place before anything else.

# Methods


| Method                              | Responsibility                     |
| ------------------------------- | ---------------------- |
| `SetLoadHelper(helper)`         | Inject the loading implementation                 |
| `Get<T>(uri)`                   | Get a loader                 |
| `Put(loader)`                   | Return a loader                |
| `CleanupAll()`                  | Clean up loaders whose reference count has reached zero           |
| `UnloadAll()`                   | Force-release all loaders              |
| `LoadFromStreamingAssets(path)` | Read bytes directly from StreamingAssets |
| `LoadFromPersistent(path)`      | Read bytes directly from the persistent directory             |


## SetLoadHelper, Injecting the Loading Implementation

```csharp
public void SetLoadHelper(IAssetLoadHelper helper)
{
    _loadHelper = helper;
}
```

Since the framework layer doesn't care whether I'm using Addressables or Resources or any other of the engine's resource management approaches, there has to be a method that states clearly what that loading approach is. As far as the framework is concerned, knowing the `IAssetLoadHelper` interface is enough. In the project, the access layer creates an Addressables implementation at startup and passes it in.

## Get, Getting a Loader

```csharp
public T Get<T>(string uri) where T : AssetLoaderBase
{
    if (_loadHelper == null)
        throw new System.Exception("loadHelper is null");

    T loader = AssetLoaderPool.Get<T>(uri);
    loader.SetLoadHelper(_loadHelper);

    return loader;
}
```

Step one, take a loader (`AssetLoaderBase`) from the pool. The pool handles caching and reuse, and what comes back is the one matching that path and type.

Step two, attach the loading implementation to the loader. It's attached temporarily, at the moment of acquisition.

## Put, Returning It

```csharp
public void Put(AssetLoaderBase loader)
{
    AssetLoaderPool.Put(loader);
}
```

Returning is initiated by the business, but what happens after the return isn't here. The method only hands the loader to the pool; when to release and whether to revive before releasing are the pool's policy. Calling `Put` doesn't mean the resource is released -- it only means this one consumer no longer holds it.

## CleanupAll and UnloadAll, Two Kinds of Cleanup


| Method             | Release scope            | Typical scenario     | Risk               |
| -------------- | --------------- | -------- | ---------------- |
| `CleanupAll()` | Release only loaders whose reference count has already reached zero | Business actively tightening memory | Low, only unused ones are released        |
| `UnloadAll()`  | Force-release every loader       | Framework shutdown     | High, resources already loaded into a scene lose their reference |


## The Two Direct-Read Methods

```csharp
public byte[] LoadFromStreamingAssets(string path)
{
    return StreamingAssets.Load(path);
}

public byte[] LoadFromPersistent(string path)
{
    path = ProjectPath.GetPersistentDataPath(path);
    if (!File.Exists(path))
        return null;

    byte[] bytes = null;
    try
    {
        bytes = File.ReadAllBytes(path);
    }
    catch (System.Exception)
    {
        _log.Error($"load file error, file path = {path}");
        throw;
    }
    return bytes;
}
```

These two bypass the loader system and return a byte array directly. Their use is config-style text files, which don't need to go through the resource pipeline.

# Business Usage

Business code doesn't hold `ResourceManager` directly; it calls through `App.Resource`, a Context-style component accessor like the one described in earlier posts, backed by the access layer's `ResourceComponent`, which forwards these seven methods one by one. The component creates the loading implementation at startup and calls `SetLoadHelper`. Here's an example.

```csharp
var loader = App.Resource.Get<AssetLoader<GameObject>>(assetPath);
loader.OnFinish(l =>
{
    var go = l.Result as GameObject;
    // got the resource
});
App.Resource.Put(loader);   // return it when done
```

# Wrapping Up

Looking back at `ResourceManager`, why design it so dull -- only forwarding, doing nothing? It's almost anthropomorphic. Yet the lower-level the code, the more I find this design, and I take the intent to be decoupling. By wrapping one layer, the business layer only needs to know one unified call site and doesn't take part in managing loaders. The framework layer only needs to know the `IAssetLoadHelper` interface, and whatever specific loading approach the business layer uses is none of its business. And an injection action like `SetLoadHelper` is a textbook example of that.
