# MTG Cube Builder

[中文说明](README.md) · English

MTG Cube Builder is a local workspace for designing, checking, drafting and refining Magic: The Gathering Cubes. The Windows portable release includes the card snapshot and Forge; no API key is needed for local construction and simulation.

## Getting started

1. Download the Windows x64 portable ZIP from the [releases page](https://github.com/Guangming1356/MTG_Cube_Builder/releases).
2. Extract the entire archive and double-click **启动Cube助手.exe**. The application opens at a local address in your browser.
3. Choose Commander, a conventional Cube, or the MTGO Vintage Cube reference. The Vintage reference deliberately includes powerful cards such as Black Lotus.
4. Configure the draft rules, run draft checks, and inspect the resulting decks. Forge supports three-player Commander and two-player games between decks from a traditional draft pod.

The Vintage reference is the [MTGO October 7, 2026 card list](https://www.mtgo.com/vintage-cube-cardlist), not a new official list. Card data is a dated snapshot and needs updating as new sets or rules appear.

## Evaluation and learning

Drafted decks receive local structural and mana-readiness diagnostics. A conservative adapter includes the targeted-removal metric from [mtg-draft](https://github.com/albertngo1/mtg-draft), MIT licensed, at commit `ac9bc2a8e73ffe0442726d29e087cfcd4a39c4a8`. The adapter scores only recognized removal; other interaction is reported as unclassified. Its values are judgments, not win probabilities. The observed-game learning pipeline uses these features and real Forge outcomes, with held-out validation before a model can be adopted.

## Data and updates

Your decklists, settings, logs and learned models remain local. Download the portable release rather than sharing a used installation folder. Before upgrading, back up your data and extract a new release to a separate directory.

English is the default for a new installation. Select **中文** or **English** in the header to switch the interface and report downloads without an internet connection; your selection is remembered. The catalog combines reviewed translations and offline machine-assisted translations. User-authored text, card names and original Oracle text retain their source language. AI advice requests ask the connected provider to answer in the selected language. Source code and issue discussions are welcome in either Chinese or English.

Draft settings include the number of players and packs, cards per pack, picks per turn, and either passing each pack once or drafting all cards. Random collation is available; seeded packs apply only to the single-pass mode. Automatic drafters currently favor two-color decks and do not model every Vintage combo or player decision.

Commander learning runs after Forge optimization. Traditional drafts check for new training data after each batch of native games. Vintage, Legacy, Modern and Pauper have separate reports and model files. In the report, use **Update draft model** to recheck saved games. A standalone draft without games receives a deck assessment only.

The model estimates early activity, spell frequency and whether a finisher was cast. It does not predict human win rates. Adoption requires independent validation. If no model qualifies, construction keeps the fixed scoring rules. See [Vintage draft behavior](cube_ai/docs/VINTAGE_DRAFT.md) for thresholds and limitations.

In Vintage drafts with combos enabled, the draft report tracks Painter’s Servant and Grindstone. It shows how often both were drafted together, both made the deck, or only one was included. These counts describe deck construction. They do not establish how often a combo resolves during play.

Version 0.2.33 corrects creature type checks for Forest searches, time counters and negative type restrictions. Narrow equipment requirements are still filtered separately. Background learning can now use compatible games from other pools. The feature version changed, so older models must be trained and validated again. Saved matches remain intact.

Version 0.2.34 checks whose creatures actually die before suggesting a sacrifice outlet. Equipment alone no longer triggers that warning. Explicit sacrifice themes still get a full component check.

The quick builder now starts on **Variety**. It favors cards with multiple uses and early picks that keep two color pairs open. See **Draft options** in the audit for sample paths. Switch to **Classic** for more consistent card choices. Saved recipes without a style keep Classic. The official Vintage list stays fixed.

Version 0.2.35 also uses Variety when choosing a commander after a draft. Among closely rated builds with the same colors and spell count, the builder considers complementary cards and early picks. Balanced decks aim for 14 spells costing two or less and protect the last board wipe and up to five finishers already selected. Open the draft test results to see the most frequent commanders and counts of decks without a board wipe or a finisher. These counts use card tags.

Version 0.2.36 raises the priority of a land that can cover both preferred colors in Commander and lowers it for lands outside that identity. The report counts decks with a source for both colors, including fetches. This is a coverage estimate. Some lands need other cards in play. The generator avoids mandatory snow costs unless pinned. Imports stay editable. The automatic builder checks the selected snow lands because the free basic lands are ordinary basics.

Version 0.2.37 counts mass creature answers separately from narrow effects and removal aimed at other permanent types. The first group includes conditional plays such as overload, bounce and responses to attackers. In Commander variety drafts each seat gives a small bonus to its first playable mass answer and lowers the priority of further copies after three. The new card features require a cache rebuild on first use. Train a new model to use the revised features with learning.

Version 0.2.38 adds a winner life review to Commander and traditional Forge reports. After table turn 12 in Commander or turn 8 in traditional games, the review checks life at the start of each winning player's own turns. It highlights the largest qualifying life gap and links to the original log. Incomplete traces and timeouts never count as evidence of a comeback. The generator now recognizes more mass sacrifice effects and avoids known Felidar Guardian loops when infinite combos are disabled. The new card tags require a cache rebuild and retraining older preference models.

Version 0.2.39 helps attacking decks put creatures on the battlefield. Select **Variety · More choices and flexible picks** in Commander. Draft bots lower the priority of Equipment that needs another creature after two picks of that kind, or three in Equipment themes. Combat decks can give a bonus to up to three threats during deck construction. Expand **Creatures and Equipment in finished decks** in the draft test to compare the final colors, excluding commanders.

Version 0.2.40 gives early commander picks a chance when their actual deck supports them. Commander **Variety** considers close alternatives in the same colors with the same number of spells. It favors supported builds for Equipment commanders. Check **Support for Equipment commanders** in a draft test for decks with fewer than three relevant pieces. The panel appears only for recognized commanders. A warning is a prompt to review the build. The underlying rule still allows you to play the deck.

Version 0.2.41 reuses static card scores across tables within a batch. Dynamic pick bonuses still update after every pick. Commander Variety keeps a tighter rating window when an Equipment commander would displace a general-purpose leader.

Version 0.2.42 counts each X as 1 when estimating early plays. Balanced decks can use their remaining swaps to add affordable spells while retaining interaction, board wipes and finishers. The draft test shows the average per deck. The exported audit names examples excluded from the early count.

Version 0.2.43 adds an Opening actions table to Forge results and both reports. Compare the share of seats that cast a spell on their first two turns with the share that attacked by their fifth turn. The counts use final deck colors. Each batch reuses card checks and roles to speed up repeated drafts.

Version 0.2.44 shows who actually went first in Commander and Vintage. In three-player cross-play, the optimizer checks that a candidate still leads after giving equal weight to games started by each of the three decks. The Forge results and the exported reports explain how the check works.

Version 0.2.45 counts cards used through activated abilities in Forge feedback, including cycling. A card earns usage credit once per game even if it was both activated and cast. The opening summary shows how often each color group acted during the first four complete turn cycles, including spells on other players’ turns.

Version 0.2.46 adds an experimental Forge compatibility option. It lets the AI try ten previously restricted nonland cards, including Faithless Looting and Beast Within. Reports flag other restricted cards in your Cube so that low usage is easier to interpret. Automatic mode stays the default.
