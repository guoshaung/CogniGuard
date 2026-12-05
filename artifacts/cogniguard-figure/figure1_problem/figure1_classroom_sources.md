# Figure 1 sources

## Research and illustration

- Panel (a) illustrates how several individually permitted responses can reveal a private fact when combined. Patil, Stengel-Eskin and Bansal demonstrated this in a controlled multi-agent LLM benchmark. One of their examples links separate name, purchase and insurance records to infer a sensitive health fact. [The Sum Leaks More Than Its Parts, §1 and Figure 1](https://arxiv.org/html/2509.14284v1#S1)
- CogniGuard's `main2.pdf` uses public Eedi maths diagnostic questions and treats the identity of a sampled question as the protected asset (§8.1). It also reports a natural-language proof of existence on 148 scenarios derived from Sum Leaks (§8.3). The classroom, dialogue and question B in Figure 1 are constructed for illustration. See §9.3 for the manuscript's limits on natural-language guarantees.
- Panel (b) illustrates the protected observer's belief crossing a threshold even when the transcript supplies no complete witness. The plotted values (0.40, 0.50, 0.60, 0.80) and threshold (0.70) are illustrative. The trajectory is consistent with likelihood ratios 1.5, 1.5 and 8/3 for the observed events under a binary hypothesis. It is not a measured attack rate.
- Panel (c) replays an earlier state with a coalition bound of two. Student 1 holds the topic, Student 2 holds the format, and Student 3 holds neither. Giving Student 3 the format now makes a subsequent rubric disclosure unsafe because Students 1 and 3 together then cover the witness. Giving a public practice example now leaves the three required clues in three separate holdings after the same subsequent disclosure.

## Artwork and export

- The tables, planters, book piles, shelving and rug are adapted from Kenney's Roguelike Indoors (CC0). The local atlas was sourced from the mirror below. Its pixel runs were converted to editable SVG rectangles with `assets/read_room_tiles.swift`. [Original asset and license](https://kenney.nl/assets/roguelike-indoors) · [Atlas mirror and provenance](https://github.com/Two-Weeks-Team/openClawWorld/blob/main/packages/client/public/assets/kenney/ASSET_MAP.md)
- Tutor and student sprites are reused from the user's Figure 1 materials. This version clips the margins around each character. Independent publication rights for the supplied sprites were not verified.
- Original CogniGuard vector puzzle pieces and the existing hand-drawn Bézier arrow generator are reused. The classroom, cabinet, blackboard, chart and layout are drawn in `build_classroom_figure1.py`.
- The editable SVG carries embedded Source Sans 3, IBM Plex Mono and STIX Two Math. The portable SVG and PDF use outlines for all labels. The plot, furnishings, paths and labels remain vector artwork, with the pixel character sprites embedded as raster images.
