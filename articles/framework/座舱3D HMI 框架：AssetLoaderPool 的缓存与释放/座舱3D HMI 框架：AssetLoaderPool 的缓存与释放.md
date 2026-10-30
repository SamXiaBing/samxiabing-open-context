---
title: "座舱3D HMI 框架：AssetLoaderPool 的缓存与释放"
date: 2026-10-27
series: framework
no: 
status: published
visibility: public
wechat_url: ""
---

> 系列中的上一篇提到，当介绍完加载器基类 `AssetLoaderBase`之后，就该说一说资产加载器池了 `AssetLoaderPool`。值得关注的是它如何管理这块缓存的数据形式、对象复用和释放。

对于资产加载器池来说，需要满足以下需求：

- 同一资源只加载一次。
- 多个使用方共享。
- 归还后不立刻释放。
- 释放时机统一。
- 关闭时清理。

因此，在设计上，池类会按照加载器的类型去分开缓存，每一个类型都维护一张以资源路径为Key的字典。如果有获取资产的需要，就应该去缓存中获取，如果命中，需要有引用计数的能力。如果引用归零了，加载器先进清理集合，进行定时清理。

# 形态

资产加载器池是个单例，随框架启动而初始化。对外的方法全是静态的，业务不持有池的实例，调用直接走类型。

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
        var temp = AssetLoaderPool.Instance;   // 建出单例
        s_IsInitialized = true;
    }

    private void Update()
    {
        // 定时清理，超过间隔就清一轮
        if (s_LastCleanupTime < 0 || Time.time - s_LastCleanupTime >= CleanupInterval)
        {
            Cleanup();
            s_LastCleanupTime = Time.time;
        }
    }
}
```

`MonoSingletonPath` 决定它挂在哪个节点下；`Initialize` 带运行时初始化标记，框架启动即执行，`s_IsInitialized` 防止重复建。取 `Instance` 的动作就把单例创建出来了，创建逻辑在 `MonoSingleton` 基类里。

# 三样数据

内部的数据结构：

```csharp
// 一、按类型分的缓存表
private static readonly Dictionary<Type, AssetLoaderCache> s_LoaderCache
    = new Dictionary<Type, AssetLoaderCache>();

private class AssetLoaderCache : Dictionary<string, AssetLoaderBase>
{
    public AssetLoaderCache(Type assetLoaderType)
    {
        // 构造函数在缓存初始化时取好
        _constructor = assetLoaderType.GetConstructor(Type.EmptyTypes);
    }

    public AssetLoaderBase CreateLoader<T>(string uri)
    {
        var ret = (AssetLoaderBase)_constructor.Invoke(null);
        this[uri] = ret;
        ret.CreateFromPool(uri);   // 写入路径，计数从 1 起
        return ret;
    }

    private readonly ConstructorInfo _constructor;
}

// 第二样，待清理集合
private static readonly HashSet<AssetLoaderBase> s_PendingDisposeLoaders
    = new HashSet<AssetLoaderBase>();

// 第三样，清理间隔与上次清理的时刻
public static float CleanupInterval { get; set; } = 10f;
private static float s_LastCleanupTime = -1;
```

# Get

命中缓存时做两件事。先看这个加载器是不是躺在待清理集合里，在的话从集合里撤出来并标记复活，避免下一轮清理把它释放掉。然后计数加一，代表多了一个使用方。

没有命中就新建。新建时计数从一算起，代表创建它的这一个使用方，所以后面不需要再调一次 `GetFromPool`。

# Put

归还方法。正常情况下执行计数减一，计数归零且未被标记复活就会进入待清理队列。

# Cleanup

先把集合拷进一个临时列表再清空原集合，遍历的是快照。释放过程中如果有加载器被复活，或者有新的归还进来，都不会打乱这一轮遍历。这个写法和状态机模块里 `FsmManager` 的做法是同一个思路。

# 时序

*[配图见公众号原文]*

# 结语

上述的方法，业务开发中平时用的多的就是  `Get` 和 `Put`。清理与卸载的方法由于业务代码碰不到，所以上述没有过多介绍。

