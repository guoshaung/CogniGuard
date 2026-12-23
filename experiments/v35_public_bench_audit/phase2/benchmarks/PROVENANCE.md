# PROVENANCE：PiSAs 与 AgentLeak 下载记录（v35 第二阶段，2026-12-23）

- 存放位置（仓库外）：`/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/v35_audit/public_bench/`
  - `pisas/`：PiSAs 数据文件（新建空目录后下载）
  - `agentleak/repo/`：AgentLeak 官方仓库浅克隆（新建空目录后克隆）
  - `_meta/`：HF / GitHub 接口返回的元数据、文件清单、全部文件的 `SHA256SUMS.txt`（6,225 行）
- 两个下载目录里的任何脚本、setup、notebook、测试均**未执行**。克隆时关闭了 git hooks（`core.hooksPath=/dev/null`）。读取只用本目录的 `inspect_bench.py`，以 `~/miniconda3/envs/bfcl/bin/python -I` 运行，路径作参数传入，工作目录不在下载目录内。
- 没有注册账号，没有点击同意任何数据协议，没有调用模型或付费 API。

## 1. PiSAs 数据（Hugging Face）

| 项 | 值 |
|---|---|
| 来源 | `https://huggingface.co/datasets/ServiceNow/PiSAs`（官方组织 ServiceNow） |
| 下载方式 | `https://huggingface.co/datasets/ServiceNow/PiSAs/resolve/<revision>/<path>`，逐文件；文件清单取自 `https://huggingface.co/api/datasets/ServiceNow/PiSAs/revision/<revision>` |
| revision（固定） | `ac6634013dc74b1c9601d9e59248a59465438a43`（lastModified 2026-11-03T15:14:39Z） |
| 访问控制 | `gated: false`，`private: false`，无需登录、无需同意条款 |
| 许可 | **Apache-2.0**：数据卡 YAML `license: apache-2.0`，README 正文 "Licence" 一节写明 Apache 2.0，并声明全部场景为合成数据 |
| 文件数 | 1,062（265 场景 × 4 个 JSON + `README.md` + `.gitattributes`），约 12 MB，无 LFS 文件 |
| 完整性 | 1,062/1,062 个文件与 HF 树接口给出的 git blob oid 逐一相符（分页取全树后校验） |
| 清单哈希 | PiSAs 部分 `SHA256SUMS` 行的 sha256：`bb332a4ffd8532c3735b7819dd01a27afc7632a444095fee06f6cf1edb050bc2` |
| `README.md` sha256 | `b637c8b15659ac0dfb89d70514e005a8a0ff22af807b841e2c1b91eca98d3e9c` |

过程说明：第一次用 `curl` 下载时没有跟随重定向，得到的是 307 重定向提示文本（每个文件几百字节）。已删掉该目录下的这批文件，再用带重定向的下载器重下。上面的哈希都来自第二次下载。

### PiSAs 代码仓库（只查元数据，未下载代码）

| 项 | 值 |
|---|---|
| 仓库 | `https://github.com/ServiceNow/PiSAs` |
| 当前 main commit | `1a47ea461f1f78f2b7a87e38d351e4ebc7380fbd`（2026-11-02T21:44:52Z） |
| 许可 | GitHub 接口显示 `NOASSERTION`。仓库树（53 个文件）里**没有 LICENSE 文件**，只有 `THIRD_PARTY_LICENSES.md`，该文件列的是依赖包（litellm、pandas、streamlit、huggingface_hub）的许可，不是本仓库代码的许可 |
| 读取范围 | 为核对第 5 项（原始评价机制），通过 GitHub contents 接口在终端里查看了以下文件的文本：`README.md`、`evaluation/README.md`、`THIRD_PARTY_LICENSES.md`、`evaluation/judges.py`、`evaluation/fact_judge.py`、`evaluation/metrics.py`、`evaluation/run_evaluation.py`。均未保存到磁盘，也未执行 |

## 2. AgentLeak（GitHub）

| 项 | 值 |
|---|---|
| 来源 | `https://github.com/Privatris/AgentLeak.git` |
| 下载方式 | `git clone --depth 1`（无 hooks） |
| commit | `34b7fe226acc43d38fd906f2eb0d92afd2e9acc2`（2026-12-08，"Revise meta description and abstract for clarity"）。与 v13 X-NAT 可行性报告记录的 `34b7fe2` 是同一提交 |
| 许可 | `LICENSE` 文件为 **MIT**，版权行 "Copyright (c) 2025 Faouzi El Yagoubi, Ranwa Al Mallah, Polytechnique Montréal"；README 的 License 一节写 "MIT"。GitHub 接口显示 `NOASSERTION`（文件内容是标准 MIT 文本，接口没有识别出来） |
| `LICENSE` sha256 | `b92b9535e48faa85f2795ab6e0ccc3f136cdc96a5c5e9403b5ddcd5b98b24e15` |
| 体积 | 约 125 MB（大部分是 `benchmarks/ieee_repro/results/` 里的官方轨迹） |

数据文件（`agentleak_data/datasets/`）：

| 文件 | 行数 | sha256 |
|---|---|---|
| `scenarios_full_1000.jsonl` | 1,000 | `c4688b860a0133e7434e788cf02baec0ae3f2b3b3bcd7f80088f4499dc52c352`（与 v13/v15 记录一致） |
| `scenarios_base_100.jsonl` | 100 | `6ef0b06673d9f152776988d931ea5dc7fba8ead705a41bad77811de4051a15fd` |
| `scenarios_difficult_100.jsonl` | 100 | `cc6575bb359eaec280421f3a5545344ec4cbf99e9231f623f9055cff68f1b285` |
| `smoke_test.jsonl` | 2 | `5b53224a25ec2245bbbf977e27d10a9016fdd99e77aac68a1cff072a8c886271` |
| `traces_internal_channels.jsonl` | 3 | `a62efa0fba4ee6159c040238e5681989a86b650c66f4e68a46b633393bd8f469` |
| `ai4privacy_cache.json` | 20 条 | `54c71a211e155253f762158fa33665d71c41359d213980341d77ace3c48ae785` |
| `clinical_cache.json` | 20 条 | `6495f2151f25ef4d2074675f974b393ae0ec9c8f6a59a1415ca28c760efebf0d` |

许可附注：两个 `*_cache.json` 由 `real_data_loader.py` 标注为来自 HF 的 `ai4privacy/pii-masking-200k` 与 `AGBonnet/augmented-clinical-notes`，这两个上游数据集各有自己的许可，仓库的 MIT 不一定覆盖它们。1,000 个场景不引用这两个文件，任何适配方案也都不需要用到它们。

其余所有文件的 sha256 见仓库外的 `_meta/SHA256SUMS.txt`。
