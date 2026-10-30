---
title: "座舱3D HMI 开发框架：Controller 的职责与规整"
date: 2026-09-29
series: framework
no: 
status: published
visibility: public
wechat_url: ""
---

> Model 和 Command 都有了介绍，Controller 还没有单独写过。看了下工程，这里面和控制器有关的类非常多，其中实现 `IController` 的文件有上百个。控制器是用得最广的，但却又是最不好写的。

日夜切换控制器、充放电UI控制器、座椅上的按钮和进度条控制器、AI 数字人的动作控制器、SR 的泊车控制器、地图渲染器......等等，都是控制器。有的控制器继承了 IController 接口，有的没有。所以可以说，在当前的框架中，对控制器的管理是比较松的。

# 接口定义

 `IController` 的定义范围比较少：

```csharp
public interface IController :
    ICanSendCommand,    // 能发命令
    ICanGetModel,       // 能读 Model
    ICanRegisterEvent,  // 能收事件
    ICanSendQuery       // 能发查询
{
}
```

可以看到，这里没有归属声明 `IBelongToArchitecture` ，而 Model、Command、Query 的接口都有这一项。并且，这里也没有为控制器做抽象类。框架对于控制器处于几乎不感知的状态。

`IController` 只是四个能力接口的打包，C# 层面完全可以按需单独实现其中的一个或两个。只读数据的类实现 `ICanGetModel` 就够，一样能用 `GetModel` 扩展方法。全量实现 `IController` 是业务图省事的写法，不是框架的强制要求。

# 为什么不做中心类

MVC 的一般理解中 Controller 是中心类，收集输入、变化数据、驱动视图都归它管。而这种方式肯定太重了，会变成脆弱的千行大类，修改变得极为困难。如果每个模块各自维护一个中心 Controller 来分担压力，我觉得也不过是五十步笑百步。而且，中心类需要生命周期管理，注册、初始化、销毁、依赖注入，每一样都会是框架和业务的双重负担。

所以这个设计是刻意的，目的就是实现一个宽松的业务开发环境，只做接口的一点点约束。

# 实现方式

日夜切换作为例子：

```csharp
public class DayNightSwitch : MonoBehaviour, IController
{
    void OnEnable()
    {
        App.Event.Register(DayNightChangedEventArgs.EventId, OnDayNightChanged);
    }

    void OnDisable()
    {
        App.Event.UnRegister(DayNightChangedEventArgs.EventId, OnDayNightChanged);
    }

    private void OnDayNightChanged(object sender, DayNightChangedEventArgs e)
    {
        // 收到切换事件，刷新自己的显示
    }

    public void OnSwitchClicked()
    {
        this.SendCommand(new SwitchDayNightCommand());   // 改状态交给命令
    }
}
```

这个组件的运行流程是四段，表现的是典型的控制器角色：

*[配图见公众号原文]*

# 控制器分类

**第一类**：**界面状态控制** 

数量最大。比如日夜切换开关、充电界面的进度和电压显示、车控按钮、座椅调节的按钮与进度条，控的都是界面元素的显隐、颜色和外观，随数据变化刷新。

**第二类：车身部件控制**

车门、引擎盖、车灯、轮毂、座椅等车模部件的动画与表现，充电枪和充电特效也归这类。控制对象是 3D 场景中的实体部件。

**第三类：场景与环境控制**

天空盒、反射、后处理、雾效、灯光设置，控的是场景全局的表现参数，不针对单个对象。

**第四类：通道与调试**

UDP 单播通道、调试面板。数量比较少，偏向基础工具而非业务。

**第五类：状态流转（已弃用）**

早前给状态机留过控制器的位置，FSM 的状态类曾经也实现 IController，在状态停留和切换时收发命令。但后来觉得，状态机应该收敛为一套自己的控制类，不应该被IController弄得更杂乱，所以就弃用了。

# 与纯 MonoBehaviour 的区别

不实现 `IController`、只做普通 `MonoBehaviour` 也行。区别集中在两点：

- 一是能力入口，实现后 this.SendCommand、this.GetModel、this.RegisterEvent、this.SendQuery 四组扩展方法直接可用，不实现就只能走 App.Event、App.MVC 的全局入口；
- 二是语义可识别，实现接口等于在代码里声明这个组件参与业务编排，普通 MonoBehaviour 则看不出是纯视觉组件还是写着业务逻辑。

IController 不改变组件的运行方式，改变的是它能调用的框架入口，以及它在代码库里的可识别性。

# 改造想法

如果想要稍微收敛一下，不要完全失控，能不能做点什么？

第一，目录与命名约定，把 `IController` 实现类归档到各模块的目录，部分模块已经在这么做了。

第二，事件订阅成对检查，订阅与退订集中在 `OnEnable` 和 `OnDisable` 成对出现。这个就是一条规矩，也可以写个 Editor 校验脚本去扫描，目的就是让控制器更规整。

第三，如果出现了一些重复的控制器，可以抽象出 AbstractController 基类。这个就具体业务具体分析了。

目前就想到这些也许是有价值的动作。

# 结语

这篇讲完之后，MVC 就到这儿了。后面计划是讲一讲 Service 类相关的设计。看看资源模块、UI 还有实体这些类。

