# Proposed Methodology

**Status:** Proposed workflow only. This describes the intended product approach; no analytics engine, AI-generation engine, or coaching workspace is implemented.

```text
Coach intent
    → Declarative workspace specification
    → Capability validation
    → Deterministic analytics
    → Interactive coaching workspace
    → Evidence inspection
```

1. **Coach intent:** Capture the coaching question, game, opponent/context, and desired preparation task without assuming product behavior not yet specified.
2. **Declarative workspace specification:** Represent the approved workflow and its required inputs in an explicit, reviewable form.
3. **Capability validation:** Check that the selected task is supported and required inputs are available; surface unsupported requests and missing data instead of silently inventing values.
4. **Deterministic analytics:** Compute verified metrics from authorized, validated data using reproducible calculations, clear provenance, and explicit assumptions.
5. **Interactive coaching workspace:** Present approved analysis in a reusable workspace. Any generated application/template behavior remains subject to future product requirements and human review.
6. **Evidence inspection:** Allow coaches and reviewers to inspect source references, filters, limitations, and calculations supporting each finding.

For the planned League of Legends Category 2 focus, future approved workflows may support opponent draft preparation, Fearless Draft scenario validation, and contextual macro/objective scouting. Planned VALORANT workflows may analyze historical tactics, ability cast positions, and operator tendencies. These are not completed features or validated findings. An ability-cast position is not automatically a final landing position; unsupported predictions and counterfactual win probabilities must not be presented as fact.

The final methodology and any claims about analytical quality will be updated only after implementation and validation results exist.