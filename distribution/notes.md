## 0.2.41 — Faster repeated drafts and a closer check on commander swaps

- Draft tests and candidate searches reuse the fixed part of card scores within a batch. Each seat still adjusts for the changing curve, lands, commanders, Equipment and board wipes after each pick. A comparison of 180 three-player drafts produced identical packs, decks and random states with the cache on or off.
- In six alternating runs of 100 tables, with 40 sample hands per deck, median draft and deck-building CPU time fell by 21% on the test machine. Forge games were timed separately.
- In 22 paired, deliberately targeted Forge games, the red-white seat won 7 games with the older strategy and 2 with the broader Equipment swaps of 0.2.40. Having enough pieces alone was a poor signal in this sample. When a specialist is among the options, the assistant now keeps a tighter score window around a supported leader. The six-Cube test still used 147 commanders in 1,800 decks, compared with 132 in 0.2.39.

Extract the Windows x64 ZIP and double-click **启动Cube助手.exe**. English is the default. Keep your old data folder.

## 0.2.41 加快连续轮抓，收紧装备指挥官换将条件

- 轮抓测试和候选搜索在同一批次内复用固定的单牌评分。每个座位在抓牌后仍会根据曲线、地、指挥官、装备和扫场重新调整优先级。开关缓存对照 180 桌，牌包、成牌和随机数状态完全一致。
- 本机交替测试六轮，每轮 100 桌，每副牌模拟 40 手牌，轮抓和组牌的 CPU 时间中位数下降约 21%。Forge 实战另计。
- 专门选出发生装备换将的牌桌，22 对有效对局中，红白座位从旧策略的 7 胜降到 0.2.40 的 2 胜。只看配合牌张数容易高估这类牌组。现在候选中有装备指挥官时，若原方案有配合，所有备选都要满足更严格的评分要求。六套 Cube 共 1,800 副成牌，仍用到 147 位指挥官，0.2.39 为 132 位。

解压完整 Windows x64 压缩包，双击 **启动Cube助手.exe**。新安装默认英文，可切换中文。请保留存有个人数据的旧文件夹。
