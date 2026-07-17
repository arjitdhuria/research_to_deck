"""
deck_builder.py

Job: take the themes + bullets produced by synthesize.py and turn them
into an actual downloadable .pptx file using python-pptx.
"""

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor

# --- Simple color theme ---
ACCENT_COLOR = RGBColor(0x1F, 0x4E, 0x79)    # deep blue
TEXT_COLOR = RGBColor(0x2B, 0x2B, 0x2B)      # dark gray, easier to read than pure black
CITATION_COLOR = RGBColor(0x7A, 0x7A, 0x7A)  # muted gray for citations


def _add_citation_line(text_frame, source: str):
    """
    Add a small citation line right after a bullet point, e.g.:
    "— Lithium-Ion Battery Degradation Mechanisms..."
    Styled smaller, italic, and muted gray so it visually reads as a
    citation, not a regular bullet.
    """
    p = text_frame.add_paragraph()
    p.text = f"— {source}"
    p.font.size = Pt(12)
    p.font.italic = True
    p.font.color.rgb = CITATION_COLOR
    p.level = 1  # indents it slightly, visually nesting it under the bullet above


def build_deck(topic: str, slides_data: list[dict], output_path: str = "output.pptx"):
    """
    slides_data looks like:
    [
        {"theme": "Cost & Manufacturing", "bullets": [{"text": "...", "source": "..."}]},
        {"theme": "Safety Concerns", "bullets": [...]},
    ]
    """
    prs = Presentation()  # starts a blank presentation, default template

    # --- Title slide ---
    title_slide_layout = prs.slide_layouts[0]  # layout 0 = built-in "Title Slide"
    slide = prs.slides.add_slide(title_slide_layout)
    slide.shapes.title.text = f"Research Overview: {topic}"
    slide.placeholders[1].text = "Auto-generated from research paper synthesis"

    slide.shapes.title.text_frame.paragraphs[0].font.size = Pt(40)
    slide.shapes.title.text_frame.paragraphs[0].font.bold = True
    slide.shapes.title.text_frame.paragraphs[0].font.color.rgb = ACCENT_COLOR

    subtitle_shape = slide.placeholders[1]
    subtitle_shape.text_frame.paragraphs[0].font.size = Pt(18)
    subtitle_shape.text_frame.paragraphs[0].font.color.rgb = TEXT_COLOR

    # --- Agenda slide ---
    bullet_slide_layout = prs.slide_layouts[1]  # layout 1 = "Title and Content"
    agenda_slide = prs.slides.add_slide(bullet_slide_layout)
    agenda_slide.shapes.title.text = "Agenda"
    agenda_slide.shapes.title.text_frame.paragraphs[0].font.color.rgb = ACCENT_COLOR
    agenda_slide.shapes.title.text_frame.paragraphs[0].font.bold = True

    body = agenda_slide.placeholders[1].text_frame
    body.text = slides_data[0]["theme"] if slides_data else "No themes yet"
    body.paragraphs[0].font.size = Pt(22)
    body.paragraphs[0].font.color.rgb = TEXT_COLOR

    for item in slides_data[1:]:
        p = body.add_paragraph()
        p.text = item["theme"]
        p.font.size = Pt(22)
        p.font.color.rgb = TEXT_COLOR

    # --- One slide per theme ---
    for slide_data in slides_data:
        theme_slide = prs.slides.add_slide(bullet_slide_layout)
        theme_slide.shapes.title.text = slide_data["theme"]
        theme_slide.shapes.title.text_frame.paragraphs[0].font.color.rgb = ACCENT_COLOR
        theme_slide.shapes.title.text_frame.paragraphs[0].font.bold = True

        body = theme_slide.placeholders[1].text_frame
        bullets = slide_data.get("bullets", [])

        if not bullets:
            body.text = "No content generated for this theme."
            body.paragraphs[0].font.size = Pt(20)
            body.paragraphs[0].font.color.rgb = TEXT_COLOR
        else:
            first = bullets[0]
            body.text = first["text"]
            body.paragraphs[0].font.size = Pt(20)
            body.paragraphs[0].font.color.rgb = TEXT_COLOR
            _add_citation_line(body, first["source"])

            for bullet in bullets[1:]:
                p = body.add_paragraph()
                p.text = bullet["text"]
                p.font.size = Pt(20)
                p.font.color.rgb = TEXT_COLOR
                _add_citation_line(body, bullet["source"])

    # --- References slide ---
    ref_slide = prs.slides.add_slide(bullet_slide_layout)
    ref_slide.shapes.title.text = "References"
    ref_slide.shapes.title.text_frame.paragraphs[0].font.color.rgb = ACCENT_COLOR
    ref_slide.shapes.title.text_frame.paragraphs[0].font.bold = True

    all_sources = set()
    for slide_data in slides_data:
        for bullet in slide_data.get("bullets", []):
            all_sources.add(bullet["source"])

    ref_body = ref_slide.placeholders[1].text_frame
    sources_list = sorted(all_sources)
    if sources_list:
        ref_body.text = sources_list[0]
        ref_body.paragraphs[0].font.size = Pt(16)
        ref_body.paragraphs[0].font.color.rgb = TEXT_COLOR
        for source in sources_list[1:]:
            p = ref_body.add_paragraph()
            p.text = source
            p.font.size = Pt(16)
            p.font.color.rgb = TEXT_COLOR

    prs.save(output_path)
    print(f"Deck saved to {output_path}")


if __name__ == "__main__":
    from fetch_papers import fetch_papers
    from embed import build_chunk_index
    from vector_store import store_chunks
    from synthesize import propose_themes, generate_slide_content

    topic = "efficiency of battery storage in renewable energy systems"

    # Step 1: fetch papers (uses cache if already fetched before)
    papers = fetch_papers(topic, limit=10)

    # Step 2: chunk + embed + store in Chroma
    chunks = build_chunk_index(papers)
    store_chunks(chunks)

    # Step 3: propose themes based on the papers
    themes = propose_themes(papers, num_themes=4)
    print(f"Themes: {themes}\n")

    # Step 4: for each theme, retrieve relevant chunks + generate cited bullets
    slides_data = []
    for theme in themes:
        slide = generate_slide_content(theme)
        slides_data.append(slide)
        print(f"Generated content for: {theme}")

    # Step 5: build the actual .pptx from everything generated above
    build_deck(topic, slides_data)