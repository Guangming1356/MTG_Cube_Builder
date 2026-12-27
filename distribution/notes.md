## 0.2.44 — Who actually went first?

- The Forge results and exported reports show who took turn one in Commander and Vintage. The table groups starts by final deck colors. Reused games are read from the original log. An unknown start stays unknown.
- In one 20-game cross-play sample, the old deck started 10 games, the new deck 2 and the reference deck 8. Rotating seats alone did not balance first turns.
- The optimizer now checks both the original result and a second comparison that gives each starting role one third of the weight. Within a role, each draft pod counts once. The new check needs at least 6 distinct pods per role, known starts in at least 90% of completed games and a 95% interval entirely above zero for the new deck’s lead. It resamples whole draft pods.
- A separate experiment added cheap creatures to some decks. In the holdout, the changed deck attacked by turn five in 17 of 30 games versus 18 before. The deck builder keeps its existing choices.

Extract the full Windows x64 ZIP and double-click **启动Cube助手.exe**. New installations start in English. Keep your previous folder for personal data.

## 0.2.44 — 看清实际先手

- 指挥官与 Vintage 的 Forge 结果页和导出报告均可查看每局先手，并按最终色组汇总。复用对局时重新读取原始日志，无法确认的先手单独列出。
- 一组 20 局交叉测试中，旧版先手 10 次，新版 2 次，固定对手 8 次。轮换座位仍可能出现先手不均。
- 优化器保留原有比较，并将三种先手情况各按三分之一再算一次。同一先手情况下，每个原轮抓桌只占一票。每种先手至少覆盖 6 桌，至少 90% 的已完成对局可确认先手，且按整桌重采样估计的新版优势 95% 区间下限高于零，才通过新增检查。
- 另一次实验给部分牌组补了低费生物。留出测试中，调整的牌组在自己前五回合进攻的局数从 30 局中的 18 局降到 17 局。本版沿用原组牌策略。

解压完整 Windows x64 压缩包，双击 **启动Cube助手.exe**。新安装默认英文，可切换中文。请保留存有个人数据的原文件夹。
