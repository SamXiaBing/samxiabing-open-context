---
title: "座舱3D HMI 框架：加载器子类与加载实现"
date: 2026-11-06
series: framework
no: 
status: published
visibility: public
wechat_url: ""
---

> 前三篇讲了入口、加载器、池。这篇把剩下的两个角色一起说完，加载器的具体子类，以及最底层真正干活的加载实现类。子类决定加载什么，实现决定怎么加载，两件事分开放在两层。

![image](./图1.png)

子类负责加载的对象和参数。

实现层负责考虑用什么方案去拿资源。

# AssetLoader<T>

资产加载器，是通用的加载器。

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
        base.loadHelper.ReleaseAsset(Uri);   // 底层句柄的释放交给加载实现
    }
    
    private void OnCompleted(T result) //...
    {
        //...
        Finish($"Asset for {Uri} failed to load.", null);
    }
}
```

用了泛型参数，所以如果要取 `AssetLoader<GameObject>` ，那拿回来的是物体资源，取 `AssetLoader<Material>` 回来的是材质。加载器释放时，把底层的释放动作转手给加载实现。

# SceneLoader

场景加载器，属于特殊加载器，场景和普通资源加载器的差别主要在于参数，所以单独立了一个类。它除了同样的两个加载方法，多了复位逻辑。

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

加载模式决定新场景是替换当前场景还是叠加；加载后是否激活决定场景进来之后是否立即开始运行；优先级用于异步加载的排队顺序。`Reset` 这一步是场景加载器特有的，上一个场景配的参数不能带到下一个场景去，所以释放时把三个参数复位回默认值。

# IAssetLoadHelper

加载实现类继承的接口，这一层接口一共七个成员方法。


| 成员                             | 职责                |
| ------------------------------ | ----------------- |
| `LoadAsset<T>(uri)`            | 同步加载资源            |
| `LoadAssetAsync<T>(uri)`       | 异步加载资源            |
| `ReleaseAsset(uri)`            | 释放某路径的资源          |
| `LoadScene(...)`               | 同步加载场景，带模式、激活、优先级 |
| `LoadSceneAsync(...)`          | 异步加载场景            |
| `AddRedirector(redirector)`    | 注册备用路径            |
| `RemoveRedirector(redirector)` | 移除备用路径            |


# AssetLoadHelper

业务工程里的实现类叫 `AssetLoadHelper`，用 Addressables 完成加载。

这里使用了**句柄缓存。** 所有加载过的句柄按路径存在一个字典里。同步加载时先查字典，如果命中就把结果返回，不再发起新的加载；异步加载命中时返回同一个任务的后续。

```csharp
public T LoadAsset<T>(string uri)
{
    if (_handleMaps.TryGetValue(uri, out AsyncOperationHandle handle))
        return (T)handle.Result;              // 命中缓存，直接返回

    string newUri = GetValidUri(uri);         // 先做存在性检查和备用路径尝试
    handle = Addressables.LoadAssetAsync<T>(newUri);
    _handleMaps.Add(uri, handle);
    handle.WaitForCompletion();

    return handle.IsDone ? (T)handle.Result : default;
}
```

关于 GetValidUri，它是加载之前对资源路径的校验，在这个函数里面，你可以根据你的资源路径规则，应对不同的特殊情况时，在这个函数内部写上比如如果不存在，就沿着注册的备用目录逐个重试的逻辑。

# 结语

拿一次车漆材质的加载举例，业务侧首先要声明`AssetLoader<Material>`，加载器池里没有就会反射建一个加载器，并把 `AssetLoadHelper` 挂上。然后，`AssetLoader` 的 `SyncLoad` 调 `AssetLoadHelper.LoadAsset`。如果有缓存就返回 Result，如果没有就走 Uri 的校验，校验无误，就会调用 `Addressables.LoadAssetAsync` *并* `WaitForCompletion`。这个就是资源加载的过程。

