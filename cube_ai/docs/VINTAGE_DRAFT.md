# Vintage draft behavior / Vintage 轮抽行为

The official 540-card reference uses an offline pick-priority prior from the
[CubeCobra public card export](https://cubecobra-public.s3.amazonaws.com/export/simpleCardDict.json)
(source updated 2026-11-11, retrieved 2026-11-24). It covers 522 cards after
resolving double-faced card names. These are site-wide Cube draft-pick Elo
values, not Vintage-specific game results. Cards without a value keep the
project's existing heuristic. The bounded blend applies only to classic drafts
with Vintage legality; Commander and other formats retain their old scoring.

Traditional decks use casting-color requirements rather than Commander color
identity. Hybrid and life-payment choices are considered. The readiness model
still estimates individual mana payments and does not simulate game effects.
Simple sacrifice-to-fetch-a-basic lands count as fixing. Classic decks may
include up to two unrestricted colorless utility lands while reserving the
remaining land slots for colored sources and basics. This is a heuristic; the
model does not simulate restricted mana, enters-tapped timing, depletion of
fetch targets, or the value of an unpayable off-color activated ability.

For a reproducible local diagnostic, 20 fixed-seed eight-player reference
drafts (160 decks) were compared with the previous published draft code. The
old/new runs both built 160 decks. Of opened cards, Black Lotus appeared in
2/14 versus 14/14 decks and Ancestral Recall in 0/13 versus 13/13. These are
small structural observations of one scripted drafter, not human pick rates,
game outcomes, or proof of a stronger deck. The prior and color/land changes were
applied together, so these results do not isolate either change's effect.

Traditional draft pods can now run native Forge Draft games in two-player
pairings with 40-card decks and 20 starting life. The isolated process backend
is used because the resident bridge currently supports Commander only. The
same pair plays from both starting seats. Unsupported drafted decks are kept
unchanged; only pairings involving them are skipped and counted. These games do
not train the three-player Commander model. Vintage games have a separate training
and validation pipeline.

On 2026-11-24, one fixed-seed eight-player Vintage pod was drafted and all
eight 40-card decks played in four pairs with reversed starting order. All
eight Forge games ended normally, and their saved winner records matched the
native logs. This is an integration check, not evidence of balanced colors or
human win rates; additional independent pods are needed for evaluation.

默认英文；轮抽报告会说明评级覆盖数量和局限。上述对照只是自动组牌的
结构观察，不能证明胜率或娱乐性。传统轮抽已接入 Forge 两人对局，并按赛制分别训练。

## Learning from completed games / 实战学习

After new two-player games, the assistant checks the Cube snapshot, submitted
deck files, game command, engine fingerprint and native result logs. Only the
two players in each game contribute observations. A player cycle lasts from
one turn start to the next. Four complete cycles require both players to
reach their fifth turn. Excluding shorter games can underrepresent fast decks.
Cached games, duplicates, engine errors and timeouts do not provide new labels.

Vintage, Legacy, Modern and Pauper use separate models. Entire pods, highly
similar pools and repeated decks stay together in train, validation or test.
The adoption checks require at least 500 eligible games, 100 distinct draft
groups, 20 test groups and three independent test sources. The candidate must
reduce mean squared error by at least 3% against the stronger baseline, improve
early activity prediction and pass the source-level bootstrap check. Until
then, the previous compatible model or fixed scoring remains in use.

A validated model can compare two legal builds over eight draft pods each
with matched seeds. Switching requires predicted early activity to improve
by more than one percentage point. This is a design heuristic. The outcome
of this selection still needs independent playtesting. Standalone drafts
provide deck diagnostics and do not generate game labels.

新增两人实战后，程序核对牌池、导出的牌组、启动参数、引擎版本与原始日志。
每局只计实际出场的两位玩家。两人均需开始第五个回合，才能观测前四个完整
周期。行动包括施放、主动异能与宣攻。短局会被排除，可能低估快攻的表现。
同桌、相近牌池和重复牌组不会跨越训练、验证、测试集。

各赛制分别保存模型。采用新模型至少需要 500 局有效对局、100 组轮抽、20 组
测试轮抽及 3 个独立测试来源。均方误差需比更强的简单基准降低至少 3%，且
前期行动预测更准并通过按来源重抽样的检查。未达标时保留兼容旧模型或固定评分。
模型通过验证后，两套合规构筑各用相同种子轮抽八桌。只有预测前期行动率提高
超过一个百分点，才考虑采用备选方案。该阈值是设计选择，效果仍需独立实战检验。
单独轮抽只产生组牌评估，不会产生虚构的胜负样本。
