---
title: "Cockpit 3D HMI Stability: Freeze Detection and Process Recovery"
date: 2026-11-02
series: stability
no: 
status: published
visibility: public
wechat_url: ""
lang: en
---

> Avatar, virtual persona, voice persona — those are all names for this brand's in-car system IP avatar program. Because it's on screen in real time (or most of the time), it runs into more messy situations than other apps — and at the same time, it's the app that can least afford problems.

# The symptom

Avatar here uses the Run As Library integration: a two-process structure of native Android plus the 3D engine. The symptom in every case is that the 3D avatar disappears and never comes back.

One class of cases is that the process is still alive but the 3D picture is gone, while voice works fine. Checking the background processes shows Avatar is still alive; only the 3D engine side has stopped working.

The other class is that the process gets killed by the system and fails to come back up. The responsible party does bring the Avatar process up, but no 3D engine initialization log appears.

# Analysis

To judge whether the app is healthy, we mainly look at process liveness and main-thread responsiveness. The 3D engine's render thread has crashed, but the host process is still running, so the system doesn't think it needs a restart. The same goes for the case where the process is brought up but there is no 3D picture.

These bugs are very hard to reproduce, because they generally happen during Monkey stress testing. So in the long torment of looking for root causes, we also needed to build a fast recovery mechanism.

# The revival plan

- Detect and judge whether it's really dead. Two independent clues are used here: the heartbeat from the 3D engine's business side, and the backlog trend of the message queue.
- The revival mechanism takes care of disposing of the dead process and letting it go through the whole startup sequence again.
- Bringing it back up needs to go with the other initialization along the chain, such as Service, Activity and 3D engine initialization.
    ![image](./图1.png)

# Detection one: heartbeat

The 3D engine sends one over UDP every 2 seconds; it's one-way, no acknowledgement needed. On the Android side, receiving the heartbeat is the end of it; if it doesn't arrive, we get ready to start the revival flow.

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

When the timer expires, that means 10 seconds without a heartbeat, and we run force-stop to end the process; the system brings it up again automatically.

> We originally restarted with pm clear, but the downside is that it wipes the app's data. Later we switched to am force-stop: the process ends cleanly and the system can bring it back up through the normal flow.

Note that the 3D engine actively pauses rendering while idle, and the heartbeat stops with it. The timer has to pause along with it, so before the bridge layer calls pause it notifies the Activity to suspend the suicide task, and restarts timing after rendering resumes.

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

# Detection two: message queue

This is a more hidden state: the process is alive, the heartbeat is still going, it's just that message handling is gradually stalling. And before the stall, it may be that rendering jank slowed down message handling, so processing fell behind receiving, the queue piled up within a short time, and eventually the whole app froze and stopped responding.

The main cause here is that the original queue wasn't thread-safe: under concurrency there were data races, and switching threads had its own overhead. After switching to ConcurrentQueue, the thread-safety problem was solved.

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

Each check is about 50 milliseconds apart; 200 consecutive checks finding the queue growing is roughly 10 seconds. That's the same 10 seconds as the heartbeat.

Whether to actually use this mechanism depends on what you run into in practice — running the two mechanisms in parallel does carry a risk of duplication.

# Bringing it back up

Ending the process is only the first step. When the system brings it back up, the Service binding may still be missing and the Activity may not have been created. The fix is to bring the UI up along the way inside onBind.

```java
@Override
public IBinder onBind(Intent intent) {
    Intent startUi = new Intent(getApplicationContext(), MainActivity.class);
    startUi.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
    startActivity(startUi);
    return new VoiceAvatarServiceImpl();
}
```

# Closing

The suicide timer can kill a healthy app by mistake: with certain system anomalies, such as low memory, high IO usage or STR, the heartbeat may not arrive within 10 seconds and gets treated as a failure. Here, a flag bit for whether rendering is paused, used to sync both sides, can reduce this kind of anomaly. Also, the heartbeat only proves the 3D engine is alive; it can't prove the picture is correct. So if the picture freezes or displays abnormally, that's outside what this mechanism can cover.
