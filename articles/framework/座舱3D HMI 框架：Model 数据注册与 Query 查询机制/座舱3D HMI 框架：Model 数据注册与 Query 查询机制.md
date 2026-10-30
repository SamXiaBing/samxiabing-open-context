---
title: "座舱3D HMI 框架：Model 数据注册与 Query 查询机制"
date: 2026-09-23
series: framework
no: 
status: published
visibility: public
wechat_url: ""
---

> 整个MVC这块，之前已经写完了 Command。这篇准备回归到和M相关的核心内容。Model（存数据）和 Query（读数据）。讲完这两个，MVC 概念相关的设计就差不多了。

在这套框架里，Model 就是**存业务数据的地方**。比如日夜模式、车身各部件的状态、开合度、车型码、动态感知物等等，这些数据都放在各自的 Model 类里。数据类的对象，常常需要被好几个地方读取，数据变了还要通知相关UI的变化。如果数据散落在各个脚本里，随着时间和项目的增长就容易失控。

Model 接口的定位，就是给这些数据相关的对象找一个**统一的归属**，让数据的注册、读取、变化通知都有规矩可循。

---

# 接口设计

 `IModel` 接口：

```csharp
public interface IModel :
    IBelongToArchitecture,   // ① 知道自己属于哪个 MVC 模块
    ICanGetModel,            // ② 能读取其他 Model 的数据
    ICanSendEvent,           // ③ 能发送事件（数据变了通知别人）
    ICanRegisterEvent,       // ④ 能接收事件（监听别的数据变化）
    IDisposable              // ⑤ 有生命周期，可以被释放
{
    void Init();             // 注册进模块时调用一次
}
```

**① 归属**：需要知道自己属于哪个 MVC 模块，框架内可以有多个MVC的分组，对其分组，才能找到组内其他组件。

**② 能读别的 Model**：比如车控 Model 可能需要读应用 Model 里的日夜模式。这是允许的。

**③ 能发事件**：Model 里的数据变了，得告诉外面。发事件就是通知的方式。

**④ 能收事件**：别的 Model 数据变了，如果关心，可以订阅。

**⑤ 有生命周期**：`Init()` 初始化调用，`Dispose()` 销毁时调用。

## 和 Command 对比

 `ICommand` 的接口没有给配 `ICanRegisterEvent`（收事件）。Command 不能收事件，Model 可以。我想是因为在设计上 Command 是**短期的对象**，毕竟执行完就归还到引用池了。而 Model 是相对**常驻的对象**，从应用启动注册进去，到应用关闭才释放，它有足够的生命周期和需要去订阅别的数据变化。

---

# Model 的注册

Model 被设计成必须**注册**到 MVC 模块里。注册这件事由模块内部的 `Container`（容器）来管。Container 就是一张字典表，其中 key 是 Model 的类型，value 是 Model 的实例。

```csharp
public class Container : IDisposable
{
    // 一张按类型登记的表：key 是类型，value 是 Model 实例
    private Dictionary<object, IModel> _map = new Dictionary<object, IModel>();

    // 注册一个 Model
    public void Register(object key, IModel item)
    {
        // 同类型的 Model 只认第一次注册，后面再来的直接忽略
        if (_map.ContainsKey(key))
            return;

        item.Init();            // 先初始化（挂上 Context、订阅事件等）
        _map.Add(key, item);    // 再登记进表里
    }

    // 注销一个 Model
    public void UnRegister(object key)
    {
        if (_map.TryGetValue(key, out IModel value))
        {
            value.Dispose();    // 注销时释放资源、取消订阅
            _map.Remove(key);   // 从表里移除
        }
    }

    // 按类型查找 Model
    public IModel Get(object key)
    {
        return _map.GetValueOrDefault(key, null);
    }
}
```

- 同类型只注册一次，一个类型对应一个实例。
- 先 Init 再登记：先调用 `Init()` 让 Model 自己初始化（挂上 Context、订阅事件），初始化完成了再放进表里。
- 注销走 Dispose。Container 自己被释放时，会把表里所有 Model 挨个调一遍 `Dispose()`。Model 在 `Dispose` 里取消事件订阅、清空数据。

"Container"这个设计，就类似 IoC 容器，设计的目的就是：**持有对象、管理生命周期、提供查找服务。**

---

# 业务侧与 Model

框架提供了基类 `AbstractModel`，把对外的接口和需要重写的写好了：

```csharp
public abstract class AbstractModel : IModel, IContextAttachable
{
    // 持有框架上下文，通过它能找到其他模块
    public Context Context { get; private set; }

    // 注册时由框架调用，挂上 Context
    public void AttachContext(Context context)
    {
        Context = context;
    }

    // 显式实现 IModel.Init，转调保护方法 OnInit
    void IModel.Init()
    {
        OnInit();
    }

    // 业务子类重写这个，写初始化逻辑
    protected virtual void OnInit() { }

    // 释放时调用，转调 OnDispose
    public void Dispose()
    {
        Context = null;
        OnDispose();
    }

    // 业务子类重写这个，写清理逻辑
    protected virtual void OnDispose() { }
}
```

业务子类只需要填两个方法：`OnInit()`和 `OnDispose()`。

来看看整个应用的一个数据类：

```csharp
public class ApplicationModel : AbstractModel
{
    // 响应式字段：日夜模式
    // BindableProperty 是框架提供的响应式数据原子
    public BindableProperty<DayNightMode> DayNightMode =
        new BindableProperty<DayNightMode>() { Value = DayNightMode.Day };

    // 普通字段：车型信息
    private VehicleInfo _vehicleInfo;

    // 提供一个设置方法，外部通过这个方法改数据
    public void SetVehicleInfo(VehicleInfo info)
    {
        _vehicleInfo = info;    // 更新数据

        // 改完发事件，通知所有关心的人
        App.Event.Send(this, StartGameEventArgs.Create(packageName));
    }
}
```

实际交付时的做法是**按业务模块拆 Model**，比如车控一份、空调一份、座椅一份……各自管各的数据。

---

# Query读数据

既然通过 GetModel 可以直接拿 Model 的数据，已经这么方便了，为什么还要 Query ？

```csharp
public TResult SendQuery<TResult>(IQuery<TResult> query)
{
    TResult result = query.Do();  // 执行查询
    ReferencePool.Release(query); // 归还引用池
    return result;                // 返回结果
}
```

结构上和 Command 是一样的：执行，然后归还。但是 Query 的 `Do()` 有返回值的，Command没有。而且 Query 的接口能力集里，不配置发事件、发命令这些能改状态的能力。它只能读 Model。

所以我理解设计 Query 是和 Command 构成对称，Command是一个类似“写”的动作，那么Query就是读。用不用 Query 是业务的选择，但框架把两条路都做好了。

---

# MVC 链路

把 Command、Model、View 串起来，以通信这个场景，服务器下发车型信息，应用收到后启动的链路。

*[配图见公众号原文]*

数据存放在 Model 中，Model 注册进 MVC 模块，由注册方负责其生命周期；改数据的动作封装为命令对象，有明确的执行入口、计时统计和引用池归还机制；数据变化通过事件通知，界面自行订阅并刷新自身，与命令层解耦。

---

# 结语

写到这感觉还是应该对于 Controller 单独写一篇内容。之前一直觉得 Controller 这个理念也只是不同接口的组合，比如发命令，获取数据，注册事件等。并且，它往往不受框架内的容器所统一管理，所以显得比较杂。但是如果不讲，就显得MVC缺了点东西。