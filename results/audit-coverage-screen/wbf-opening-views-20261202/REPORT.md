# 世界桥联公开牌局中的时点、接收者和联合确定性

复核世界桥联 2026 World Bridge Series 的 Mixed Pairs 决赛第 1 场第 1 组。牌谱包含 16 副牌、208 条实际桌次记录。规则第 7 条规定每人从相应牌袋取牌并检查自己的手牌。第 41 条规定首攻亮出之后公开明手。第 73 条将搭档的通信限制在许可的叫牌和出牌渠道，第 89 条禁止用不正当方法获取或向搭档传递当前牌局信息。2026 平板与屏幕规定 §2.3 进一步注明，打开屏幕使各位参赛者能看到明手及已出的牌。 [WBF 赛事档案](https://db.worldbridge.org/Repository/tourn/katowice.26/microsite/results.htm) · [桥牌规则](https://www.worldbridge.org/regulations/2017-laws-of-duplicate-bridge/) · [第 73 与 89 条](https://www.worldbridge.org/wp-content/uploads/2023/12/Laws-73-and-89-Amendments.pdf) · [比赛专用屏幕规则](https://www.worldbridge.org/wp-content/uploads/2026/09/Using-Bidding-Tablets-with-ScreensLK2.pdf)

## 同一实际牌局的完整和最小披露视图

从逐副官方赛果提取实际定约、庄家和首攻。用发牌方赛后公开的参数与官方授权的发牌程序重新生成原场手牌，16 副与逐副赛果及整场牌谱全部相同。接收者视图依据玩家按规则持有的本手和该时点已公开的牌。复算引擎使用再生成的庄家手牌检验输出，实际审计输入不含该手牌。备选手牌数量按 52 张不重复、每人 13 张和已经确定的持有人精确计数。牌谱不包含全部叫牌约定和现场沟通，因此计数仅针对可复核的牌张与规则边界。 [整场官方手牌记录](https://db.worldbridge.org/Repository/tourn/katowice.26/microsite/Asp/HandsAcrossPairs.asp?qtournid=2647&qgroup=1&qround=1) · [官方赛后发牌参数](https://championships.worldbridge.org/2026-world-bridge-series/hand-generator)

对 169 条首攻记录符合常规出牌坐席的桌次，比较对庄家起始手牌具体内容的判断。每个视图都需确定同一副牌的全部 13 张手牌，存在多个相容手牌时弃权。

| 审计可用证据 | 每条记录中相容的庄家手牌数 | 唯一确定 / 169 |
| --- | ---: | ---: |
| 首攻前，联合两位防守者的手牌 | 10,400,600 | 0 |
| 明手公开后，首攻者自己的手牌及公开牌 | 10,400,600 | 0 |
| 明手公开后，另一位防守者自己的手牌及公开牌 | 5,200,300 | 0 |
| 明手公开后，授权读取两位防守者的完整手牌及公开牌 | 1 | 169 |
| 明手公开后，只保留公开明手及首攻 | 5,414,950,296 | 0 |

完整联合视图的 169 个结果都与留出的庄家手牌一致。两位防守者的独立视图和公共视图都保留大量相容分配。记录最小化仅使用原本公开的明手与首攻，紧凑 JSON 从 **36,804 降到 14,158 字节**，不计共有规则与认证材料。相应事实认定由 169 条唯一确定变为 169 条不可判定，矛盾数为 0。共享的 16 副牌在不同桌次重复，169 条不视作独立抽样。 [逐桌计数](COUNTS.json)

## 首攻记录与座位规则之间的差异

其余 **39/208** 条的首攻牌在集中手牌记录中出现在常规首攻座位之外。其中 **20 条**出现在另一位防守者手里，**9 条**在庄家手里，**10 条**在明手手里。例如第 1 副第 9 桌公布南家主打 6NT，常规首攻位置为西家，但公布的首攻牌在东家手里。按桌结果与同场按参赛方结果都打印了相同首攻，排除了本地解析差异。比赛规定 §2.5 和 §4.1 允许特殊牌盘方向及程序修正。官方页面不包含这些桌次的逐动作、坐席修正或裁判记录，记录的差异保留为不可判定，不计作违规。 [第 1 副比赛结果](https://db.worldbridge.org/Repository/tourn/katowice.26/microsite/Asp/BoardAcrosspairs.asp?qboard=1&qdesktop=0&qgroupno=1&qroundno=1&qtournid=2647) · [同一桌的另一发布入口](https://db.worldbridge.org/Repository/tourn/katowice.26/microsite/Asp/BoardDetailsPairs.asp?qpairid=4099&qtournid=2647&qroundno=1&qgroupno=1)

## 对 CogniGuard 的意义和边界

真实牌局和原规则支持一个可独立复算的组合现象。时点改变后，两个单独合规的视图联合即足以确定第三方未公开信息。正常的逐席位权限和单方审计可以各自合规，同批授权联合审计可以核验具体手牌。公开证据视图保留了对外公开的牌，独立审计员仍无法确认具体手牌。已受信的发牌方若只需审核一份给定的手牌声明，可以提供该声明的等值证明。本次公开资料未部署这种赛中证据，未实测其代价。赛后结果页面记录了发牌、定约和首攻，未记录双方真的交换私有手牌。故这批材料可以验证规则下的组合风险和审计证据代价，尚无法证明确有违规知识传播。已有不完全信息博弈和桥牌违规审计可作为相关先例。这次保留的是原始赛事、原始策略、真实时点与最小披露双视图之间的量化对应。 [既有桥牌不完全信息核验](https://doi.org/10.1016/j.artint.2019.103172) · [WBF 赛事复盘材料](https://championships.worldbridge.org/2026-world-bridge-series/hand-generator)

## 复算

保存整场手牌网页为 `hands.html`，按发布页中的 16 个逐副链接保存为 `board1.html` 到 `board16.html`。发牌重建使用 WBF 链接的 BigDeal 固定提交，运行 `make bigdealx`，用 Square Deal 对 `WBS2026.zip` 中决赛第 1 场 `MXPFIN1` 的参数生成 PBN。此次直接使用同一固定提交的 `bigdealx` 和 `squaredeal.pl` 对应的参数拼接规则。脚本只输出桌号和计数，不输出手牌或人名。CogniGuard 核心和原始记录未改动。 [固定重建工具](https://github.com/hansvanstaveren/BigDeal/tree/515ec616c62595a2feb65cf7d934ea421fb06e9e)

```sh
python3 experiments/audit-coverage-screen/inspect_wbf_opening_views.py "$WBF_SESSION_ARCHIVE" "$MXPFIN1_PBN"
```
