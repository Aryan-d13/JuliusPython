# Julius Editorial Scoring Framework

This document outlines the heuristic scoring framework utilized by **Julius** to evaluate and rank candidate short-form video segments extracted from long-form content.

---

## 1. Editorial Philosophy

In digital short-form distribution (YouTube Shorts, Instagram Reels, TikTok), viewer retention drop-off occurs most steeply in the first **3 seconds**. Content that fails to create an immediate reason to keep watching is swiped away.

The Julius scoring rubric quantifies narrative mechanics, curiosity pacing, and emotional payoff into an **Editorial Retention Score** normalized from **1 to 100**.

> [!IMPORTANT]
> **Platform Performance Disclaimer:**
> The Julius Virality Score is an internal, qualitative editorial heuristic designed to prioritize cohesive storytelling, strong hooks, and standalone narrative closure. It **does not guarantee or predict actual platform algorithmic distribution**, subscriber growth, or organic view counts, which depend on external variables (creator reputation, platform trends, thumbnail, distribution timing).

---

## 2. Multi-Factor Evaluation Rubric (100 Points Total)

| Dimension | Points | Description |
| :--- | :--- | :--- |
| **Hook Strength** | **0 – 20 pts** | Compelling opening in the first 3 seconds. Uses a bold claim, surprising question, visual premise, or tension to arrest scrolling. |
| **Curiosity Gap** | **0 – 15 pts** | Creates an open loop in the viewer's mind that can only be resolved by watching the remainder of the clip. |
| **Story Completeness** | **0 – 15 pts** | Clear micro-arc: Beginning (Setup) $\rightarrow$ Middle (Progression) $\rightarrow$ End (Resolution/Payoff). No dangling pronouns. |
| **Information Density / Punch** | **0 – 15 pts** | High signal-to-noise ratio. Delivers concentrated educational insight, emotional resonance, or sharp humor without conversational filler. |
| **Relatability & Audience Appeal**| **0 – 15 pts** | Touches upon universal human experiences, aspirational ambitions, common struggles, or controversial talking points. |
| **Pacing & Delivery Cadence** | **0 – 10 pts** | Dynamic vocal inflection, natural speech rhythm, and energetic cadence without long awkward pauses. |
| **Shareability & Debate Potential**| **0 – 10 pts** | Induces viewers to tag friends, share in direct messages, or leave an opinionated comment. |

---

## 3. Standalone Completeness Score (1 – 10)

Separately from the Virality Score, each candidate receives a **Standalone Completeness Score** ($1$ to $10$):

- **10 (Fully Self-Contained):** The clip requires zero prior knowledge or external context. All entities, concepts, and subjects are clearly defined.
- **7 – 9 (High Independence):** Minor references to general topics, but the central takeaway and premise are completely understandable.
- **4 – 6 (Contextually Dependent):** Requires some understanding of the preceding discussion. Prone to ambiguity if viewed in isolation.
- **1 – 3 (Fragmented):** Starts mid-sentence, uses unresolved pronouns ("And so he told him..."), or cuts off before reaching a conclusion. **Rejected by Julius.**

---

## 4. Deduplication & Temporal Overlap Rules

When processing overlapping chunk windows or adjacent segments:
1. Two candidates with an intersection-over-shorter-duration temporal overlap exceeding **35%** are classified as competing duplicates.
2. The candidate with the higher composite score $(\text{virality\_score} \times 10 + \text{completeness\_score})$ is retained; the competing candidate is pruned.
3. All selected candidates have their start and end boundaries snapped to authoritative transcript word-level timestamps via `ClipBoundaryAligner`.

