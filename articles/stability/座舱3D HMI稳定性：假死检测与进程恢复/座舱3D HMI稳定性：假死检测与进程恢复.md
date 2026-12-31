---
title: "座舱3D HMI稳定性：假死检测与进程恢复"
date: 2026-11-02
series: stability
no: 
status: published
visibility: public
wechat_url: ""
---

> Avatar，虚拟形象，语音形象，这都是这个品牌车载系统IP形象程序的一些代称。由于它实时（或大多数时候）处于上屏状态，因此它比别的应用更能遇到乱七八糟的情况，而同时，它又是最不能接受出问题的应用。

# 现象

Avatar在这里用的是Run As Library的集成方式，Android原生加3D引擎的双进程结构。现象都是3D形象消失了，并且也不会复活。

这些现象中一类是进程还在，但是3D画面没了，而语音功能正常。通过查后台进程，发现 Avatar 还活着，只是3D引擎侧不工作了。

另一类是进程被系统杀掉后起不来。责任方把 Avatar 进程拉起来了，但是没有看到3D引擎的初始化日志。

# 分析

判断应用是否健康，主要会看进程存活状态和主线程响应能力。3D引擎的渲染线程崩掉了，但是宿主进程还在跑，所以系统不会认为它需要重启。对于拉起进程3D没画面的情况，也是这样。

想要复现这一类 Bug 的难度很高，因为这类问题一般都发生在Monkey压测。所以在找到根因的长期折磨中，我们需要同步做一套快速恢复的机制。

# 复活方案

- 检测判断它是不是真的死了。这里用两条独立线索，3D引擎业务侧的心跳，和消息队列的堆积趋势。
- 复活机制负责把失效的进程处理掉，让它重新走一遍完整的启动流程。
- 重新拉起需要配合链路上的其他初始化，比如 Service、Activity、3D引擎初始化操作。
    ![image](./图1.png)

# 检测一，心跳

3D 引擎每 2 秒通过 UDP 发一次，单向的，不需要应答。Android 侧收到心跳就罢了，收不到就准备启动复活流程。

```java
private boolean suicideTaskPaused = false;

@Override
protected void onCreate(Bundle savedInstanceState) {
    layoutHandler.sendEmptyMessageDelayed(SUICIDE_MSG, 20_000);
}

@Override
public void onHeartbeatMessage() {
    layoutHandler.removeMessages(SUICIDE_MSG);
    if (suicideTaskPaused) return;
    layoutHandler.sendEmptyMessageDelayed(SUICIDE_MSG, 10_000);
}

public void killAppProcess() {
    String[] cmd = {"am", "force-stop", "com.engine.voiceapp"};
    new ProcessBuilder(cmd).start();
}
```

定时器到期就说明 10 秒没有心跳，这时执行 force-stop 把进程结束掉，系统会自动再拉起它。

> 最早用 pm clear 重启，缺点是会清掉应用数据。后来改成 am force-stop，进程结束得干净，系统可按正常流程重新拉起。

注意，3D引擎在待机时会主动暂停渲染，心跳也就停了。定时器需要跟着暂停，所以桥接层调用 pause 之前先通知 Activity 把自杀任务挂起，恢复渲染之后再重新开始计时。

```java
public void on3DRenderingPaused() {
    suicideTaskPaused = true;
    layoutHandler.removeMessages(SUICIDE_MSG);
}

public void on3DRenderingResumed() {
    suicideTaskPaused = false;
    layoutHandler.sendEmptyMessageDelayed(SUICIDE_MSG, 10_000);
}
```

# 检测二，消息队列

这是一种更隐蔽的状态，进程活着，心跳也在发，只是处理消息逐渐停滞。而在停滞之前，有可能是因为渲染卡顿影响了消息的处理速度，导致处理低于接收，队列在短时间内越堆越多，最后整个应用卡死无响应。

此处主要是因为原来的队列不是线程安全的，并发下既有数据竞争，切换线程本身也有开销。换成 ConcurrentQueue 之后，线程安全的问题解决。

```csharp
private void OnReceive() {
    strQueue.Enqueue(recvStr);

    if (strQueue.Count - queueCount > 0) {
        times++;
        if (times >= 200) {
            Application.Quit();
        }
    } else {
        times = 0;
    }
    queueCount = strQueue.Count;
}
```

每次检测间隔大约 50 毫秒，连续 200 次检测到队列在涨，差不多是 10 秒。这个时间和心跳的 10 秒一致。

这个机制根据实际会遇到的情况考虑是否使用，毕竟两个机制并行，是有重复的风险。

# 重新拉起

进程被结束只是第一步。系统重新拉起时，可能 Service 的绑定仍然是缺失的，Activity 没有被创建。修复方法是在 onBind 里顺手把界面拉起来。

```java
@Override
public IBinder onBind(Intent intent) {
    Intent startUi = new Intent(getApplicationContext(), MainActivity.class);
    startUi.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
    startActivity(startUi);
    return new VoiceAvatarServiceImpl();
}
```

# 结语

自杀定时器有误杀的可能，如果遇到一些系统异常，比如内存不足、IO高占、STR等，有可能10秒内收不到心跳被当成故障。此时，渲染是否暂停，用标志位做双方的同步，可以减少这类异常。而且，心跳只能证明 3D引擎还活着，证明不了画面是对的。所以如果有画面卡住或者显示异常，就不是这套机制能覆盖的了。

