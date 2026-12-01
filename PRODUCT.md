# Product

<!-- impeccable:product-schema 1 -->

> Inferred from the written project brief and repository, not from an interview. The user instructed autonomous decisions; every statement below is a hypothesis to confirm.

## Platform

web

## Stack

Fixed by the brief: Next.js, TypeScript, Tailwind CSS, shadcn/ui, React Flow, Recharts; FastAPI backend; Docker Compose for local delivery.

## Users

Primary: hackathon judges and technical reviewers who open the app once, with no prior context, and need to understand within minutes whether the system finds causes rather than correlations. Secondary: process or reliability engineers who would use a causal twin to decide what to change on a failing system.

## Product Purpose

CausalTwin-Verified discovers why a (simulated) industrial system is heading toward failure, finds the smallest corrective change to controllable variables, and verifies the change in a simulator with known ground truth, next to the changes that correlation-based approaches would suggest. Success is a reviewer who can see, with measured numbers, where it works and where it does not.

## Positioning

Closes the loop: a recommended intervention is replayed in a ground-truth simulator and compared with correlation, SHAP and random baselines at equal effort. Existing causal libraries supply the pieces; this product supplies the verified recommendation and the evaluation.

## Operating Context

Synthetic 18-variable plant with three operating regimes (one held out), a decoy control that tracks ambient temperature, and a feedback-driven coolant loop. Everything runs offline on CPU. The simulator's causal graph is hidden from every discovery and recommendation module and revealed only for evaluation.

## Capabilities and Constraints

PCMCI+ discovery, structural causal model with do-operator, calibrated failure-risk model, minimal-intervention optimizer over actuatable variables, hidden-confounding warning layer, closed-loop verification, baselines, 200-episode evaluation. Not claimed: proof of causal identification, detection of every hidden confounder, results on real plant data. All displayed numbers must come from real computation.

## Evidence on Hand

Feasibility spike results in `spike/` (linear-Gaussian system, 20 seeds): confounding check detects 15 / 25 / 70 / 100 percent at T = 500 / 1000 / 2000 / 5000, no false alarms in 80 observed runs. No real-world datasets, customers, or benchmarks exist and none may be invented.

## Product Principles

1. Show measured numbers or nothing; never decorate a result.
2. State limits where the claim is made, not in a footer.
3. A warning that says "not detected" must never read as "safe".
4. Every control names its action; every failure names the cause and the recovery.
5. Ground truth is evaluation-only and visibly labelled when shown.

## Accessibility & Inclusion

Keyboard-operable controls, visible focus, WCAG AA contrast, reduced-motion respected, no meaning carried by colour alone.
