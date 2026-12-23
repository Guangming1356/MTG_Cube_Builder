## 0.2.38 — Find close games in Forge

- Open the Forge results to see how often winners trailed on life, then follow the highlighted game link to its original log. The review uses the winner’s turn starts after table turn 12 in Commander or 8 in traditional games. It counts gaps of at least 15 or 8 life and lows of 10 or 5 life, respectively. Counts can overlap. Life alone cannot establish board advantage.
- The assistant recognizes group sacrifice effects on cards such as Living Death and Single Combat. When infinite combos are disabled, it avoids pairing Felidar Guardian with Wispweaver Angel, Restoration Angel or Saheeli Rai.
- A real timeout contained repeated blink triggers. Timed-out games stay out of win rates and training even if the log ends with a winner. The diagnostic flags repeated mutual targeting in timed-out games.

Extract the Windows x64 ZIP and double-click **启动Cube助手.exe**. New installations start in English. Keep older folders that contain your data. The card cache rebuilds on first use. Retrain older preference models for the new tags.

## 0.2.38 复盘低血量获胜的对局

- 在 Forge 结果中查看胜者曾经落后的局数，点击重点对局打开原始日志。按胜者自己的回合开始时统计。指挥官从全桌第 12 回合结束后开始，观察落后至少 15 点和剩余不超过 10 点的情况。传统双人从第 8 回合结束后开始，门槛分别为 8 点和 5 点。两项可以重叠，血量只能反映部分局势。
- 补充 Living Death、Single Combat 等群体牺牲效果。关闭无限组合时，构筑会避免将 Felidar Guardian 与 Wispweaver Angel、Restoration Angel 或 Saheeli Rai 配在一起。
- Forge 实测发现离场再进场的反复触发。诊断会提示超时局中的双向反复指定。即便日志最后出现胜者，超时局仍不纳入胜率和训练。

解压完整 Windows x64 压缩包，双击 **启动Cube助手.exe**。新安装默认英文，可切换中文。请保留存有个人数据的旧文件夹。首次使用会重建牌库缓存，旧偏好模型需重新训练。
