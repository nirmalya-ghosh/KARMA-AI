# Accessibility Specification — KARMA AI

KARMA AI targets **WCAG 2.2 AA** compliance and practical usability in noisy, sunlit, outdoor frontline conditions:

1. **Dual Modality:** Every voice prompt includes synchronized readable text captions and a text-input fallback for noisy sites or speech-impaired users.
2. **Large Touch Targets:** Field worker actions (`Mic`, `Camera`, `Upload`, `Confirm`, `Clarify`) enforce `>= 48px × 48px` hit targets.
3. **Typography & Multilingual Scripts:** `Noto Sans Bengali`, `Noto Sans Devanagari`, and `Noto Sans Oriya` prevent clipping or fallback tofu boxes.
4. **Contrast & Daylight Mode:** Semantic light (`#F7F9FC` / `#101828` / `#087F73`) and dark (`#080D14` / `#F1F5F9` / `#32D6BE`) themes verified for ≥ 4.5:1 text contrast.
5. **Non-Color Redundancy:** Status badges, validation outcomes, and graph nodes pair color with icons and text labels.
6. **Reduced Motion & Keyboard Navigation:** Respects `prefers-reduced-motion`; full keyboard navigation with visible focus rings across all 6 environments.
