# Figure 2 · CogniGuard overall framework

## Proposed English caption

**Figure 2. CogniGuard overall framework.** A tutor with authorised access to teaching assets proposes disclosure operators internally in response to student requests. The knowledge state stores recipient holdings with provenance, observer-specific beliefs, and attached asset policies. CAIC tests bounded-coalition witness coverage on successor holdings. Probabilistic protection checks the posterior risk for each covered view and observation with positive probability under the same joint channel of content and actions. Both checks restrict the operator menu used by OPD. In the constructed example, two operators have equal current utility, but only the second preserves the illustrated future disclosure when the future request for u₃ carries positive weight in the opportunity term. Lifecycle governance evaluates and reserves under the store lock, rechecks authorisation and policy version at commit, and delivers the approved output. The realised record contributes to the next knowledge state. Assumption S is required to transfer record-level guarantees to observations. The joint evaluation covers a single attacker in a finite-event model.

## Manuscript correspondence

Source used for Figure 2 is `main2.pdf` (24 pages). Page references below are the manuscript's printed pages.

| Visual region | Manuscript anchor | Mapping |
|---|---|---|
| Multi-agent tutoring | §3.1, §3.3, §3.6 and §4, pp. 4–8 | The tutoring episode and three short questions illustrate principals, protected resources, and internal candidate operators. The dashed student link represents potential sharing. Only recorded holdings enter the guarantees. |
| Knowledge State Model | Table 1, §3.3, §4 and Eq. (2), pp. 5–8 | `x_t=(K_t,{β_t^v},𝒫)`. Holdings reference receipts and provenance. The two belief profiles illustrate distinct views. Policy examples include the witness family, coalition bound, risk threshold and access permissions. |
| CAIC | Definition 2, §5.1–5.2 and Algorithm 1, pp. 6, 8–10 | The gate tests successor holdings of coalitions of size 1 through k for every protected witness. The example shows a₁ and a₃ jointly covering W. The minimum-helper procedure implements the witness test. |
| Probabilistic protection | §3.3, Definition 3, Eq. (2), §7.1–7.2, pp. 5–6, 8, 11–12 | View-specific priors and the actual joint content-and-action channel determine the posterior. The three leaves denote `(R,v)`, `(D,c)` and `X`. The bound uses `max` with the starting vulnerability, so an above-threshold view must stay non-worsening. |
| OPD | §3.6, §6.1–6.2, Eq. (3), Algorithm 2 and §7.2, pp. 7, 9–12 | The paper uses operators a and a′ and the admissible menu `𝓜_t`. Scoring takes an expectation of both immediate utility and successor opportunity over outputs. Selection uses public quantities; sampling then uses the selected operator at the true secret. |
| Lifecycle | §4, Algorithm 2 and §8.1, pp. 8, 10, 13 | Store-lock authorisation and safety filtering precede selection and reservation. Reserved receipts count as held. Commit rechecks authorisation and policy version. Cancellation covers failed checks or intercepted delivery. The feedback path represents record-based holdings and belief updates. |

## Scope and adaptation

- The brief's M₁ and M₂ are labelled a and a′ to follow the manuscript. Outcomes are release, degrade and refusal. The safe menu applies every policy attached to the assets involved. The safe-menu illustration applies both semantics. The future-task illustration isolates the coalition mechanism.
- The `W = {u₁, u₂, u₃}, k = 2` tutoring example is the requested constructed illustration. It differs from the manuscript's Figure 4 example. Under a, disclosure of u₃ to a₃ would allow {a₁, a₃} to cover W. Under a′, the three witness units remain spread over three students after that disclosure. The preference assumes the illustrated task contributes positive opportunity weight. The stacked belief strips use schematic probability shares. Shade identifies the same secret hypothesis across all views and both sides of the channel.
- Section 3 gives the covered-view condition. Sections 8.6 and 10 limit joint empirical support to single-attacker finite-event trajectories and report an exploratory multi-recipient limitation. Natural-language channel estimation and multi-recipient joint validation remain open.
- The output bundle contains the replacement figure and sources. The manuscript reference is the supplied PDF.

## Assets and licenses

- Four pixel sprites are reused from the supplied `Pictures/svg/svg2` collection. Tutor `cell_r3_c2.png`; students `cell_r1_c6.png`, `cell_r2_c2.png`, and `cell_r3_c4.png`. Publication rights for these supplied sprites have not been independently verified.
- Document, lock, puzzle and task shapes are reused from the local [visual asset register](../visual_assets/LICENSES.md). The original SVG paths and custom hand-drawn connectors use the existing CogniGuard design components. Handy Arrows supplied a visual reference for the earlier drawing style. [Handy Arrows gallery](https://github.com/Eronred/handy-arrows)
- The message icon is reused through the existing bubble component. [Pixelarticons message glyph and MIT source](https://github.com/halfmage/pixelarticons/blob/master/svg/message.svg) · [MIT notice used in the asset library](../visual_assets/message_bubbles/Pixelarticons-MIT.txt)
- IBM Plex Sans and IBM Plex Mono are embedded in the editable SVG and subset in the PDF. [IBM Plex Sans OFL notice](fonts/IBMPlexSans-OFL.txt) · [IBM Plex Mono OFL notice](fonts/IBMPlexMono-OFL.txt) · [IBM Plex upstream](https://github.com/IBM/plex)
- Math text uses the locally available STIX Two Math with mathematical italic and script glyphs. [STIX Two Math upstream and OFL](https://github.com/stipub/stixfonts)

## Rebuild

From this directory on macOS, using the sibling CogniGuard style library and the supplied sprite collection:

```sh
python3 build_figure2.py
swift render_figure2.swift cogniguard_overview.svg cogniguard_overview.pdf cogniguard_overview.png
```

The SVG has editable text and paths. The four supplied pixel sprites remain embedded bitmap assets. The PDF is a single page of 504 × 218.53 pt and the PNG is 3600 × 1561 px. The figure ratio is approximately 2.31:1.
