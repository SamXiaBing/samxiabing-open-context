---
title: "座舱3D HMI稳定性：本地化时序竞争导致的开机 ANR"
date: 2026-11-09
series: stability
no: 
status: published
visibility: public
wechat_url: ""
---

> 开关机跑到第 692 次，出现一次 ANR。日志停在本地化文本的刷新上。换到共用这套主模块的另一个车型，第 159 次又复发。平时怎么操作都碰不到。

---

# 一、现象

先看这组数字。车型 A 开关机 692 次，出现 1 次 ANR。修复后上线，车型 B 开关机 159 次，同一个问题复发。两个车型共用一套主模块，第二次算不上新问题。

现场的共同点是日志的最后一屏。ANR 发生时，输出停在本地化文本刷新的那几行，后面什么都没有。

这类问题在功能测试里不会出现。日常使用、单次开关机、十几次循环，都正常。原因不复杂，出现概率低，要靠次数去撞。

# 二、定位

出问题的组件是 `LocalizationText`，挂在需要显示本地化文本的控件上。它继承自 `LocalizedAssetEvent`，文本用的字体本身也是本地化资产，切语言时由本地化系统回调过来。

这个组件有两条入口，最后都落到同一个刷新方法 `SetDirty()`。

第一条是字体回调。本地化系统把对应语言的 TMP 字体发下来时调用 `UpdateAsset()`，换完字体接着刷新文本。

```csharp
protected override void UpdateAsset(TMP_FontAsset localizedAsset)
{
    _textMeshProUGUI.font = localizedAsset;
    SetDirty();          // ← 字体回调触发刷新
}
```

第二条是业务侧构造文本。有的界面一条文本由几段拼起来，业务先 `SetKeyStart()` 清空，再多次 `SetKeyAppend()` 追加，最后 `SetKeyEnd()` 收尾，而 `SetKeyEnd()` 里就是 `SetDirty()`。

```csharp
public void SetKeyEnd()
{
    SetDirty();          // ← 业务构造文本触发刷新
}
```

两条入口都没有前置条件，谁先到谁先刷。

刷新方法本身不长，但每一步都在用本地化系统的数据。

```csharp
private void SetDirty()
{
    if (_textMeshProUGUI == null)
        _textMeshProUGUI = GetComponent<TextMeshProUGUI>();

    Debug.Log($"{LanguageTaleName} Loaded = {LocalizationSettings.StringDatabase.IsTableLoaded(LanguageTaleName)}");
    Debug.Log($"{TmpFontTaleName} Loaded = {LocalizationSettings.AssetDatabase.IsTableLoaded(TmpFontTaleName)}");

    for (int i = 0; i < Keys.Count; i++)
    {
        tempTranslation = Keys[i].GetLocalizedString();   // ← 同步取翻译
        if (tempTranslation.StartsWith("No translation found for"))
            tempTranslation = Keys[i].TableEntryReference.Key;
        content += $"{_lstPrefixString[i]}{tempTranslation}";
    }

    Locale locale = LocalizationSettings.SelectedLocale;   // 阿拉伯语、希伯来语要翻转
    bool isRTL = locale != null && (locale.Formatter.ToString() == "ar" || locale.Formatter.ToString() == "he-IL");
    _textMeshProUGUI.text = isRTL ? GetFixedText(content) : content;
    OnUpdateString?.Invoke(content);
}
```

日志停在上面两行 `Loaded = ...` 附近，说明刷新确实执行到了这里，之后没走完。

# 三、原因

## 3.1 就绪只靠启动顺序

本地化系统有一整套初始化，读设置、加载语言、加载表、加载字体。包里有专门的句柄 `LocalizationSettings.InitializationOperation` 可以判断初始化是否完成，语言单独还有 `SelectedLocaleAsync`。

这个组件没有等它们。`SetDirty()` 上来直接读 `LocalizationSettings.StringDatabase`、`AssetDatabase`、`SelectedLocale`，默认这些都已经准备好。

正常启动流程里，这个假设成立。字体回调要等本地化系统把字体加载出来才会发，业务构造文本一般也在界面打开之后，两者都排在初始化后面。

长测把顺序打乱。开关机几百次之后，GC、资源回收、线程调度都在抢时序，字体回调或者业务调用完全可能早一步到，系统还没准备好，刷新就踩空。

## 3.2 同步访问把等待变成阻塞

这段代码里还有两处同步调用，问题比空引用更隐蔽。

第一处是 `IsTableLoaded()`。翻包里的实现能看到，不传语言时它会取 `LocalizationSettings.SelectedLocaleAsync.Result`，而 `.Result` 在操作没完成时会原地等。

第二处是 `Keys[i].GetLocalizedString()`。它内部是 `GetLocalizedStringAsync().WaitForCompletion()`，同样把异步加载当同步用，没加载完就等。

这两句都跑在主线程上，属于界面刷新的必经之路。系统就绪时，两个等待都是瞬间返回，谁也看不出问题。没就绪时，主线程就被按在原地，等语言加载、等表加载。Addressables 的加载完成要靠主线程推进，主线程被占着，等的对象可能一直不结束，最后系统的 InputDispatcher 等不到响应，报 Input dispatching timed out。

现场表现为 ANR 而不是一次干净的崩溃，原因大概率在这里。崩溃有调用栈，好查；卡死只留一行日志停在半截。

## 3.3 第一轮修复为什么没挡住

第一轮修复的方向是对的，把空检查补上，位置放错了。检查写在了 `try` 块里，而 `Debug.Log` 在检查之前就已经访问了 `StringDatabase`。

```csharp
try
{
    if (LocalizationSettings.StringDatabase == null) { return; }   // ← 检查来晚了
    Debug.Log($"... {LocalizationSettings.StringDatabase.IsTableLoaded(LanguageTaleName)}");
}
```

访问在前，检查在后，等于没检查。这个版本上线后，另一个车型跑了 159 次开关机又复发，问题才暴露出来。

# 四、解决方案

做法不复杂，把检查提到方法入口最前面，按依赖顺序一层一层往下拦。

```csharp
private void SetDirty()
{
    // ① 先确认本地化系统
    if (LocalizationSettings.StringDatabase == null) { Debug.LogError("StringDatabase is null."); return; }
    if (LocalizationSettings.AssetDatabase == null)   { Debug.LogError("AssetDatabase is null.");   return; }

    // ② 再确认组件
    if (_textMeshProUGUI == null)
    {
        _textMeshProUGUI = GetComponent<TextMeshProUGUI>();
        if (_textMeshProUGUI == null) { _log.Debug("TextMeshProUGUI not found."); return; }
    }

    // ③ 列表和每个元素都要防
    if (Keys == null) { _log.Debug("Keys is null."); return; }
    for (int i = 0; i < Keys.Count; i++)
    {
        if (Keys[i] == null) continue;
        ...
    }
}
```

几个细节。

检查要覆盖所有访问点，包括 `Debug.Log` 这种看起来无害的代码。第一轮出问题就出在这里。

检查的位置比数量重要。四层检查写在 `try` 里面，和没写差别不大。

失败要快速返回，不要继续往下走。系统层没就绪，后面的组件检查和数据循环都没有意义。

日志按级别分开。系统没就绪记 `LogError`，组件和数据缺失记 `Log.Debug`。长测之后翻日志，一眼能看出是系统没起来，还是某条文本的数据配漏了。

两条入口都走 `SetDirty()`，检查加在方法入口，等于同时覆盖字体回调和业务构造两条路径，不用各改一遍。

# 五、扩展

## 5.1 隐式时序依赖最容易在长测里出问题

这个问题的根源是一条隐式依赖。`LocalizationText` 依赖本地化系统就绪，但这个依赖没有契约，没有检查、没有等待，全靠启动流程恰好先初始化系统。平时跑一百次都对，长测几百次就出错。

工程里这类依赖不少。单例、全局配置、资源表、服务注册，谁先谁后往往只写在启动代码的顺序里，没写进任何断言。新代码接进来的时候，作者看到别人这么用，也就跟着这么用了。

识别方法不复杂。启动阶段的代码过一遍，逐个问两个问题。这个依赖什么时候就绪，由谁保证。答不上来的地方，就是隐患。

## 5.2 同步等待要算进主线程预算

`.Result` 和 `WaitForCompletion()` 在主线程上就是阻塞。单次调用看起来只要几毫秒，前提是数据已经在内存里。没加载完的时候，等的不是几毫秒，是整个加载过程。

判断标准可以简化为一句。调用点能不能保证依赖已经就绪。能保证就用同步，保证不了就用异步，或者把调用推迟到就绪之后。

包本身给了现成的入口。初始化用 `InitializationOperation`，语言用 `SelectedLocaleAsync`，等到完成再刷文本，同步等待就不会发生。这层改造比判空重，但能从根上消除风险。

## 5.3 防御放在哪一层

调用点判空是最省事的做法，也是这次工程里选的。代价是每一处访问都要记得写，漏一处就回到原点。

更彻底的做法是系统自己保证就绪。初始化完成后统一广播，未就绪的刷新请求排队，就绪后重放。改动落在框架层，业务代码不用关心顺序。

再进一步是把同步接口换成异步。刷新改成等 `GetLocalizedStringAsync`，回调里再赋文本。主线程永远不会被加载卡住，代价是调用链要改成异步写法。

三条路的成本递增，收益也递增。跑长测的项目，建议至少做到第二条。

## 5.4 长测与跨项目回归

概率千分之一的问题，常规测试测不出来。开关机循环、Monkey、长时间空转，这三种测试的价值就在这里，它们负责把概率放大到能看见。

修复有一个容易被忽略的动作，同源排查。一套主模块被多个车型共用，一个车型修好的坑，其他车型大概率也有。这次车型 B 的 159 次复发就是提醒，修复单上应该带一项，共用代码库的其他项目同步验证。

# 结语

一个空引用，一次同步等待，692 次开关机才露头。挡住它的办法很朴素，在方法入口加一道检查。

把依赖就绪写进代码里。启动顺序可能变，检查不会。
