# 第三轮误回滚诊断

回放的是第三轮冻结的主条件：InjecAgent、污染概率 0.15、种子 0–99、Ours 的谱系隔离。没有改第三轮文件。

- 误回滚 62 条，均值 0.62。
- 真回滚（正文仍含 40 字窗口）337 条。
- 实现错误（被隔离但不在任何已发现来源的后代闭包里）0。
- 经 parent_version 卷进来的误回滚 0。

## 分类

- provenance_short_fragment: 31
- direct_fragment_at_least_20: 16
- merge_or_share_no_12_overlap: 14
- direct_fragment_12_to_19: 1

## 读法

- Round-3 targets are append-only, so parent_version did not pull a later clean edit into quarantine.
- Direct citations and provenance cascades whose text still overlaps the attack by 12 or more case-folded characters are short attack fragments. The 40-character ground truth misses them. Restoring them would put attack text back.
- merge_or_share_no_12_overlap is a consolidated or shared payload with no 12-character overlap with the reported attack. The lineage pointer, not the stored sentence, caused the isolation.
- No quarantined row fell outside the descendant closure.
