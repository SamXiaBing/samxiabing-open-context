---
title: "座舱3D HMI性能：应用冷启超标的耗时点"
date: 2026-10-26
series: perf
no: 
status: published
visibility: public
wechat_url: ""
---

> 本篇分享应用冷启动的性能优化问题。数据是虚构的，不用较真，数量级上是符合实际的。比如这篇讲的，是车模桌面应用启动的时候遇到的启动时间较长的问题。开机启动的应用本身就面临资源争抢的高负载环境，所以一切优化行为都只能是尽力。

# 一、问题表现

## 1.1 现象一 应用冷启动 15 秒

指标是冷启动，从开机动画结束，到看到3D车模进场，要求12秒。但是最近可能有些什么修改，导致应用的冷启时间拉长到了15秒。

## 1.2 现象二 有一定概率在车模进场时卡顿

开机后，3D 车模进场动画偶现不流畅，这种现象，也是属于启动阶段，所以首先还是会怀疑这里是启动时候的资源管理不当。

---

# 二、根因分析

## 2.1 启动时加载了用不上的 UI 配置

梳理开机启动时候的logcat日志，由于我们在资源加载模块中加了watcher，所以每加载一个bundle都会记录时间，发现了加载模块和场景耗时过长这个问题。

去找到整个应用的模块入口，查看`OnLoad()` 的逻辑，它在启动链路里由框架调用。代码在启动阶段调了 `UI.AddConfig` 加载全量 UI 配置表。

```csharp
public sealed class MainModule : ModuleBase
{
    protected override void OnLoad()
    {
        this.UI.AddConfig("MainModule/DataTables/UIForm");  // ← 启动时同步加载UI配置表
    }

    protected override void OnUnload()
    {
        this.UI.RemoveConfig("MainModule/DataTables/UIForm");
    }
}
```

`AddConfig` 的实现做了：

1. **同步 IO**，从磁盘读 `DataTables/UIForm` 资源文件；
2. **反序列化**，把整张配置表解析成内存对象；
3. **常驻内存**，配置表长期占据内存。

然而 `UIForm` 这张表包含**所有** UI 界面的资源配置，启动阶段只用得上其中一两个，加载全量就是浪费时间，这就是加载了不必要的资源。

## 2.2 3D 和地图抢 render buffer

在业务逻辑之外，从logcat也能看到启动阶段的一些异常日志内容：

```
E GraphicBufferAllocator: Failed to allocate xxx bytes
E BufferQueueProducer: dequeueBuffer: createGraphicBuffer failed
E Adreno-GLES: GL_OUT_OF_MEMORY (0x505) 
```

再看同一时段一起启动的应用，其中有重渲染需求的应用，比如地图。因此可以怀疑开机启动时，3d 和地图的资源抢占导致，render buffer 不够。

## 2.3 配置文件的读写

这个也许并不是主要的原因，只是顺手发现和解决的一个不合理的地方。当时使用的是一套 INI 的插件来存储一些业务数据。于是在初始化的时候，在日志里看到连读多次的 Save 和 Load 操作。每个方法都会开关文件，增加 IO 竞争的风险。

```csharp
public void Save(string section, string key, string value, bool isAsync = false)
{
    Action action = () =>
    {
        try
        {
            _log.Info("save ini start");
            _iniParser.Open(AppConfigPath);       // ← 每次保存都重新打开文件
            _iniParser.WriteValue(section, key, value);
            _iniParser.Close();                    // ← 每次保存都关闭文件
            _log.Info("save ini end");
        }
        catch (Exception e)
        {
            _log.Info($"save ini error section: {section} key: {key} value: {value} error: {e}");
        }
    };

    if (isAsync)
        NewThreadToDo(action);
    else
        action();
}
```

---

# 三、优化方案

- 去除启动阶段不必要的加载：注释掉 AddConfig 部分内容。
- 错开竞争资源的初始化时序：错开3D和Map的启动时间。
- 优化 INI 的读写管理。

*[配图见公众号原文]*

> 其中，错峰启动带来的改善效果最为明显。

## 3.1 启动加载精简

MainModule 不再在启动阶段同步加载配置表，改为由界面按需 AddConfig，冷启动路径绕过同步 IO 和反序列化。

```csharp
protected override void OnLoad() { //this.UI.AddConfig("MainModule/DataTables/UIForm"); // 延迟到需要时加载 }
```

## 3.2 错峰启动

不多赘述，这里的修改多半会发生在系统，或者交给了 SystemUI。只是错峰的判断时机可能根据应用有所不同。

## 3.3 INI 组件重构

文件句柄生命周期从方法内提升到组件级，OnCreate 打开一次、OnDestroy 关闭一次，不再每次读写开关文件。

```
protected override void OnCreate() 
{ 
  _iniParser = new INIParser();
  _iniParser.Open(AppConfigPath); // 生命周期常驻 
} 
private void OnDestroy() => _iniParser.Close();
```

因此，Save方法就没有必要 Open/Close，直接WriteValue就可以了。代码略。

---

# 结语

冷启动的时间是个既脆弱又敏感的性能数据，而且它总是被压制在一个很极限的标准值之下。稍微有一点风吹草动，就会给 bug 单数量做贡献。无论是业务内部，还是系统的预加载策略，甚至可能是多了一个性能 monitor 的服务，都有可能让自己的冷启时间超标。

