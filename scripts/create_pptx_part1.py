"""Helper module for PPTX generation."""
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
import os

# Color scheme - dark professional theme
BG_DARK = RGBColor(0x1A, 0x1A, 0x2E)
BG_MID = RGBColor(0x16, 0x21, 0x3E)
ACCENT_BLUE = RGBColor(0x00, 0xD2, 0xFF)
ACCENT_GREEN = RGBColor(0x00, 0xFF, 0x88)
ACCENT_ORANGE = RGBColor(0xFF, 0x8C, 0x00)
ACCENT_RED = RGBColor(0xFF, 0x45, 0x45)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LIGHT_GRAY = RGBColor(0xBB, 0xBB, 0xCC)
GOLD = RGBColor(0xFF, 0xD7, 0x00)

BASE = '/home/binary_files/Documents/GitHub/malware-static-analysis'
RES = os.path.join(BASE, 'results')
CFG_DIR = os.path.join(RES, 'stability_report_cfg')
FCG_DIR = os.path.join(RES, 'stability_report_fcg')
FEAT_DIR = os.path.join(RES, 'feature_report_pe')

def set_slide_bg(slide, color=BG_DARK):
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color

def add_accent_bar(slide, top=Inches(0), color=ACCENT_BLUE):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), top, Inches(13.33), Inches(0.06))
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    shape.line.fill.background()

def add_text_box(slide, left, top, width, height, text, font_size=18, color=WHITE, bold=False, alignment=PP_ALIGN.LEFT):
    txBox = slide.shapes.add_textbox(left, top, width, height)
    tf = txBox.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = text
    p.font.size = Pt(font_size)
    p.font.color.rgb = color
    p.font.bold = bold
    p.alignment = alignment
    return tf

def add_title_slide(prs, title, subtitle):
    slide = prs.slides.add_slide(prs.slide_layouts[6])  # blank
    set_slide_bg(slide)
    add_accent_bar(slide, Inches(3.2), ACCENT_BLUE)
    add_accent_bar(slide, Inches(3.3), ACCENT_GREEN)
    add_text_box(slide, Inches(1), Inches(1.5), Inches(11), Inches(1.5), title, 40, WHITE, True, PP_ALIGN.CENTER)
    add_text_box(slide, Inches(1), Inches(3.5), Inches(11), Inches(1), subtitle, 20, LIGHT_GRAY, False, PP_ALIGN.CENTER)
    return slide

def add_section_slide(prs, title, subtitle=""):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_slide_bg(slide, BG_MID)
    add_accent_bar(slide, Inches(0))
    add_text_box(slide, Inches(1), Inches(2.5), Inches(11), Inches(1.5), title, 36, ACCENT_BLUE, True, PP_ALIGN.CENTER)
    if subtitle:
        add_text_box(slide, Inches(1), Inches(4), Inches(11), Inches(1), subtitle, 18, LIGHT_GRAY, False, PP_ALIGN.CENTER)
    return slide

def add_content_slide(prs, title, bullets, image_path=None):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_slide_bg(slide)
    add_accent_bar(slide, Inches(0), ACCENT_BLUE)
    # Title
    add_text_box(slide, Inches(0.5), Inches(0.2), Inches(12), Inches(0.7), title, 28, ACCENT_BLUE, True)
    # Content area
    if image_path and os.path.exists(image_path):
        # Left text, right image
        txBox = slide.shapes.add_textbox(Inches(0.5), Inches(1.1), Inches(5.5), Inches(5.5))
        tf = txBox.text_frame
        tf.word_wrap = True
        for i, b in enumerate(bullets):
            p = tf.add_paragraph() if i > 0 else tf.paragraphs[0]
            p.text = b
            p.font.size = Pt(14)
            p.font.color.rgb = WHITE
            p.space_after = Pt(6)
        slide.shapes.add_picture(image_path, Inches(6.3), Inches(1.1), Inches(6.5), Inches(5))
    else:
        txBox = slide.shapes.add_textbox(Inches(0.5), Inches(1.1), Inches(12), Inches(6))
        tf = txBox.text_frame
        tf.word_wrap = True
        for i, b in enumerate(bullets):
            p = tf.add_paragraph() if i > 0 else tf.paragraphs[0]
            p.text = b
            p.font.size = Pt(16)
            p.font.color.rgb = WHITE
            p.space_after = Pt(8)
    return slide

def add_image_slide(prs, title, image_path, caption=""):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_slide_bg(slide)
    add_accent_bar(slide, Inches(0), ACCENT_BLUE)
    add_text_box(slide, Inches(0.5), Inches(0.15), Inches(12), Inches(0.6), title, 26, ACCENT_BLUE, True)
    if os.path.exists(image_path):
        slide.shapes.add_picture(image_path, Inches(1.5), Inches(1.0), Inches(10), Inches(5.5))
    if caption:
        add_text_box(slide, Inches(1), Inches(6.6), Inches(11), Inches(0.5), caption, 12, LIGHT_GRAY, False, PP_ALIGN.CENTER)
    return slide

def add_table_slide(prs, title, headers, rows, col_widths=None):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_slide_bg(slide)
    add_accent_bar(slide, Inches(0), ACCENT_BLUE)
    add_text_box(slide, Inches(0.5), Inches(0.15), Inches(12), Inches(0.6), title, 26, ACCENT_BLUE, True)
    n_rows = len(rows) + 1
    n_cols = len(headers)
    tbl_w = Inches(11) if not col_widths else sum(col_widths)
    table_shape = slide.shapes.add_table(n_rows, n_cols, Inches(1), Inches(1.0), tbl_w, Inches(0.4 * n_rows))
    table = table_shape.table
    # Header
    for j, h in enumerate(headers):
        cell = table.cell(0, j)
        cell.text = h
        for p in cell.text_frame.paragraphs:
            p.font.size = Pt(13)
            p.font.bold = True
            p.font.color.rgb = WHITE
            p.alignment = PP_ALIGN.CENTER
        cell.fill.solid()
        cell.fill.fore_color.rgb = RGBColor(0x00, 0x5A, 0x8C)
    # Rows
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            cell = table.cell(i + 1, j)
            cell.text = str(val)
            for p in cell.text_frame.paragraphs:
                p.font.size = Pt(12)
                p.font.color.rgb = WHITE
                p.alignment = PP_ALIGN.CENTER
            cell.fill.solid()
            cell.fill.fore_color.rgb = BG_MID if i % 2 == 0 else BG_DARK
    return slide
