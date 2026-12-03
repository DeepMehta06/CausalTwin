"""Adds the compact external-validation summary to the submission deck in place: one limitation bullet on slide 5, dataset and memory wording plus one footer block on slide 6, and matching speaker notes. No slides, charts, screenshots or layouts are added or changed. Idempotent. Run after make_submission.py."""
import copy
import sys
from pathlib import Path

from pptx import Presentation

PATH = Path(__file__).with_name("CausalTwin-Verified-Submission.pptx")
MARK = "External validation"

LIMIT_BULLET = "External benchmarks are weaker: Tennessee Eastman directed F1 0.13 (slide 6)"
DATASET = ("No external dataset in the application. Synthetic plant simulator (18 variables, 3 regimes): 6,000 training observations (3,000 nominal + 3,000 high_load), "
           "200 failing evaluation episodes, held-out degraded_cooling regime. Offline validation only: DoTime, CIPCaD-Bench, CausalTime (below).")
GPU = "No GPU: CPU only, one thread (BLAS and Numba pinned), laptop-class machine. Application memory was not profiled; the discovery step alone peaked at 205 MB in the offline study."
STRIP = ("External validation (offline study; the application runs engine V1). V1 on public benchmarks: DoTime lag-edge F1 0.35, Tennessee Eastman directed F1 0.13, CausalTime PCMCI+ timed out. "
         "Experimental V2 (feature branch, not in the application), DoTime sealed test, V1 to V2: lag F1 0.372 to 0.478, recall 0.242 to 0.376, intervention RMSE 0.484 to 0.427, "
         "effect-direction accuracy 0.593 to 0.703 (naive regression 0.770), 90% coverage 0.836 to 0.908; abstention answers 74% of intervention queries at 77% accuracy. "
         "V2 lowers original-simulator graph F1 from 0.965 to 0.812, so it is not production. Reports: docs/external-validation.md, docs/causal-engine-v2.md.")
NOTE5 = ("\n\nExternal validation (added): see slide 6 and README. The application is unchanged and runs engine V1. On public benchmarks V1 is weaker than on the project's simulator: "
         "DoTime lag-edge F1 0.35, Tennessee Eastman directed F1 0.13. Source: docs/external-validation.md.")
NOTE6 = ("\n\nExternal validation numbers (added): V1 rows from docs/external-validation.md; V2 rows from docs/causal-engine-v2.md (DoTime sealed test, 900 episodes, paired against V1; "
         "abstention accuracies are on the answered subset only). Original-simulator regression and benchmark failures are listed in the README. Peak working set 205 MB is the V1 discovery step on the simulator training data (external_validation/results/v2/regress_simulator.json).")


def set_text(par, text):
    runs = par.runs
    runs[-1].text = text
    for r in runs[:-1]:
        if r.text.strip() not in ("!", "▸"):
            r._r.getparent().remove(r._r)


def main():
    prs = Presentation(PATH)
    s5, s6 = prs.slides[4], prs.slides[5]
    if any(MARK in sh.text_frame.text for sh in s6.shapes if sh.has_text_frame):
        print("already applied")
        return
    lim = next(sh for sh in s5.shapes if sh.has_text_frame and sh.text_frame.text.startswith("! Synthetic plant"))
    last = lim.text_frame.paragraphs[-1]._p
    new = copy.deepcopy(last)
    last.addnext(new)
    set_text(lim.text_frame.paragraphs[-1], LIMIT_BULLET)
    for sh in s6.shapes:
        if not sh.has_text_frame:
            continue
        t = sh.text_frame.text
        if t.startswith("No external dataset."):
            set_text(sh.text_frame.paragraphs[0], DATASET)
        elif t.startswith("No GPU:"):
            set_text(sh.text_frame.paragraphs[0], GPU)
        elif t.startswith("Sources:"):
            src = sh
    footer = copy.deepcopy(src._element)
    src._element.addnext(footer)
    box = s6.shapes[-1]
    footer.nvSpPr.cNvPr.set("id", str(max(sh.shape_id for sh in s6.shapes) + 1))
    footer.nvSpPr.cNvPr.set("name", "External validation summary")
    box.top = src.top + int(src.height * 0.55)
    box.height = int(src.height * 1.3)
    set_text(box.text_frame.paragraphs[0], STRIP)
    s5.notes_slide.notes_text_frame.text += NOTE5
    s6.notes_slide.notes_text_frame.text += NOTE6
    prs.save(PATH)
    print("applied")


if __name__ == "__main__":
    sys.exit(main())
