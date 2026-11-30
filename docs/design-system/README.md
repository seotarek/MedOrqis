# MedOrqis Design Systems — Engineering Specification

MedOrqis ships **seven purpose-built design systems**, each with its own palette, typography, geometry, signature motif, and interaction grammar. They are not reskins of a common template: each system encodes a different clinical context.

| System | ID | Context | Signature motif | Typography |
| :--- | :--- | :--- | :--- | :--- |
| **Vitals** | `vitals` | Longitudinal monitoring, measurement surfaces | Waveform baseline on a measurement grid | IBM Plex Sans |
| **Triage** | `triage` | Emergency response, red flags, escalation | Hard severity rail + hazard hatch | Barlow Condensed |
| **Atlas** | `atlas` | Evidence, citation, guidelines, research | Folio margin + GRADE evidence badge | Newsreader |
| **Cobalt** | `cobalt` | Audit trails, registries, administration | Blueprint registration + tabular numerals | IBM Plex Sans |
| **Serein** | `serein` | Patient-facing, neurodiverse, low-stimulation | Quiet halo + 48px targets + zero motion | Atkinson Hyperlegible |
| **Meridian** | `meridian` | High-density operations dashboards | Registration grid + 3px status rail + tabular numerals | IBM Plex Sans |
| **Asepsis** | `asepsis` | Perioperative checklists, sterile-field safety | Checklist rail + inset marker | Source Sans 3 |

## Architecture

```
design_system/
  systems/{vitals,triage,atlas,cobalt,serein,meridian,asepsis}.json  # W3C DTCG source of truth (3 tiers)
  compiler.py                         # deterministic CSS compiler
  generated/{id}.css                   # committed, byte-reproducible CSS
  generated/manifest.json              # SHA-256 of every generated artifact
  fsm/component-states.json            # four component state machines
gates/
  contrast_gate.py                     # WCAG 2.2 AAA text / AA UI math
  token_gate.py                        # DTCG tier, reference and theme symmetry
  bidi_gate.py                         # RTL dir/lang, bdi isolation, no flips
  a11y_gate.py                         # WCAG 2.2 names, focus, 44px targets
  performance_gate.py                  # CSS byte budgets, no external requests
  visual_gate.py                       # snapshot spec integrity and selectors
  css_contract_gate.py                 # compiled component contract and syntax
  release_gate.py                      # semver manifest vs actual systems/gates
  docs_freshness_gate.py               # human copy vs machine-readable truth
  system_registry_gate.py              # every system wired into all surfaces
  motion_theme_gate.py                 # color-scheme and reduced-motion contract
  evidence_gate.py                     # evidence matches orchestrator registry
  manifest_gate.py                     # compiled artifact SHA-256 manifest
  logical_gate.py                      # zero physical CSS axes
  fsm_gate.py                          # reachability, deadlocks, async locks
  antislop_gate.py                     # generic gradients, emoji, raw hex
  layout_gate.py                       # media dimensions + 32-node DOM depth
  security_gate.py                     # stdlib SAST, fail-closed
  run_all_gates.py                     # parallel orchestrator + evidence
```

## Token tiers

1. **Primitive** — raw color ramps, spacing, radii, fonts, durations.
2. **Semantic** — `:root` light scope and `[data-md-theme='dark']` dark scope; every semantic token is a DTCG reference to a primitive.
3. **Component** — generated `.md-surface`, `.md-signature`, `.md-button`, all expressed exclusively with `var(--md-sys-*)` and CSS logical properties.

Compile and verify:

```bash
python3 design_system/compiler.py
python3 design_system/compiler.py --check   # fails if generated CSS is stale
python3 gates/run_all_gates.py              # all eighteen gates, real exit codes
```

## Contrast governance

The contrast gate recomputes relative luminance from the DTCG JSON with the WCAG formula. It does not trust any claimed ratio. Text pairs must reach **7:1 (AAA)** and UI component pairs **4.5:1 (AA)** in both themes. Failures block CI.

## FSM governance

Every interactive component is a typed graph. The gate proves:

- all states reachable from `initial`;
- no terminal/deadlock states;
- async states declare `isAsync` and have both success and failure exits;
- async states set `allowClick: false` (double-submission lock);
- required feedback states exist.

The showcase implements the same graph at runtime with an in-flight guard.

## Anti-slop and directional neutrality

No AI-indigo gradients, no raw emoji controls, no generic font stacks, no hardcoded hex outside token sources. All authored CSS uses `margin-inline`, `padding-inline`, `border-inline-start`, `min-block-size`, `min-inline-size` and logical border radii.

## Visual regression specification

`design_system/visual-snapshots.json` declares ten reproducible snapshots (both themes, all seven systems, the RTL page and the token registry). The visual gate verifies every case points to a real page, a compiled CSS file, and selectors that exist. The spec is tool-agnostic: any headless browser runner can consume it with the fixed viewport and reduced-motion defaults.

## Live showcase

Open `examples/golden-showcase/index.html` (or the published Pages path) to switch between all seven systems and both themes, and to exercise the FSM-driven calculator. The Arabic RTL counterpart is `examples/golden-showcase/ar.html`, which demonstrates `bdi`-isolated numeric/unit runs.

> Clinical disclaimer: these systems govern presentation only. They are not medical devices and do not replace licensed clinical review.
