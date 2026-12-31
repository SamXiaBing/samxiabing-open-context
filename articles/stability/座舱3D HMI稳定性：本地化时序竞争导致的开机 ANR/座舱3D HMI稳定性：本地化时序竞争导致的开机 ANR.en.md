---
title: "Cockpit 3D HMI Stability: A Boot ANR Caused by a Localization Timing Race"
date: 2026-11-09
series: stability
no: 
status: published
visibility: public
wechat_url: ""
lang: en
---

> Power cycle number 692 produced an ANR. The log stops on the refresh of the localized text. On another vehicle model that shares the same main module, it came back at cycle 159. Nothing ordinary use does can reach it.

---

# 1. The Symptom

Start with the numbers. Vehicle A: 692 power cycles, 1 ANR. After the fix went live, vehicle B: 159 power cycles, the same problem recurred. The two models share one main module, so the second occurrence is not a new bug.

What both sites have in common is the last screen of the log. When the ANR hit, output stopped on the lines where the localized text gets refreshed, and there was nothing after them.

This kind of problem never appears in functional testing. Daily use, a single power cycle, a dozen loops — all normal. The reason is simple: the probability is low, and you have to grind through cycles to hit it.

# 2. Locating It

The component at fault is `LocalizationText`, attached to controls that need to display localized text. It inherits from `LocalizedAssetEvent`; the font the text uses is itself a localized asset, so when the language switches, the localization system calls back into it.

The component has two entry points, and both end up in the same refresh method, `SetDirty()`.

The first is the font callback. When the localization system hands down the TMP font for the matching language, it calls `UpdateAsset()`, which swaps the font and then refreshes the text.

```csharp
protected override void UpdateAsset(TMP_FontAsset localizedAsset)
{
    _textMeshProUGUI.font = localizedAsset;
    SetDirty();          // ← the font callback triggers a refresh
}
```

The second is business-side text construction. Some screens build one line of text out of several pieces: the business code calls `SetKeyStart()` to clear it, then `SetKeyAppend()` several times to append, and finally `SetKeyEnd()` to wrap up — and `SetKeyEnd()` is where `SetDirty()` lives.

```csharp
public void SetKeyEnd()
{
    SetDirty();          // ← business text construction triggers a refresh
}
```

Neither entry point has any precondition. Whoever arrives first refreshes first.

The refresh method itself isn't long, but every step of it reads data from the localization system.

```csharp
private void SetDirty()
{
    if (_textMeshProUGUI == null)
        _textMeshProUGUI = GetComponent<TextMeshProUGUI>();

    Debug.Log($"{LanguageTaleName} Loaded = {LocalizationSettings.StringDatabase.IsTableLoaded(LanguageTaleName)}");
    Debug.Log($"{TmpFontTaleName} Loaded = {LocalizationSettings.AssetDatabase.IsTableLoaded(TmpFontTaleName)}");

    for (int i = 0; i < Keys.Count; i++)
    {
        tempTranslation = Keys[i].GetLocalizedString();   // ← synchronous translation lookup
        if (tempTranslation.StartsWith("No translation found for"))
            tempTranslation = Keys[i].TableEntryReference.Key;
        content += $"{_lstPrefixString[i]}{tempTranslation}";
    }

    Locale locale = LocalizationSettings.SelectedLocale;   // Arabic and Hebrew need flipping
    bool isRTL = locale != null && (locale.Formatter.ToString() == "ar" || locale.Formatter.ToString() == "he-IL");
    _textMeshProUGUI.text = isRTL ? GetFixedText(content) : content;
    OnUpdateString?.Invoke(content);
}
```

The log stops around those two `Loaded = ...` lines above, which says the refresh did get here and then never ran to the end.

# 3. The Cause

## 3.1 Readiness Hangs on Startup Order Alone

The localization system has a whole initialization sequence: read the settings, load the language, load the tables, load the fonts. The package ships dedicated handles for it — `LocalizationSettings.InitializationOperation` tells you whether initialization has finished, and the language has its own `SelectedLocaleAsync`.

This component waits for neither. `SetDirty()` goes straight at `LocalizationSettings.StringDatabase`, `AssetDatabase` and `SelectedLocale`, assuming all of them are already ready.

In the normal startup path that assumption holds. The font callback can only fire once the localization system has loaded a font, and business text construction normally happens after the screen opens, so both sit behind initialization.

Long-run testing shuffles the order. After a few hundred power cycles, GC, asset reclamation and thread scheduling are all competing for timing, and the font callback or the business call can easily arrive a step early — the system isn't ready yet, and the refresh falls into the gap.

## 3.2 Synchronous Access Turns Waiting Into Blocking

There are two more synchronous calls in this code, and they are more insidious than a null reference.

The first is `IsTableLoaded()`. Reading the implementation in the package, when it isn't given a language it takes `LocalizationSettings.SelectedLocaleAsync.Result`, and `.Result` waits in place while the operation is unfinished.

The second is `Keys[i].GetLocalizedString()`. Internally that is `GetLocalizedStringAsync().WaitForCompletion()`, again treating an async load as a synchronous one: if it hasn't loaded, it waits.

Both run on the main thread, and both sit on the unavoidable path of an interface refresh. When the system is ready, both waits return instantly and nobody notices anything. When it isn't, the main thread is pinned in place waiting for the language to load and the table to load. Addressables needs the main thread to make progress before a load can complete; with the main thread occupied, the thing being waited on may never finish, and eventually the system's InputDispatcher gets no response and reports Input dispatching timed out.

That the field sees an ANR rather than a clean crash is very likely down to this. A crash leaves a call stack and is easy to chase; a freeze leaves one log line stopped half way.

## 3.3 Why the First Fix Didn't Hold

The first fix pointed in the right direction — add a null check — but it was placed wrong. The check went inside a `try` block, while the `Debug.Log` had already touched `StringDatabase` before the check.

```csharp
try
{
    if (LocalizationSettings.StringDatabase == null) { return; }   // ← the check arrives too late
    Debug.Log($"... {LocalizationSettings.StringDatabase.IsTableLoaded(LanguageTaleName)}");
}
```

Access first, check second, which is the same as no check. Once that build shipped, the other vehicle model ran 159 power cycles and relapsed, and only then did the problem surface.

# 4. The Fix

The approach isn't complicated: pull the checks up to the very top of the method and gate layer by layer, in dependency order.

```csharp
private void SetDirty()
{
    // 1. confirm the localization system is up first
    if (LocalizationSettings.StringDatabase == null) { Debug.LogError("StringDatabase is null."); return; }
    if (LocalizationSettings.AssetDatabase == null)   { Debug.LogError("AssetDatabase is null.");   return; }

    // 2. then confirm the component
    if (_textMeshProUGUI == null)
    {
        _textMeshProUGUI = GetComponent<TextMeshProUGUI>();
        if (_textMeshProUGUI == null) { _log.Debug("TextMeshProUGUI not found."); return; }
    }

    // 3. guard the list and every element in it
    if (Keys == null) { _log.Debug("Keys is null."); return; }
    for (int i = 0; i < Keys.Count; i++)
    {
        if (Keys[i] == null) continue;
        ...
    }
}
```

A few details.

The checks have to cover every access point, including code that looks harmless, such as `Debug.Log`. That is exactly where the first round went wrong.

Where the check sits matters more than how many there are. Four layers of checks inside a `try` are barely different from none.

On failure, return immediately; don't keep going. If the system layer isn't ready, the component checks and the data loop after it are meaningless.

Split the logs by level. System not ready goes to `LogError`; missing component or data goes to `Log.Debug`. Digging through logs after a long run, you can tell at a glance whether the system didn't come up or one line of text is simply missing its data.

Both entry points go through `SetDirty()`, so putting the checks at the method entry covers the font callback and business construction at once, without patching each path separately.

# 5. Going Further

## 5.1 Implicit Timing Dependencies Show Up in Long-Run Testing

The root of this problem is one implicit dependency. `LocalizationText` depends on the localization system being ready, but that dependency has no contract — no check, no wait — and rests entirely on the startup sequence happening to initialize the system first. A hundred ordinary runs all pass; a few hundred in a long run produce a failure.

Dependencies like this aren't scarce in a codebase. Singletons, global config, asset tables, service registration — who comes before whom is often written only into the order of the startup code, and into no assertion anywhere. When new code joins, the author sees everyone else using it this way and follows suit.

Spotting them isn't hard. Walk the startup path once and ask two questions of each item: when does this dependency become ready, and who guarantees it. Wherever you can't answer, there is a hazard.

## 5.2 Synchronous Waits Belong in the Main-Thread Budget

`.Result` and `WaitForCompletion()` are blocking on the main thread. A single call looks like a few milliseconds — provided the data is already in memory. When the load hasn't finished, you aren't waiting milliseconds, you're waiting for the whole load.

The criterion reduces to one line: can the call site guarantee the dependency is ready? If it can, go synchronous. If it can't, go asynchronous, or defer the call until after readiness.

The package provides the entry points already. `InitializationOperation` for initialization, `SelectedLocaleAsync` for the language — wait for completion and then refresh the text, and the synchronous wait never happens. That refactor is heavier than a null check, but it removes the risk at the root.

## 5.3 Which Layer Should Carry the Defense

Null-checking at the call site is the least effort, and it's what this codebase picked. The cost is that every access has to remember to do it, and one spot missed puts you back at the starting point.

A more thorough approach is for the system to guarantee its own readiness. Broadcast once initialization finishes; queue refresh requests that arrive early and replay them afterward. The change lands in the framework layer, and business code doesn't have to care about order.

One step further is to replace the synchronous interface with an asynchronous one. The refresh awaits `GetLocalizedStringAsync` and assigns the text in the callback. The main thread can never be held up by a load — the price is rewriting the call chain in async style.

Three paths, rising cost and rising payoff. For a project that runs long-run tests, I'd suggest reaching at least the second.

## 5.4 Long-Run Tests and Cross-Project Regression

A one-in-a-thousand problem can't be caught by regular testing. Power-cycle loops, Monkey, and long stretches of idling — that is the value of those three: they amplify the probability until it's visible.

One step in a fix gets overlooked easily: tracking down the same-origin sites. When one main module is shared by several vehicle models, a pit fixed on one model very likely exists on the others. Vehicle B relapsing at cycle 159 was the reminder — a fix ticket should carry a line requiring the other projects sharing the codebase to verify in step.

# Closing

One null reference, one synchronous wait, and 692 power cycles before it showed its face. The way to stop it is plain: put a check at the method entry.

Write dependency readiness into the code. The startup order may change; the check will not.
