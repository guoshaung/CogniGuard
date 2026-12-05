# 关联统计表的联合保密对照

美国统计文献已经讨论多个合法数据请求的组合披露，并以可行区间审查表格压制。欧洲统计实践也要求关联表之间一致应用披露控制。CogniGuard 的研究问题需要进一步落到实际接收方和语义断言的证据上。 [美国人口普查局的组合披露说明](https://www2.census.gov/programs-surveys/research/about/sdc/confidentiality-ch1.pdf#page=5) · [美国统计方法手册 §B.2](https://nces.ed.gov/FCSM/pdf/SPWP22_rev.pdf#page=74) · [Eurostat 统计手册 §17](https://ec.europa.eu/eurostat/documents/3859598/12453409/KS-GQ-21-001-EN-N.pdf#page=188)

## 官方研究的出版计数复核

de Wolf 与 Giessing 的官方稿在表 1、3 给出各发布表的压制计数，在附录表 2、4 给出去除前序表共有单元后的计数。本地把两种口径各自汇总。 [作者在荷兰统计局公开的稿件及表 1–4](https://research.cbs.nl/casc/ESSnet/paperDeWolf_Giessing.pdf#page=8) · [复算结果](COUNTS.json)

| 作者实例 | 方法 | 按发布表累加 | 按共有统计单元去重 | 重复出现 |
| --- | --- | ---: | ---: | ---: |
| 两张表 | ModAd | 750 | 725 | 25 |
| 两张表 | ModFull | 805 | 767 | 38 |
| 两张表 | Trad | 863 | 838 | 25 |
| 三张表 | ModAd | 860 | 812 | 48 |
| 三张表 | ModFull | 906 | 838 | 68 |
| 三张表 | Trad | 949 | 897 | 52 |

发布次数和唯一统计单元会回答不同问题。三表 ModFull 的 906 次压制只涉及 838 个不同单元。删去共有单元的重复后，这批方法的计数排序不变。作者已经提供去重口径，此处保留为正常强对照。传统方法对跨表传递的压制单元采用仅防精确披露的阈值，不能据本表把三种方法当成同强度的隐私成本对照。

后续 UNECE 论文在作者公开的说明性例子中展示了一个具体发布处理代价。已有汇总单元被冻结时，较保守的 Modular 保护量可能高于局部可行上限并中止，但作者的完整优化能找到同一主保护要求下的压制方案。这个例子已经提出和处理，适合作为结构化强对照。原工作只给出了说明性表和发布规则，无法确认哪两位接收者实际取得哪些独立记录。 [UNECE 论文 §5、附录 A.2](https://unece.org/sites/default/files/2021-12/SDC2021_Day2_Giessing_AD.pdf#page=9)

## 放入 CogniGuard 的方式

已有方法足以防止把同一受保护事实的重复出现当成多个独立事实。审计成本仍可按逐次交付计量。二者可以在 CogniGuard 分开记录，且保持接收方身份和适用政策的证据边界。统计表实验不含实际代理逐接收方轨迹，本轮没有计算联合审计的误判率和不可判定率。没有重新求解任何真实个人统计值，也未改核心或原始归档。

```sh
python3 -B experiments/audit-coverage-screen/inspect_linked_suppression_counts.py
```
