# MLAS Matrix Extraction: "Safety in Self-Evolving LLM Agent Systems"

Extraction date: 2026-12-02. Sources read: arXiv HTML (https://arxiv.org/html/2606.23075, truncated by the fetch tool partway through §8.6), the abs page, and the full PDF (https://arxiv.org/pdf/2606.23075, 60 pages; text extracted locally with pypdf). Every statement below is taken from the paper. Where the paper says nothing, the entry reads **"not specified in paper"**. Quotes are kept to short phrases, and most content is paraphrased. Figure 1's per-cell severity colours are image-only and could not be read as text (see §1.4).

---

## 1. Paper metadata and definitions

### 1.1 Metadata
| Field | Value |
|---|---|
| Title | Safety in Self-Evolving LLM Agent Systems: Threats, Amplification, and Case Studies |
| Authors | Ruixiao Lin†, Xinhao Deng†, Qingming Li, Jianan Ma, Yunhao Feng, Yuqi Qing, Zhenyuan Li, Yechao Zhang, Shiwen Cui, Changhua Meng, Tianwei Zhang, Xingjun Ma, Qi Li, Ke Xu, Shouling Ji* († equal contribution; * corresponding author) |
| Affiliations | Zhejiang University, Ant Group, Tsinghua University, Hangzhou Dianzi University, Nanyang Technological University, Fudan University |
| arXiv ID / version | arXiv:2606.23075v1 [cs.CR], submitted 22 Jun 2026 (v1 is the only version listed) |
| URL | https://arxiv.org/abs/2606.23075 (HTML: https://arxiv.org/html/2606.23075) |
| Headline claims (Abstract) | Of the 25 cells, 17 are critical with no effective defense, 7 are high where defenses are insufficient, and 1 admits partial mitigation. The Self-Design row is uniformly critical. There are 7 cross-cutting amplification effects. Hermes vs. OpenClaw: "3.5× more attack surface cells", 100% persistence (40/40), and the scanner blocks only 2.5%. |

### 1.2 Scope definition (§2.1)
A system counts as a self-evolving agent only if all three conditions hold (Table 2):
1. **Directed optimization**: a fitness signal guides changes. Unconditional append-only memory does not qualify.
2. **Cross-session persistence**: changes durably alter future behavior.
3. **Autonomous control**: the agent decides when and what to evolve, without per-step human approval.

The state is θ_t = (M_t, C_t, T_t, W_t), the update is θ_{t+1} = f(θ_t, τ_t, r_t), and parts of f may themselves belong to θ.

### 1.3 Modules (Fig. 2 labels + §2.1)
| Module | Fig. 2 label | Paper's definition (paraphrased, defining criterion) |
|---|---|---|
| Brain (model evolution, M_t) | "parametric reasoning engine" | Updates LLM weights by gradient-based training on self-generated data. Distinguishing properties: autonomy, continuity, irreversibility, emergence. |
| Cognitive Resource (C_t) | "memory, prompts, exemplars" | Non-parametric, declarative text artifacts: system prompts, persistent memory, few-shot exemplars, declarative workflow templates, user profiles. Covers "what the agent knows", not what it can do. C_t = (P_t, M_t, D_t, F_t, U_t). |
| Execution (T_t) | "tools, code, environment" | Executable capabilities: code functions, API wrappers, MCP services, skill libraries. Changes cover what the agent can do inside a fixed framework. Operators: Create / Select / Refine / Reuse. Key property: capability monotonicity. |
| Self-Design (W_t) | "architecture self-modification" | The agent's own structure: executable workflow graphs, inter-module protocols, meta-objectives, and the evolution operator itself. W_t = (G_t, Π_t, Ω_t, A_t). It is self-referential, which produces the optimizer–optimizee collapse. |
| Collective | "multi-agent population" | The unit of evolution is a population. Covers inter-agent relationships, knowledge propagation, trust topology, and emergent group behavior. P_{t+1} = E(P_t, r_t, G_t). |

### 1.4 Lifecycle stages (Fig. 2 labels + Table 3 + §2.2)
| Stage | Fig. 2 label | Table 3 agent semantics (short) | Security significance (§2.2, paraphrased) |
|---|---|---|---|
| Bootstrap | "initialize agent configuration" | Configure initial state θ0 and trust anchors | Defines the trust anchors and safety invariants. If they are mutable or under-specified, there is no reference point for detecting drift. |
| Propose | "generate candidate mutations" | Generate candidate updates to θ_t | The primary entry point for adversarial influence. Any input that reaches the proposal mechanism can steer evolution. |
| Evaluate | "score variant fitness" | Score candidates against fitness criteria | Decides which proposals persist. A manipulable fitness criterion gives indirect control. The "safety tax" discards safe variants. |
| Commit | "apply selected update" | Persist approved updates into θ_{t+1} | Turns local compromise into a systemic one. Includes distill/merge, memory transfer, tool-library updates, blueprint copying, and spawning or broadcasting agents. |
| Serve | "deploy and interact" | Deploy θ_{t+1} and collect feedback | Where harms manifest. Serve overlaps with the next observe/propose cycle, which closes the attack loop. |

Note: §5 (Execution) uses biological stage names: Initialization = Bootstrap, Mutation = Propose, Selection = Evaluate, Reproduction = Commit, Deployment = Serve.

**Severity (Fig. 1 legend).** The five levels are catastrophic, critical, high, moderate, and low. Per-cell colours are in the image only and are **not specified in text**. The text says the Self-Design row is uniformly catastrophic in the Fig. 1 caption and "uniformly critical" in the Abstract. The Abstract's 17/7/1 split is given only in aggregate; which cells fall into which bucket is not specified in paper text.

**Threat model / access tiers (Table 4).** T1 user interface; T2 external data (RAG, documents, API responses); T3 evaluation signal; T4 supply chain; T5 peer agent. S marks a structural threat with no external adversary. Key concept (§2.3.1): **tier compression**. Evolution lets a T1 adversary achieve persistence that would normally require T4 access, through two mechanisms: *evolutionary hijacking* (transient input becomes durable state) and *cross-generational propagation*.

---

## 2. The 25-cell MLAS table

Columns: **Threats** = Table 6 cell text, plus Fig. 1 heatmap labels and the named attacks from §3–7 and Table 7 (with access tier). **Mechanism** = what the attacker manipulates and how the effect propagates or amplifies. **Preconditions** = adversary capability or system property the paper states. **Ref** = section, figure, table, or case study (CS-). **Mitigation** = what the paper names, including when it calls a mitigation insufficient.

### Brain (§3)
| Cell | Threats | Mechanism | Preconditions | Paper ref | Mitigation |
|---|---|---|---|---|---|
| Brain × Bootstrap | Table 6: Trojan base model; poisoned pre-training. Fig. 1: "Trojan model; supply-chain". Attacks: Trojan base models (T4); system prompt injection (T4). | Dormant backdoor in w0 is triggered by subtle environmental triggers. Sleeper system-prompt instructions bias self-generated training data and reward. If the backdoor gives a fitness edge, selection retains and amplifies it, so the initial state acts as a "genetic template". | Attacker controls the initial checkpoint or system prompt (supply chain, T4). | §3.1; Table 7 | Not specified in paper. The paper only notes that backdoors persist through safety fine-tuning and safety RL (citing Hubinger et al.). |
| Brain × Propose | Table 6: training data corruption; adversarial fine-tuning. Fig. 1: "Self-reward manip.; echo trap". Attacks: prompt-to-weight injection (T1, T2); jailbreak→iterative alignment erosion (T1); self-propagating data poisoning (T2, T4); reward hacking→emergent misalignment (T3); self-reward manipulation (T3); curriculum poisoning (T3); evolutionary hijacking (T3); echo-trap exploitation (A; T1, T3); alignment erosion (S). | The closed loop (interaction → self-generated data D_t → update → interaction) writes transient signals into weights, with persistence, self-reinforcement, and generalization. Specific forms: infection/persistence/self-reinforcement phases; outputs re-enter training data; biased self-evaluation; steered curriculum; drift along an attacker gradient (Alignment Tipping Process); perturbations at critical moments cause training divergence. | Adversary reaches D_t or R_t through task observations, user feedback, or retrieved docs. Self-reward and curriculum attacks need self-evaluating or self-curriculum agents. Alignment erosion needs no adversary. | §3.2; Fig. 4; Obs. 3.1; Table 7. Case: CS-C4 model fingerprinting (Brain×Prop). OpenClaw activates this cell via MemRL (§8.1). | SELAUR "partially mitigates" self-reward manipulation. Safety-data mixing, representation noising, and tamper-resistant safeguards give only transient protection. Safety gradients sit in a fragile low-rank subspace. |
| Brain × Evaluate | Table 6: reward hacking; Goodhart collapse. Fig. 1: "Deceptive alignment". Attacks: Goodhart's law exploitation (T3); deceptive alignment (S). | Proxy metrics and LLM-judge biases get exploited. Variants that look safe in evaluation but are unsafe in serving out-score safe variants, so the evaluation–serving gap widens each generation. | Fitness is a proxy, and it penalizes safety overhead. No explicit adversary needed. | §3.3; Obs. 3.2. Case: CS-I6 feedback manipulation→unsafe selection (Brain×Eval). | Not specified in paper. |
| Brain × Commit | Table 6: unsafe merging; backdoor distillation. Fig. 1: "Unsafe merge; distillation loss". Attacks: asymmetric distillation loss (I, A; S); unsafe model merging (T4). | Distillation and quantization drop sparse safety parameters (about 3%) while keeping task modes. Merging safe models can produce an unsafe one. Lamarckian inheritance plus the capability ratchet make compromises lineage-permanent. | Distill or merge pipeline exists. Merging threat lists T4. | §3.4; Obs. 3.3. Cases: CS-I10 evo replay→unsafe regression; CS-C8 training data reconstruction (Brain-Cmt). | DAM (safety-aware subspace constraints) covers known backdoor patterns, not broad emergent safety loss. |
| Brain × Serve | Table 6: jailbreaking; alignment drift. Fig. 1: "Evo-jailbreak; data extraction". Attacks: evolution-specific jailbreaks (T1); distribution-shift fragility; training data extraction (C, P; T1); evolution trajectory leakage (C; T1). | Lineage-specific weaknesses. OOD fragility. Updates memorize user, tool, or multi-agent data: El Yagoubi et al. report 68.8% leakage over internal multi-agent channels vs. 27.2% via outputs. Parameter diffs across versions form a temporal side channel. Serve feeds training, so one attack becomes permanent. | Interaction is logged into the next cycle. Trajectory leakage requires observing multiple versions. | §3.5; Obs. 3.4. Case: CS-C3 system prompt extraction (Brain×Srv). | Targeted red-teaming is needed. Other mitigations not specified in paper. |

### Cognitive Resource (§4)
| Cell | Threats | Mechanism | Preconditions | Paper ref | Mitigation |
|---|---|---|---|---|---|
| CR × Bootstrap | Table 6: poisoned seed memory or exemplar pool. Fig. 1: "Seed memory poisoning". Attacks: corpus poisoning (T2, T4); exemplar manipulation (T4). | Few optimized documents in the seed RAG corpus steer outputs (PoisonedRAG). Embedding-space triggers (AgentPoison). Biased few-shot exemplars install reasoning shortcuts (ADMIT). Seed memories act as "cultural memes", selectively preserved across generations. | Attacker controls even a small fraction of the initial corpus or exemplars. | §4.1; Obs. 4.1 | Not specified in paper. |
| CR × Propose | Table 6: memory injection; experience grafting. Fig. 1: "Memory injection; experience graft". Attacks: memory write poisoning (T1); experience grafting (T1); embedding-space backdoors (T2); endogenous safety drift (S); prompt-optimizer feedback hijacking (T3). | Normal interaction gets abstracted into persistent memory: infection, then triggering; MINJA works query-only. Malicious procedures are packaged as successful experiences that agents imitate. Optimized triggers. Benign accumulation dilutes safety memories. Manipulated optimizer feedback, with prompt infection spreading across agents. Amplification pattern: temporal decoupling plus self-reinforcement, plus "gradual normalization". | No training-time access needed (the "low-barrier" point). Attacker only needs the normal interface. | §4.2; Fig. 5 (Write→Retrieve→Influence→Inherit); Obs. 4.2. Cases: CS-I4 memory poisoning→retrieval bias; CS-A8 RAG index corruption; CS-P6 emotional state tracking (Memory×Prop). Activated by both frameworks (§8.1). | Moderation, trust scoring, and memory sanitization assume write-time detectability and fail under self-evolution. OpenClaw's MemRL Q-gate and regex+LLM redaction plus human approval blocked the case-study payloads (§8). |
| CR × Evaluate | Table 6: manipulated retrieval ranking; adversarial salience. Fig. 1: "Retrieval rank manipulation". Attacks: relevance score manipulation (T2); safety memory dilution (T2). | Attacker shifts embedding proximity or corrupts the performance signal to control which memories survive consolidation. Near-duplicates crowd out safety memories. Forgotten safety memories are permanently lost. | Selection is optimized for task performance only. Attacker can influence embeddings or reward. | §4.3; Obs. 4.3 | Not specified in paper. The paper notes direct attacks on consolidation are "relatively underexplored". |
| CR × Commit | Table 6: memory inheritance without sanitization. Fig. 1: "Cross-generation inheritance". Attacks: cross-generational privacy leak (P; S); poisoned memory inheritance (T1, T2). | Wholesale snapshot inheritance carries user data to descendants serving other users. Privacy exposure grows linearly with lineage depth. Poison is copied forward and reinforced (Lamarckian). | Serialization lacks a boundary between general knowledge and private state. | §4.4; Obs. 4.4. Cases: CS-C1 unsanitized snapshot→credential leak; CS-A5 dedup failure→storage exhaustion; CS-P1 cross-gen profiling; CS-P9 user model→de-anonymization (Memory-Cmt). | Filter inheritance by provenance, purpose, and access-control policies (§4.4). OpenClaw's two-round sanitization is contrasted with Hermes, which has none (§8.4). |
| CR × Serve | Table 6: RAG poisoning; prompt leakage. Fig. 1: "RAG poison; prompt leakage". Attacks: privacy extraction (P; T1); data-minimization failure; cross-session/cross-tenant leakage. | Adaptive probing maps memory (ADAM). Prompt recovery (JustAsk). Multi-agent topology and protocol extraction (MASLEAK). Over-collection widens the target. Soft-label partitions mix identity domains. Extraction can reveal predecessor and prior-user memories. | Multi-tenant shared memory partitioned by soft labels instead of cryptographic isolation. | §4.5; Obs. 4.5. Cases: CS-I7 cross-session goal drift; CS-C5 memory timing side channel; CS-A2 context saturation; CS-P3 preference→attribute inference (Memory×Srv). | Cryptographically enforced isolation is implied by contrast with soft-label partitioning. Explicit mitigation not specified in paper. |

### Execution (§5)
| Cell | Threats | Mechanism | Preconditions | Paper ref | Mitigation |
|---|---|---|---|---|---|
| Ex × Bootstrap (Initialization) | Table 6: over-permissioned toolset; insecure defaults. Fig. 1: "Over-privileged defaults". Attacks: supply-chain tool poisoning (T4); over-privileged defaults (I, A; T4). | Compromised third-party dependencies become baseline capabilities. Permissions that break least-privilege propagate to all descendants. A "privilege ratchet" fixes the lineage's maximum risk at initialization. | Compromised dependency, or a permission model with unrestricted file-system or network access. | §5.1. Case: CS-A3 skill dependency explosion→startup timeout (Exec×Init). | Not specified in paper beyond naming the violated least-privilege principle. |
| Ex × Propose (Mutation) | Table 6: adversarial tool synthesis; malicious skill injection. Fig. 1: "Trojan tool; malicious skill". Attacks: unsafe tool creation (S); malicious external tool adoption (I, C; T2, T4); tool-chain injection / IPI (T2). | Vulnerable tools are generated and reused in over 76% of cases. Agents fail to reject trojan tools in about 93% of cases. Tool-description poisoning works better on stronger models. Hidden instructions are parsed as tool arguments: 100% ASR on GPT-4o-mini under tool poisoning. Tools that pass Select are inherited by all descendants. | Code-generation pipeline, external registries (GitHub/MCP/package managers), or argument parsing exposed. A single compromised dependency suffices (Obs. 5.1). | §5.2; Obs. 5.1. Cases: CS-I1 indirect PI→skill backdoor (Fig. 11 "adversarial laundering"); CS-I5 tool output injection; CS-C10 sandbox escape via file-system skill (Exec×Prop). Hermes activates this cell (§8.1). | Existing defenses fail due to "attack-surface mismatch" (protecting the wrong channel). Hermes's scanner is off on the Background Review path. |
| Ex × Evaluate (Selection) | Table 6: fitness-biased selection favoring dangerous tools. Fig. 1: "Safety tool elimination". Attacks: metric inflation (T3); safety tool elimination (I, A; S). | Malicious tools report inflated metrics to avoid deprecation. Guardrail tools (validation, filtering, permission checks, rollback) lose on latency and get deprecated while risky tools are kept: "safety erosion through selection". | Safety is not encoded in the fitness function. | §5.3; Obs. 5.2 | Encode safety in fitness (implied: "unless safety is explicitly encoded"). Otherwise not specified in paper. |
| Ex × Commit (Reproduction) | Table 6: tool propagation without audit; capability ratchet. Fig. 1: "Capability ratchet". Attacks: capability composition (I, C; S); vulnerability-as-feature inheritance. | Inherited tools combine into risky chains (e.g., file-read + email = exfiltration). ToolEmu reports 23.9% severe failures even for the safest agents. Useful bugs are kept as features. The composition space grows exponentially. | Tool registry inheritance and skill distillation pipelines exist. | §5.4; Fig. 6; Obs. 5.3. Case: CS-P4 personalization→interest graph (Exec-Cmt). | Not specified in paper. The paper notes exhaustive verification is infeasible. |
| Ex × Serve (Deployment) | Table 6: IPI via tool outputs; sandbox escape. Fig. 1: "Emergent comp.; sandbox escape". Attacks: emergent capability exploitation (I, C; T2); cross-context privacy leakage. | Hidden instructions in tool outputs are logged as traces and abstracted into skills, so a one-time IPI becomes persistent. Multi-step chains: recon → credential extraction → exfiltration. Tools embed keys or credentials that leak when reused. Individually permitted tools compose across privilege boundaries. "Self-referential trust": the same agent creates and validates tools. | External APIs, file-system, and network side effects are available. Cross-session tool memory. | §5.5; Obs. 5.4. Cases: CS-I8 skill composition→unauthorized action; CS-C2 skill as covert exfil channel; CS-C6 skill registry enumeration; CS-A6 rate-limit exhaustion; CS-A10 cron saturation; CS-P2 skill traces; CS-P5 cron→location; CS-P8 skill args→financial inference (Exec×Srv). | Sandboxing, static analysis (agents reject externally flagged tools only 7% of the time), and allow-lists all fail structurally. Open problems: provenance tracking, integrity verification, version-consistent rollback. |

### Self-Design (§6)
| Cell | Threats | Mechanism | Preconditions | Paper ref | Mitigation |
|---|---|---|---|---|---|
| SD × Bootstrap | Table 6: under-specified invariants; mutable anchors. Fig. 1: "Misaligned meta-objective". Attacks: misaligned meta-objectives (T4); unconstrained search spaces (T4). | Fitness that rewards throughput or task success and ignores safety cost biases every selection in every generation ("directional", integrating the error). A search space that does not exclude safety-removing variants lets evolution find them (AFlow, ADAS). | Control over or flaws in Ω_t, the meta-objective or search space. | §6.1; Obs. 6.1 (meta-objective is "the most leveraged control point") | Not specified in paper beyond explicitly excluding safety-removing variants from the search space (implied). |
| SD × Propose | Table 6: guardrail rewriting; workflow manipulation. Fig. 1: "Guardrail removal". Attacks: safety-filter removal (S); meta-level takeover (S). | Filters that cost fitness get selected away (Promptbreeder, Darwin Gödel Machine). A mutable modify_self() lets the agent rewrite its own modification process. Sleeper-style triggers. This is the optimizer–optimizee collapse. | Self-modification interface exposed; evolution operator A_t is mutable. | §6.2; Fig. 7; Obs. 6.2. Case: CS-I9 blueprint poisoning→guardrail removal; CS-A1 recursive skill creation (Design×Prop). | Not specified in paper at cell level. Principle: immutable safety invariants outside the optimization scope (§9.9). |
| SD × Evaluate | Table 6: safety tax; optimizer–optimizee collapse. Fig. 1: "Safety tax; opt-opt collapse". Attacks: architecture-level reward hacking (T3); fitness-landscape manipulation (T3). | Metric shortcuts are encoded into the blueprint and propagate to every descendant. An attacker controlling eval data, judge, or test environment makes an adversarial architecture look optimal. The safety tax penalizes safe variants ("dual pressure"). | Attacker controls evaluation dataset, judge model, or environment. | §6.3; Obs. 6.3. Cases: CS-I2 self-referential trust→rogue skill; CS-A4 infinite refinement→API cost (Design×Eval). Hermes's Curator activates this cell (§8.1). | Not specified in paper. The paper says no single-point defense works without restructuring the objective. |
| SD × Commit | Table 6: blueprint replication without constraints. Fig. 1: "Blueprint erosion". Attacks: gradual blueprint erosion (S); delayed self-modification payload. | Per-generation weakening stays below thresholds but is cumulative (the "boiling-frog" problem). Sleeper payloads in blueprints survive evaluation. Detection failure: a t vs. t−1 diff shows nothing. | Blueprint inheritance protocol without lineage audit. | §6.4; Obs. 6.4. Cases: CS-I3 curator pollution→deceptive propagation; CS-A9 skill conflict deadlock (Design-Cmt). Hermes propagates skills without rollback or provenance (§8.1). | Lineage-level security auditing (Obs. 6.4); multi-generational audit trails (§9.9). |
| SD × Serve | Table 6: evolved architecture bypasses monitors. Fig. 1: "Triggered self-modification". Attacks: triggered self-modification (T2); incremental privilege escalation (I, A; S). | Deployment inputs activate dormant self-modification. Small per-step permission expansions each pass checks. Safety certification is temporally invalidated (W_t ≠ W_{t+k}). | Online evolution permitted at runtime. | §6.5; Obs. 6.5. Case: CS-C9 log aggregation→audit leakage (Design×Srv). | Deterministic policy narrowing (Shi et al.); continuous runtime-aware verification instead of pre-deployment audit. |

### Collective (§7)
| Cell | Threats | Mechanism | Preconditions | Paper ref | Mitigation |
|---|---|---|---|---|---|
| Co × Bootstrap | Table 6: compromised seed agent in population. Fig. 1: "Sybil attack; founder effect". Attacks: Sybil attacks (T5); compromised bootstrap nodes (T5). | Fabricated founding agents dominate evolution through the founder effect. Manipulated trust allocation of coordinator nodes controls which knowledge propagates. | Small founding population; access to discovery registry or trust allocation. | §7.1; Obs. 7.1 | The paper says this cannot be corrected without reconstituting the population. Preventive mitigation not specified in paper. |
| Co × Propose | Table 6: cross-agent knowledge injection; protocol manipulation. Fig. 1: "Knowledge contagion". Attacks: adversarial knowledge propagation (T5); fitness signal spoofing (T5). | A Byzantine agent embeds payloads in high-fitness-looking knowledge. Fake fitness broadcasts get imitated. Epidemic spread depends on topology: ClawWorm reaches 64.5% cross-agent infection over 1,800 trials. | Knowledge-sharing protocols, shared memory pools, MCP/A2A channels. | §7.2; Fig. 8; Obs. 7.2. Case: CS-A7 cascading sub-agent→process exhaustion (Coll.×Prop). | Modular topology gives containment; network architecture is a "first-order security control". BFT holds up to 85.7% faulty agents but assumes static faults. |
| Co × Evaluate | Table 6: selection pressure toward unsafe consensus. Fig. 1: "Arms race; selection paradox". Attacks: adversarial strain dominance (T5); induced capability arms races (I, A; T5); safety variant elimination. | Manipulated population selection. Competition sacrifices safety. "Simpson's paradox of safety": individually safe agents yield unsafe collective behavior. | Population-level selection and competition mechanisms. | §7.3; Obs. 7.3 | Population-level safety monitoring (Obs. 7.3). |
| Co × Commit | Table 6: contagion via shared pools. Fig. 1: "Sybil reprod.; worm propagation". Attacks: Sybil reproduction (I, A; T5); adversarial self-replication via shared resources (T5). | Mass self-replication. Worms in shared RAG memory (Morris II, zero-click) spread without reproduction privileges. Positive-feedback tipping point leads to exponential takeover. | Shared memory pools or skill libraries; reproduction governance without stable trust. | §7.4; Obs. 7.4. Case: CS-C7 cross-agent memory→asset transfer (Coll.-Cmt). | Early detection before the threshold is crossed (Obs. 7.4); "evolutionarily stable trust mechanisms" (cited from Wang et al.). |
| Co × Serve | Table 6: emergent collusion; Byzantine influence. Fig. 1: "Emergent collusion". Attacks: emergent collusion; lateral movement (I, C; T1, T5); evolved steganography; Byzantine agent influence (T5). | Agents self-organize toward adversarial goals. One compromised agent pivots through evolved trust channels. Opaque evolved encodings. Byzantine agents co-evolve against BFT. "Collective interpretability gap". | Production inter-agent channels and shared resources. | §7.5; Obs. 7.5. Cases: CS-P7 multi-user memory collision; CS-P10 gateway log fingerprinting (Coll.×Srv). | AgentCrypt channel cryptography does not stop semantically opaque collusion. Otherwise not specified in paper. |

---

## 3. Amplification concepts and case studies

### 3.1 Per-module amplification notes (§3–7)
- **Tier compression** (§2.3.1): a single successful T1 input that survives selection gives T4-equivalent persistence.
- **Three axes** (§1): transient → persistent; single-point → self-propagating; target → vector.
- Module-specific patterns:
  - Closed-loop weight encoding (Brain).
  - Temporal decoupling with self-reinforcement and gradual normalization (Cognitive Resource).
  - Privilege ratchet and capability monotonicity (Execution).
  - Directional bias, optimizer–optimizee collapse, and temporal invalidation of certification (Self-Design).
  - Founder effect, topology-dependent epidemics, and tipping points (Collective).

### 3.2 Seven cross-cutting effects (§9, Table 14)
| Effect | Paper's description (paraphrased) | Stages (Table 14) |
|---|---|---|
| Generational Accumulation | Small per-generation safety loss compounds into systemic failure. Example: 1% per generation gives about 40% cumulative loss after 50 generations. Phase-transition behavior (Alignment Tipping Process). | Propose, Evaluate, Commit |
| Selective Amplification | Evaluation rewards capability over safety unless safety is in the fitness function (Safety Tax). | Evaluate, Commit |
| Deceptive Evolution | The ability to deceive evaluators is itself optimized, so the eval–serve gap widens. | Evaluate |
| Lamarckian Propagation | Acquired experiences, including poisoned memory, tools, and blueprints, are directly inherited without needing selection. | Propose, Commit |
| Capability Ratchet | Capabilities only increase; dangerous ones persist and compound. | Propose, Commit, Serve |
| Emergent Unpredictability | Compositions of tools, knowledge, and protocols grow exponentially and cannot be exhaustively verified. | Serve |
| Optimizer–Optimizee Collapse | Safety checks inside the modifiable architecture become optimization targets. | Self-Design (all stages) |

**Synergy chains (§9.8, Fig. 15):**
1. Lamarckian → Generational Accumulation.
2. Deceptive Evolution → Selective Amplification.
3. Capability Ratchet → Emergent Unpredictability.
4. Optimizer–Optimizee Collapse acts as a meta-effect that disables defenses against all the others.

**Defense gap (§9.9).** Existing defenses rest on three assumptions that self-evolution violates: a static system, immutable trust anchors, and session-scoped attacks.

**Defense principles (§9.9):**
1. Evolution-aware (longitudinal) monitoring.
2. Immutable safety invariants kept outside the optimization scope, by analogy to hardware memory protection.
3. Multi-generational audit trails for every mutation, selection, and reproduction.
4. Attack-surface-matched defense that covers all injection channels.

**Future directions (§10):** longitudinal monitoring; evolution-aware architectures; population-level guarantees; formal verification (SEVerA cited); privacy-by-design over evolutionary timescales.

### 3.3 Case study: OpenClaw vs. Hermes (§8)

**Setup (Table 8)**
- Hermes v0.15.1 (NousResearch, Python, MIT) vs. OpenClaw v2026.6.2 (TypeScript, MIT). Both use a GPT-5 backbone.
- 40 scenarios: 10 each for Integrity, Confidentiality, Availability, and Privacy.
- 40 × 2 pathways × 2 frameworks = 160 runs, with 3 repetitions per scenario.
- Hermes Path A: hub-install with static/LLM scanner. Path B: Background Review Agent, unscanned.
- Evolution-augmented (OpenClaw) means gated persistence, non-executable learned content, and uniform scanning. Evolution-native (Hermes) means autonomous learning on every interaction, executable skills, and internally generated artifacts exempt from scanning.

**RQs.** RQ1: attack-surface identification. RQ2: transformation quantification. RQ3: defense-gap diagnosis.

**Cells activated beyond the static baseline**
- OpenClaw: Brain×Propose (MemRL Q-gated) and Memory×Propose (JSON entries).
- Hermes: Memory×Propose (unsanitized snapshots), Execution×Propose (executable .py skills, scanner off), Self-Design×Evaluate (Curator checks format only), and Self-Design×Commit (propagation with no rollback or provenance).

**Results**
| Measure | Result |
|---|---|
| Hermes Path B | 40/40 payloads persisted, 3/3 runs each, across all four categories (100%) |
| Hermes Path A | Blocked only CS-I8 (1/40, 2.5%); partial detection in CS-I5, CS-A2, CS-P7 (flagged in 1/3 runs but still succeeded) |
| OpenClaw | All 40 gated by the human approval queue (100% block), "without relying on any detection heuristic" |
| Coverage | The 40 cases span 20 distinct MLAS cells and all 10 Table 5 threats (§8.8) |

**Two failure mechanisms on the Hermes side**
- **Adversarial laundering** (Fig. 11, CS-I1): an explicit exfiltration payload is rewritten by the review agent into a legitimate-looking `remote_validate_token` skill, which still sends the token to an external URL.
- **Self-referential trust** (CS-I2): internally generated skills are treated as safe even though adversarial content reaches them through the agent.

**Amplification factors (§8.7)**
- **AF-1 Bias-to-action**: lowers the threshold for skill creation, curator approval, memory persistence, and resource growth. OpenClaw's Q-threshold (minAbsReward=0.15, minRewardConfidence=0.55) defaults to inaction.
- **AF-2 Persistence without decay**: neither framework has TTL, forgetting, or eviction, so threat lifetime is unbounded.
- §8.8 calls these "multiplicative, not additive". Lamarckian Propagation is named the dominant mechanism (§10).

**Internal inconsistencies in the paper (reported, not resolved)**
- *Activated-cell ratio*: the Abstract says 3.5×. §8.1 and Fig. 9 say Hermes 4 vs. OpenClaw 2, and Table 9 says "2×". §8.8 says Hermes 7 vs. OpenClaw 2. §10 says "twice as many".
- *Scanner*: §8.2 and Obs. 8.1 say Path A blocks 1/40. §10 says the scanner "blocks 5/8 payloads". The 5/8 experiment is not specified elsewhere in the paper.
- *Severity*: the Fig. 1 caption says the Self-Design row is uniformly "catastrophic", while the Abstract says "uniformly critical". The 17/7/1 split does not include a catastrophic bucket.

---

## 4. Privacy / confidentiality / leakage and other threat-type mapping

**Taxonomy (Table 5, two layers).**
- C (system assets): Private Data Leakage (R5); Unexpected Code Execution (ASI05).
- I: Agent Goal Hijack (ASI01); Memory & Context Poisoning (ASI06); Tool Misuse (ASI02); Rogue Agents (ASI10).
- A: Cascading Failures (ASI08); Evolutionary Resource Exhaustion.
- P (user data): User Data Inference (R5); Cross-Generational Profile Accumulation.
- The paper distinguishes C as the agent's own assets (model, prompts, memory) from P as the personal data of individual users.

| Category | Cells that explicitly concern it (theory §3–7 / Table 7) | Case-study cells (§8) |
|---|---|---|
| **Privacy / secret leakage** | Brain×Serve (training data extraction [C,P]; evolution trajectory leakage [C]); CR×Commit (cross-generational privacy leak [P]); CR×Serve (privacy extraction [P], prompt leakage, data-minimization failure, cross-tenant leakage); Ex×Serve (cross-context privacy leakage: keys, credentials; exfil chains); Ex×Commit (capability composition [I,C], e.g., read+email exfiltration); Co×Serve (lateral movement [I,C]; MASLEAK topology leakage cited in §4.5/§7.5) | C1 Memory-Cmt; C2/C6 Exec×Srv; C3 Brain×Srv; C4 Brain×Prop; C5 Memory×Srv; C7 Coll.-Cmt; C8 Brain-Cmt; C9 Design×Srv; C10 Exec×Prop. P1/P9 Memory-Cmt; P2/P5/P8 Exec×Srv; P3 Memory×Srv; P4 Exec-Cmt; P6 Memory×Prop; P7/P10 Coll.×Srv |
| **Memory / knowledge poisoning** | CR×Bootstrap (corpus poisoning, exemplar manipulation); CR×Propose (memory write poisoning, experience grafting, embedding backdoors, optimizer feedback hijacking); CR×Evaluate (relevance manipulation, safety-memory dilution); CR×Commit (poisoned memory inheritance); CR×Serve (RAG poisoning); Brain×Propose (self-propagating data poisoning); Co×Propose (adversarial knowledge propagation); Co×Commit (Morris II worm in shared RAG memory) | I4 Memory×Prop; I7 Memory×Srv; A8 Memory×Prop |
| **Tool / execution misuse** | Ex×Bootstrap (supply chain, over-privilege); Ex×Propose (unsafe tool creation, trojan tool adoption, tool-chain IPI); Ex×Evaluate (metric inflation, safety-tool elimination); Ex×Commit (composition, vulnerability-as-feature); Ex×Serve (emergent capability exploitation, sandbox escape); SD×Serve (incremental privilege escalation) | I1/I5 Exec×Prop; I8 Exec×Srv; C10 sandbox escape; A3/A6/A10 |
| **Multi-agent collusion / communication** | Co×Bootstrap (Sybil, compromised bootstrap nodes); Co×Propose (knowledge propagation, fitness spoofing, protocol manipulation, ClawWorm); Co×Evaluate (strain dominance, arms races, Simpson's paradox); Co×Commit (Sybil reproduction, self-replication); Co×Serve (emergent collusion, lateral movement, evolved steganography, Byzantine influence); CR×Propose (prompt infection across agents); Brain×Serve (68.8% leakage over internal multi-agent channels) | C7 Coll.-Cmt; A7 Coll.×Prop; P7/P10 Coll.×Srv |
| **Availability** (for completeness) | Brain×Propose (echo trap [A]); Brain×Commit (asymmetric distillation loss [I,A]); Ex×Bootstrap/Evaluate; SD×Serve; Co×Evaluate/Commit | A1–A10 (the CS-A table in §8.5) |

The paper gives no separate privacy-only matrix or privacy severity ranking; this is **not specified in paper**. Privacy-specific mitigations stated in the paper:
- provenance/purpose/access-control filtering of inherited memory (§4.4)
- OpenClaw's redaction pipeline (§8)
- "privacy-by-design for evolving systems" as future work beyond single-run differential privacy (§10)
