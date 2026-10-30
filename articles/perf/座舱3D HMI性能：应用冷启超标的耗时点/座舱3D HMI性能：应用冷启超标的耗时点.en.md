---
title: "Cockpit 3D HMI Performance: Where App Cold Start Overruns Its Budget"
date: 2026-10-26
series: perf
no: 
status: published
visibility: public
wechat_url: ""
lang: en
---

> This post is about performance optimization for app cold start. The data is fictional, so don't take it too literally — the order of magnitude is realistic. The case here is a car-model desktop app that took too long to start. Apps that launch at boot are already working in a high-load environment where everything competes for resources, so any optimization is a matter of doing the best you can.

# 1. Symptoms

## 1.1 Symptom One: App Cold Start Takes 15 Seconds

The metric is cold start: from the end of the boot animation to seeing the 3D car model drive in. The budget is 12 seconds. But some change recently stretched the app's cold start to 15 seconds.

## 1.2 Symptom Two: Occasional Stutter as the Car Model Enters

After boot, the 3D car model's entrance animation is sometimes not smooth. This also falls inside the startup phase, so the first suspicion is that resources are being managed poorly at startup.

---

# 2. Root Cause Analysis

## 2.1 Startup Loads UI Config It Never Uses

Working through the logcat from boot, we found that loading modules and the scene was taking too long — because we'd added a watcher to the resource loading module, every bundle load is timed and logged.

So I went to the app's module entry point and read the `OnLoad()` logic, which the framework calls along the startup chain. At startup the code called `UI.AddConfig` to load the entire UI config table.

```csharp
public sealed class MainModule : ModuleBase
{
    protected override void OnLoad()
    {
        this.UI.AddConfig("MainModule/DataTables/UIForm");  // ← synchronously loads the UI config table at startup
    }

    protected override void OnUnload()
    {
        this.UI.RemoveConfig("MainModule/DataTables/UIForm");
    }
}
```

What `AddConfig` actually does:

1. **Synchronous IO** — reads the `DataTables/UIForm` asset file from disk;
2. **Deserialization** — parses the whole config table into in-memory objects;
3. **Resident memory** — the table then sits in memory for the long run.

But `UIForm` holds the resource configuration for **every** UI screen, while the startup phase only needs one or two of them. Loading all of it is wasted time — this is loading resources you don't need.

## 2.2 3D and the Map Fighting Over Render Buffers

Beyond the business logic, logcat also shows some error logs during startup:

```
E GraphicBufferAllocator: Failed to allocate xxx bytes
E BufferQueueProducer: dequeueBuffer: createGraphicBuffer failed
E Adreno-GLES: GL_OUT_OF_MEMORY (0x505) 
```

Then I looked at the apps that start in the same window during boot, among them render-heavy ones like the map. So the suspicion is that at boot, 3D and the map contend for resources and the render buffers run out.

## 2.3 Reading and Writing the Config File

This one may not be a major cause; it's just an unreasonable thing I found and fixed along the way. At the time we used an INI plugin to store some business data. During initialization the logs showed several Save and Load operations in a row. Each of those methods opens and closes the file, which raises the risk of IO contention.

```csharp
public void Save(string section, string key, string value, bool isAsync = false)
{
    Action action = () =>
    {
        try
        {
            _log.Info("save ini start");
            _iniParser.Open(AppConfigPath);       // ← reopens the file on every save
            _iniParser.WriteValue(section, key, value);
            _iniParser.Close();                    // ← closes the file on every save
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

# 3. Optimization Plan

- Remove unnecessary loads from the startup path: comment out part of AddConfig.
- Stagger the timing of initializations that compete for resources: offset the 3D and Map startup times.
- Fix how the INI reads and writes are managed.

*[Figures omitted; see the original WeChat article]*

> Of these, staggering the startups produced the most obvious improvement.

## 3.1 Trimming the Startup Load

MainModule no longer loads the config table synchronously at startup. Instead each screen calls AddConfig when it needs it, so the cold-start path skips the synchronous IO and the deserialization.

```csharp
protected override void OnLoad() { //this.UI.AddConfig("MainModule/DataTables/UIForm"); // deferred until it's actually needed }
```

## 3.2 Staggered Startup

Not much to say here — this change mostly happens in the system, or gets handed off to SystemUI. Only the moment at which you judge the stagger may differ from app to app.

## 3.3 Refactoring the INI Component

The file handle's lifetime moves from inside the method up to the component: opened once in OnCreate, closed once in OnDestroy, and no more open/close on every read and write.

```
protected override void OnCreate() 
{ 
  _iniParser = new INIParser();
  _iniParser.Open(AppConfigPath); // lives for the whole lifetime 
} 
private void OnDestroy() => _iniParser.Close();
```

That makes Open/Close unnecessary in the Save method — just call WriteValue directly. Code omitted.

---

# Closing

Cold start time is a fragile, touchy performance number, and it's always held down under a very tight target. The slightest disturbance and you're adding to the bug count. Whether it's something inside the business code, the system's preload strategy, or even one extra performance monitor service — any of them can push your cold start over budget.
