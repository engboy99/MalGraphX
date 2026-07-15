"""Main runner to generate the progress evaluation PPTX."""
from pptx_helpers import create_prs
from pptx_slides_intro import add_intro_slides
from pptx_slides_results import add_result_slides
from pptx_slides_end import add_end_slides
import os

TOTAL_SLIDES = 17
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "progress_evaluation.pptx")

prs = create_prs()
add_intro_slides(prs, TOTAL_SLIDES)
add_result_slides(prs, TOTAL_SLIDES)
add_end_slides(prs, TOTAL_SLIDES)
prs.save(OUT)
print(f"Saved: {OUT}")
print(f"Total slides: {len(prs.slides)}")
