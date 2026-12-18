# UI/UX Design System — KARMA AI

## 1. Brand Identity

**Name:** KARMA AI — *Knowledge-Assisted Reality and Multimodal Assessment*  
**Tagline:** *Every voice heard. Every observation verified.*

The custom KARMA mark (`KarmaLogo`) fuses four visual motifs inside a crisp geometric emblem:
1. A stylized **K** anchor stroke.
2. A **voice waveform** cadence on the left stem.
3. **Connected evidence nodes** at the vertices.
4. A **verification check** inflection on the upper-right arm.

Delivered as modular React SVG components supporting primary color, monochrome, dark-mode, light-mode, compact sidebar icon, favicon, and animated loading pulse.

---

## 2. Semantic Color Tokens

### Dark Enterprise Theme (Default Command/Labs/Review & High-Focus Mode)
| Token | Hex | Usage |
|---|---|---|
| `--bg-primary` | `#080D14` | Canvas background |
| `--bg-secondary` | `#0D1520` | Sidebars, headers, secondary panels |
| `--bg-elevated` | `#131E2B` | Cards, popovers, inspector panels |
| `--border-default` | `#263444` | Hairlines, panel dividers, inputs |
| `--accent-primary` | `#32D6BE` | Primary interactive CTAs, verified states, active waveform |
| `--accent-secondary` | `#5B8CFF` | Graph links, reviewer highlights, secondary actions |
| `--text-primary` | `#F1F5F9` | Primary headings and body |
| `--text-secondary` | `#9AA9BA` | Labels, metadata, captions |
| `--status-success` | `#22C55E` | Passed deterministic rules, verified provenance |
| `--status-warning` | `#F59E0B` | Clarification needed, low confidence, unverified |
| `--status-critical` | `#EF4444` | Blocking contradiction, unreadable evidence, authority refusal |

### Light Enterprise Theme (Default Outdoor Field Visibility Option)
| Token | Hex | Usage |
|---|---|---|
| `--bg-primary` | `#F7F9FC` | High-legibility daylight canvas |
| `--bg-surface` | `#FFFFFF` | Cards and checklist containers |
| `--bg-elevated` | `#F0F4F8` | Nested sections and table headers |
| `--border-default` | `#DCE4EC` | Clean structural dividers |
| `--text-primary` | `#101828` | High-contrast body copy |
| `--text-secondary` | `#475569` | Secondary descriptions |
| `--accent-primary` | `#087F73` | Accessible teal primary accent (WCAG AA compliant on white) |
| `--accent-secondary` | `#2563EB` | Interactive blue links and selections |

**Non-Color Redundancy Rule:** Status badges, validation chips, and graph nodes always pair color with an explicit icon and text label (`Passed`, `Conflict`, `Missing`, `Escalated`).

---

## 3. Typography System

- **UI Sans:** `Inter` / `Geist`
- **Brand Headings:** `Manrope`
- **Technical / IDs / Metrics / Hashes:** `JetBrains Mono`
- **Indian Scripts:** `Noto Sans Bengali`, `Noto Sans Devanagari`, `Noto Sans Oriya` loaded cleanly via Next.js font optimization to prevent missing glyphs, clipping, or broken line-wrapping.

---

## 4. Layout & Accessibility Standards (WCAG 2.2 AA)

- **KARMA Field:** Mobile-first single-column voice workspace with `≥ 48px × 48px` touch targets for gloved/outdoor use, sticky bottom action bar, text fallback alongside voice, and daylight high-contrast theme toggle.
- **KARMA Review:** Desktop 12-column three-panel split (Checklist/Issues | Extracted Observations & Validation | Resizable Evidence Viewer with source highlighting).
- **Motion:** Functional state transitions only (microphone waveform, streaming transcript reveal, upload progress, graph node focus). Respects `prefers-reduced-motion: reduce`.
