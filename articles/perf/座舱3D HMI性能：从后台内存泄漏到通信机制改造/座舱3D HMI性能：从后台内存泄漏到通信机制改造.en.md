---
title: "Cabin 3D HMI Performance: From a Background Memory Leak to a Communication Refactor"
date: 2026-10-19
series: perf
no: 
status: published
visibility: public
wechat_url: ""
lang: en
---

> Continuing from the previous post: last week's article in this series noted that even after optimization had brought overall memory down, we still saw memory climbing steadily — a memory leak. So this post finishes the story of analyzing and fixing that leak.

# Symptoms

**When the app is pushed to the background, the 3D process's memory climbs in a fairly linear fashion**, as if something inside the process is generating objects at a constant rate.

---

# Root Cause

Once the app drops to the background, ordinary lifecycle-bound business logic naturally stops running. So suspicion naturally falls on the communication module. Combined with logcat — at that point only Networking was still printing how many bytes it had received — we started digging into the UDP path we had at the time.

```csharp
void SocketReceive()
{
    while (true)   
    {
        recvLen = socket.ReceiveFrom(recvData, ref serverEnd);
        ...
        ProcessJson(strJson);   // parse, allocate a new message object
    }
}
```

The socket receive thread is created with `new`, and it has no awareness of whether the app is in the foreground or the background. At the same time, on the other end, the data source (the Android side) doesn't adjust its forwarding rate for middleware callbacks based on the 3D side's state. And UDP has no notion of a connection — as long as the peer keeps sending, it won't refuse to receive. So every message the receive thread gets is still parsed, and still allocates a new object.

---

# Solution Design

The cause is clear. The question then becomes: what should happen to the UDP channel once the app goes to the background?

Option A: Tear down the UDP channel when 3D goes to the background, and rebuild it on return. The problem with this is that packets sent by the data source during the disconnect are lost, and once you're back in the foreground you depend on Android running an initialization pass over every signal.

Option B: Don't disconnect UDP, but build a remember-and-filter mechanism for signals. Accept every message, but only keep the latest. Received messages are not dispatched; instead, one "latest value" is stored per message type, and on return to the foreground the corresponding dependent events are fired for the values that changed. The problems here are that it leans fairly heavily on data-driven design at the business layer, and it also puts a lot of weight on the design of that background signal cache.

---

# Implementation Overview

## Option A

```csharp
private void OnApplicationPause(bool pause)
{
    if (pause)
    {
        _udpChannel.Disconnect();     // background: drain pending work, then disconnect
    }
    else
    {
        _udpChannel.Connect(Address); // foreground: rebuild the connection
        SendHandshake();              // send a handshake so the data source re-pushes full state
    }
}
```

- **Disconnect** — clear the in-flight signals before tearing the channel down.

> If you don't drain the pending work before disconnecting, you can hit an extreme case: the user taps to switch the car wrap, the app suddenly goes to the background, and when it comes back the paint hasn't changed.

- **Send a handshake after reconnecting**, so the data source re-pushes its entire current state.

## Option B

At its core, this is one flag plus one dictionary.

```csharp
private bool isAppPause;
private Dictionary<string, string> strCacheQueue;   // keep only the latest message per type

private void ProcessJson(string strJson)
{
    if (!isAppPause)
    {
        JsonToClass(strJson);   // foreground: parse and dispatch
    }
    else
    {
        // background: parse but don't dispatch; keep only the latest entry per key
        string msgType = JsonToClass(strJson);
        if (!string.IsNullOrEmpty(msgType))
            strCacheQueue[msgType] = strJson;
    }
}

private string JsonToClass(string str)
{
    // ...parse out the message object by type
    if (!isAppPause)
    {
        this.SendEvent(...);   // dispatch happens inside the parse function, only allowed in the foreground
    }
    return "type&ID";          // key, returned in both foreground and background
}
```

Every message received in the background is parsed into a "type&ID" key, and messages sharing a key keep only the latest one. Back in the foreground, `Update` re-enqueues the cache and runs it through normal dispatch.

```csharp
private void Update()
{
    if (strCacheQueue.Count > 0)
    {
        foreach (var item in strCacheQueue)
            strQueue.Enqueue(item.Value);   // cached latest state goes through dispatch again
        strCacheQueue.Clear();
    }
    if (strQueue.TryDequeue(out var jsonStr))
        JsonToClass(jsonStr);
}
```

With this approach, Android in principle doesn't need to cooperate at all. Performance-wise, though, the CPU cost is still there.

> There can also be problems here. Suppose the car model desktop is in the background and the user goes to operate car wash or rest mode. The camera-animation-related scene-switch commands would arrive like this: first a jump to scene A, then jumps to scenes B and C. If those jump events are independent of one another and all get recorded, then on return to the foreground the business layer has to support interrupting or filtering scene jumps — otherwise you'll see the camera replaying the moves step by step. If, instead, only the latest event is kept at parse time, the UI involved in the scene transition needs to restore itself correctly.

---

# Closing

If it were you, which one would you pick?
