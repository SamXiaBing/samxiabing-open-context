---
title: "座舱3D HMI 框架：资源管理模块的入口"
date: 2026-10-16
series: framework
no: 
status: published
visibility: public
wechat_url: ""
---

> 这一篇开始讲资源管理模块，这个模块牵扯的东西太多，而且和引擎的资源管理方案耦合，外加自身的加载、实现、池化和业务接入，一篇肯定是写不完。所以先介绍个梗概，然后先把 ResourceManager 给介绍下。以下部分内容是关联Unity引擎的Addressables的。

# 资源模块该做的

按我的理解，资源模块在框架里一方面是给业务提供取用资源的唯一入口，同时还承担管理资源加载器的取用与归还，在这个过程中，做到把加载实现隔离在模块之外的效果。

*[配图见公众号原文]*

如图所示，一次业务提出请求，接入层转发，入口从池里取加载器，加载器通过实现接口完成加载。归还的时候，同样的链路把加载器交回去，由对象池决定何时释放。

这就是大致的一个流程，里面有Context角色，Manager角色，Pool角色，加载器，加载器的Helper实现。这篇先说说模块入口 `ResourceManager`。其余四个角色后续分篇写，这篇先把入口说透。加载器基类 `AssetLoaderBase` 的属性和方法放第二篇，加载器池 `AssetLoaderPool` 放第三篇，两个具体加载器和加载实现接口 `IAssetLoadHelper` 放第四篇，业务接入层的 `ResourceComponent` 与生命周期组件放第五篇。

# 入口类的情况

`ResourceManager` 实现 `IResourceManager` 接口，优先级 0，根据之前写的框架文章，我们知道这是个普通框架模块。这个接口定义了模块对外的全部契约，业务侧只依赖接口，不依赖实现类。它的职责是可以从这里取到一个资源加载器，通过加载器加载资源，用完在不需要的时候调用 Put 方法把加载器释放掉。

所以这个入口类在实现上，所有方法都是在转手。既不加载资源，也不真的缓存对象，也不加引用计数。实际的工作是在池子和加载器里做的。它存在的意义就是给业务侧一个稳定的调用点，隔离业务使用和更深入的实现。

不过，框架启动时它是模块链里第一个被创建的模块，比其他模块都得早，因为后面的模块多多少少都要加载东西，资源就位得排在前面。

# 方法


| 方法                              | 职责                     |
| ------------------------------- | ---------------------- |
| `SetLoadHelper(helper)`         | 注入加载实现                 |
| `Get<T>(uri)`                   | 取一个加载器                 |
| `Put(loader)`                   | 归还一个加载器                |
| `CleanupAll()`                  | 清理引用计数归零的加载器           |
| `UnloadAll()`                   | 强制释放全部加载器              |
| `LoadFromStreamingAssets(path)` | 从 StreamingAssets 直读字节 |
| `LoadFromPersistent(path)`      | 从持久化目录直读字节             |


## SetLoadHelper，注入加载实现

```csharp
public void SetLoadHelper(IAssetLoadHelper helper)
{
    _loadHelper = helper;
}
```

由于框架层是不关心我是用 Addressables 还是 Resources 的引擎资源管理方案的，所以这里需要有一个方法来说明清楚这个加载方案是什么，对于框架来说，它只要认识 `IAssetLoadHelper` 这个接口就可以了。项目中，由接入层在启动时创建一个 Addressables 实现传进来。

## Get，取加载器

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

第一步从池里取加载器（AssetLoaderBase），池负责缓存和复用，取到的是同路径同类型的那个。

第二步把加载实现挂到加载器上，实现的时机是取用的时候临时挂上去的。

## Put，归还

```csharp
public void Put(AssetLoaderBase loader)
{
    AssetLoaderPool.Put(loader);
}
```

归还由业务发起，但归还之后的处理不在这里。方法只是把加载器交给池，什么时候释放、释放前要不要复活，都是池的策略。调用 `Put` 不等于资源已经释放，它只表示这一个使用方不再持有。

## CleanupAll 与 UnloadAll，两种清理


| 方法             | 释放范围            | 典型场景     | 风险               |
| -------------- | --------------- | -------- | ---------------- |
| `CleanupAll()` | 只释放引用计数已经归零的加载器 | 业务主动紧缩内存 | 低，没人用的才释放        |
| `UnloadAll()`  | 强制释放全部加载器       | 框架关闭     | 高，场景里已加载的资源会丢失引用 |


## 两种直接读的方法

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

这两个方法绕开加载器体系，直接返回字节数组，用途是配置类文本文件，不需要走资源管线。

# 业务用法

业务不直接持有 `ResourceManager`，通过之前文章讲的类似 Context 的组件访问器 `App.Resource` 调用，背后是接入层的 `ResourceComponent`，逐个转发这七个方法。组件启动时创建加载实现并调用 `SetLoadHelper`。下面看个例子。

```csharp
var loader = App.Resource.Get<AssetLoader<GameObject>>(assetPath);
loader.OnFinish(l =>
{
    var go = l.Result as GameObject;
    // 拿到资源
});
App.Resource.Put(loader);   // 用完归还
```

# 结语

回看 `ResourceManager`，怎么设计得这么无聊，只管转发，不做事，有点拟人。然而越底层的代码，我发现越多这种设计，我理解其用意在于解耦。通过包一层，让业务层只认一个统一的调用点就可以了，不要参与加载器的管理。框架层只要认 `IAssetLoadHelper` 这个接口就可以了，至于业务层面什么具体的加载方案，就别管了。而 `SetLoadHelper` 这种注入的动作也是典型的方法。

