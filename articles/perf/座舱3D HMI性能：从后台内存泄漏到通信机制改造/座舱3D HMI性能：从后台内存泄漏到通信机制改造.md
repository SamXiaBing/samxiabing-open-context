---
title: "座舱3D HMI性能：从后台内存泄漏到通信机制改造"
date: 2026-10-19
series: perf
no: 
status: published
visibility: public
wechat_url: ""
---

> 书接上文，上周的系列文章提到，即便是在优化之后整体内存下降了，但是仍然发现内存在不断增长，即内存泄漏。所以我们这一篇把这个内存泄漏的分析和处理说完。

# 问题表现

**应用切后台，3D 进程内存呈现比较线性的上涨**，像有什么东西在进程中匀速生成。

---

# 根因分析

退到后台后，与生命周期相关的普通业务逻辑自然不再运行。那么自然而然就怀疑到通信模块，结合 logcat，此时也只有 Networking 在打印收到了多少字节的信息。所以就从当时的 UDP 入手去查。

```csharp
void SocketReceive()
{
    while (true)   
    {
        recvLen = socket.ReceiveFrom(recvData, ref serverEnd);
        ...
        ProcessJson(strJson);   // 解析，new 消息对象
    }
}
```

Socket信息的接收线程是 new 出来的，它不感知应用当前的前后台状态。同时，在另一端，数据源（Android 侧）也不会因为3D的状态而改变从中间件回调的信号的转发频率。然而，UDP 又没有连接的概念，对手只要发，它就不会拒收。于是接收线程收到的每条消息照样解析、照样 new 对象。

---

# 方案设计

原因清晰了，那么要解决它，也就是去选择应用进后台之后，UDP 通道应该怎么办？

思路A：3D切到后台之后，把 UDP 通道断了，回前台之后再重建。这个思路的问题就是断开期间数据源发的包就丢了，一旦回到前台，会依赖安卓将所有信号做一遍初始化。

思路B：不断开 UDP，但是要构建一个信号的记忆筛选过滤机制。所有的消息都收下，但只记最新。收到的消息不派发，按消息类型存一份"最新值"，回前台后，再针对这些变化过的值触发对应的关联事件。这个思路的问题一方面是比较依赖业务层面的数据驱动的设计，另一方面也很看重这套信号的后台缓存机制的设计。

---

# 实现概述

## 思路A

```csharp
private void OnApplicationPause(bool pause)
{
    if (pause)
    {
        _udpChannel.Disconnect();     // 后台，先清空再断开
    }
    else
    {
        _udpChannel.Connect(Address); // 前台，重建连接
        SendHandshake();              // 发握手，让数据源重推全量状态
    }
}
```

- **断连，**断开前先将驻留的信号处理干净。

> 如果不在断连前，清理完待办，可能会出现点击切换车衣，突然跳后台，再回到前台时车漆没有变化的极端问题。

- **重连后发握手**，让数据源把当前全部状态重推一遍。

## 思路B

核心是一个标志位加一个字典。

```csharp
private bool isAppPause;
private Dictionary<string, string> strCacheQueue;   // 每种消息只留最新一条

private void ProcessJson(string strJson)
{
    if (!isAppPause)
    {
        JsonToClass(strJson);   // 前台，解析并派发
    }
    else
    {
        // 后台，解析但不派发，同键只留最新一条
        string msgType = JsonToClass(strJson);
        if (!string.IsNullOrEmpty(msgType))
            strCacheQueue[msgType] = strJson;
    }
}

private string JsonToClass(string str)
{
    // ...按类型解析出消息对象
    if (!isAppPause)
    {
        this.SendEvent(...);   // 派发在解析函数内部，前台才放行
    }
    return "类型&ID";           // 键，前后台都照常返回
}
```

后台收到的每条消息都会解析出一个"类型&ID"当键，如果Key相同的消息，就只留最新一条。回前台后，Update 里把缓存重新入队，走一遍正常派发。

```csharp
private void Update()
{
    if (strCacheQueue.Count > 0)
    {
        foreach (var item in strCacheQueue)
            strQueue.Enqueue(item.Value);   // 缓存的最新状态重新走派发
        strCacheQueue.Clear();
    }
    if (strQueue.TryDequeue(out var jsonStr))
        JsonToClass(jsonStr);
}
```

这个方案下安卓那边原则上是不用配合什么的。不过性能上来说，CPU这部分的消耗还是存在的。

> 这里也可能有问题，比如车模桌面到了后台，用户去操作洗车、休憩模式。那么与镜头动画相关的场景切换指令就会这样被收到：先收到跳转场景A，然后收到跳转场景B和C。如果这些跳转事件彼此独立，全部记录，那么回到前台，业务层就要支持场景跳转的打断或者过滤能力，否则就会看到镜头在一步步回放似的运动。如果事件在解析时就只留最新，那么场景切换过程中的相关UI需要正确复原。

---

# 结语

如果是你，你会选哪个做法？