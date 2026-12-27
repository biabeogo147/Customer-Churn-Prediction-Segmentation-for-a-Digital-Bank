# Deck: Customer Churn Prediction & Segmentation for a Digital Bank — Defense Deck (IT4063E)

## 0. Dials
DENSITY: 3 | MOTION: 1 | VARIANCE: 7

## 1. Format and engine
Aspect: 16:9 | Engine: LaTeX Beamer (XeLaTeX) over official `beamerthemeHUST` (red, 16:9, `useStyleLogoOnly`)

## 2. Narrative arc (titles-only test)
1. Cover: Customer Churn Prediction & Segmentation for a Digital Bank
2. App logins recover after an outage, but cash inflows stay depressed — exposing Silent Churn.
3. Cleaning removes 120 replay duplicates (+2.1% inflation) without erasing 502 missing logins.
4. Silent Churn rises 2.3x in exposed accounts while static Kaggle churn tracks age and product count.
5. Financial features lift Q1 Average Precision by +0.0293 in 15 of 15 paired folds.
6. Six production feature families capture liquidity exit and app friction before balances fall.
7. Leakage-free evaluation separates Kaggle (AP 0.661) from noisy Q1 churn (AP 0.177, ceiling 0.549).
8. Five stable K-Means segments (ARI 0.952) place 102 of 150 top-risk contacts in Payroll Interruption.
9. Positive-net selection doubles expected return (EUR 1,139.84 vs EUR 505.54) in 24 of 27 scenarios.
10. Keyless GitHub OIDC deploys non-root FastAPI and Streamlit containers behind Caddy HTTPS.
11. When inputs fall Out-of-Distribution, POST /api/score winsorizes edge cases and abstains on severe OOD.
12. Q2 monitoring separates a 21.2% login outage from financial disruption (71 payroll migrations).
13. Four banking data-shift regimes demand distinct responses — never retrain on telemetry loss.
14. A seven-stage gated lifecycle governs every model from ledger checks to champion–challenger promotion.
15. Live verification exercises all four dashboard views and live OOD abstention on Swagger /api/docs.
16. Next step: validate incremental uplift in a three-arm randomized pilot before scaling outreach.

## 3. Signature element (mandatory, exactly one)
**HUST-Red Assertion Header + Slate/Teal Evidence Callout Strip** — every analytical slide states one falsifiable assertion in the HUST red header bar and pairs a single visual/table anchor with exact sample denominators in a subtle muted footer.

## 4. Palette and typography
- Brand Primary: HUST Red `#CE1628` (alerts, risk highlights, headers)
- Structural Dark: Deep Slate `#14233E` (primary tables, structural diagrams)
- Action / Positive Accent: Bank Teal `#0F766E` (verified wins, positive-net, healthy gates)
- Neutral Muted: Slate Gray `#64748B` (denominators, footnotes, baselines)
- Typography: Clean sans-serif (`DejaVu Sans` / `Liberation Sans`) + monospace (`DejaVu Sans Mono`) for endpoints and status codes.

## 5. Archetype system
Cover · Big-Stat + Timeline · 2-Zone Comparison · Chart + Callout · Feature Roadmap Table · Architecture Diagram · 5-Tier Decision Contract Table · 4-Regime Matrix · Hand-Built TikZ 7-Stage Pipeline · Demo Script · Action Close + Team Ownership.

## 6. Anti-patterns (BANNED)
Zero bullet soup; zero empty Agenda or Thank-You slides; zero emojis; zero 3D/rainbow charts; zero AI buzzwords; zero unverified numbers.
