---
title: "座舱3D HMI 框架：资源模块的接入层"
date: 2026-11-13
series: framework
no: 
status: published
visibility: public
wechat_url: ""
---

> 前四篇把资源模块内部的五个角色讲完了：入口 `ResourceManager`、加载器 `AssetLoaderBase`、池 `AssetLoaderPool`、子类 `AssetLoader` 与 `SceneLoader`、实现 `AssetLoadHelper`。这几篇讲的都是框架内的实现，这一篇业务和框架之间的接入层说下。

![image](./图1.png)

`ResourceComponent` 是 `Context` 持有的组件。业务经 `App.Resource` 这个访问器拿到它，再由它往下调 `ResourceManager`。业务和模块之间这一层，是 `Context` 和它持有的这个组件一起构成的。

`AssetLoaderLifecycle` 挂在物体上，和加载器没有直接调用关系，只在物体销毁那一刻把加载器还回去。业务代码对此不可见。

# ResourceComponent

它继承框架的组件基类，挂在 Context 上，业务通过 `App.Resource` 访问。启动时：

```csharp
protected override void OnStart()
{
    _resourceManager = Context.ResourceManager;
    _loadHelper = new AssetLoadHelper();
    _resourceManager.SetLoadHelper(_loadHelper);
}
```

第一件事拿到框架模块，第二件事创建加载实现，第三件事把它注入进去。全工程加载实现的注入只发生在这三行，这是资源方案可替换的物理位置。换掉 Addressables，改的是这里 new 出来的那个类。

之后是一组转发方法，逐个对应入口的公开接口。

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

界面临时加载了一份资源，界面销毁时资源该还了。如果每个界面都记得在销毁时补一次归还，漏写是迟早的事。这个组件解决的就是这个场景。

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

内部维护一张加载器集合，物体销毁时把集合里的加载器全部归还。挂载不自动发生，需要显式调用配套的扩展方法把加载器登记进来。

# 业务侧

界面物体的临时资源交给物体，用 `SetLifecycle` 登记，随物体销毁自动归还。

```csharp
var loader = App.Resource.Get<AssetLoader<GameObject>>(assetPath);
loader.OnFinish(l => Instantiate((GameObject)l.Result))
      .SetLifecycle(gameObject);
```

# 结语

加载方案会变，隔在 SetLoadHelper 那一处；子系统用法会变，隔在 ResourceComponent 的转发后面；归还时机随界面变，隔在 AssetLoaderLifecycle 的 OnDestroy 里。所有会变的东西，只留一个地方变，再用包一层把它间接隔开。

