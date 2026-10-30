---
title: "座舱3D HMI 框架：AssetLoaderBase 加载器"
date: 2026-10-23
series: framework
no: 
status: published
visibility: public
wechat_url: ""
---

> 上一篇有说到几个尚未交代的类，这篇文章就讲资源模块的加载器基类 `AssetLoaderBase`，看看这个模块为了承接资源，是如何刻画加载器这个类的。

业务从 `ResourceManager` 取到一个加载器，加载器自己去完成加载。加载器是资源模块的最基础的角色，它没什么业务逻辑，本质是一个对象的容器。包括资源路径、加载结果、加载状态、计数、计时等属性。

*[配图见公众号原文]*

# 设计需求

资源模块，需要一个资源加载基类，主要是考虑到以下需求：


| 模块要做的   | 加载器的设计                              |
| ------- | ----------------------------------- |
| 请求承载    | `Uri` 和`Result`，请求本身实体化对象化          |
| 资源释放方法  | `Dispose` ，计数非0则警告                  |
| 资源复用    | `IsReadyForDisposal` 和`Resurrect`方法 |
| 同步、异步支持 | `Mode` 开关，两种实现                      |
| 加载过程    | 错误分级，计时日志                           |


为了拿到每次请求的状态，并具备统计加载、挂载回调、延迟释放、返回加载器对象的能力，才有了以上的设计，让每次请求拥有实体，可记录、可计时、可用。

> 为避免抖动，归还资源不能立刻释放，所以计数归零的加载器会先进待清理队列，窗口期内再次被取用还能复活。

# 属性

分为业务能感知的，和内部管理用的。


| 业务能感知       | 含义                         |
| ----------- | -------------------------- |
| `Result`    | 加载结果，取出来就是这个资源             |
| `Error`     | 错误信息，为 null 表示没出错          |
| `IsOk`      | 加载是否成功，等价于 `Error == null` |
| `IsDone`    | 加载是否完成                     |
| `IsStarted` | 加载是否已启动                    |
| `Mode`      | 同步还是异步                     |
| `Uri`       | 资源定位标识，一个加载器对应一个路径         |



| 内部管理                 | 含义                   |
| -------------------- | -------------------- |
| `RefCount`           | 引用计数，池负责增减。   |
| `IsReadyForDisposal` | 计数归零且未被复活，池据此判断能不能清理 |
| `IsDisposed`         | 是否已释放                |
| `IsSlightlyError`     | 错误是否属于轻微级别，决定日志级别    |


# 方法

## Start

```csharp
public void Start()
{
    _watcher.Restart();          // 计时开始
    _isResurrected = false;      // 清掉复活标记
    if (IsDone)
    {
        PerformCallbacks();      // 已完成过，直接重放回调
        return;
    }
    if (IsStarted)
        return;                  // 已在加载中，忽略重复启动
    IsStarted = true;

    if (Mode == LoadAssetMode.Sync)
        SyncLoad();
    else if (Mode == LoadAssetMode.Async)
        AsyncLoad();
}
```

首个函数的目的，就是开计时，判断加载情况并驱动相应的加载方法。

## 回调

回调存在一个委托列表里，逐个执行后清空，允许中途撤销。

```csharp
// 委托定义，一个泛型一个非泛型
public delegate void AssetLoaderCallback<in T>(T loader) where T : AssetLoaderBase;
public delegate void AssetLoaderCallback(AssetLoaderBase loader);

// 基类里的列表，存 Delegate 基类
private readonly List<Delegate> _mFinishCallbacks = new List<Delegate>();

private void PerformCallbacks()
{
    foreach (var callback in _mFinishCallbacks)
        callback.DynamicInvoke(this);   // 动态调用，参数是加载器自己
    _mFinishCallbacks.Clear();
}
```

> `in T` 逆变，基类的委托能当派生类的委托用，所以存进 `_mFinishCallbacks` 的是基类形态。`DynamicInvoke` 会在执行的时候匹配参数，那么业务使用方只管写自己的类型。

## Pool

`CreateFromPool`、`GetFromPool`、`ReturnToPool` 这三个方法负责写入路径、增减引用计数、触发 `OnGet` 和 `OnPut` 。

```csharp
// 池反射构造出新加载器后调用，写入路径并起头一次计数
internal void CreateFromPool(string uri)
{
    _uri = uri;
    RefCount++;
}

// 池命中缓存后调用，计数加一并走取用钩子
public void GetFromPool()
{
    RefCount++;
    OnGet();
}

// 池收到归还时调用，计数减一并走归还钩子
public void ReturnToPool()
{
    RefCount--;
    OnPut();
}
```

## 释放

```csharp
public void Dispose(bool force = false)
{
    if (IsDisposed)
        return;

    if (RefCount > 0 && !force)
        _log.Warning($"正在释放一个引用计数不为0的加载器 ref={RefCount} uri={Uri}");

    _mFinishCallbacks.Clear();
    Disposing?.Invoke(this);
    OnDispose();

    IsDisposed = true;
}
```

`OnDispose` 是虚方法，子类在这里追加底层资源的释放。加载器释放时并不自己释放底层资源，它把这件事转手给加载实现。

# 业务时序图

*[配图见公众号原文]*

# 业务用法

取加载器、选模式、挂回调、启动。

```csharp
var loader = App.Resource.Get<AssetLoader<GameObject>>(assetPath);
loader.SetMode(LoadAssetMode.Sync).OnFinish(l =>
{
    Instantiate((GameObject)l.Result);
}).Start();
```

# 结语

下一篇看加载器池。