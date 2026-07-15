"""Convert project_report.md to a styled HTML file for PDF export."""
import markdown
import os
import base64
import re

INPUT_FILE = "project_report.md"
OUTPUT_FILE = "project_report.html"

def embed_images(html_content, base_dir):
    """Replace local image paths with base64-embedded data URIs so the PDF is self-contained."""
    img_pattern = re.compile(r'<img\s+[^>]*src="([^"]+)"[^>]*/?>|<img\s+[^>]*src="([^"]+)"[^>]*>')
    
    def replace_img(match):
        src = match.group(1) or match.group(2)
        if src.startswith(('http://', 'https://', 'data:')):
            return match.group(0)
        
        img_path = os.path.join(base_dir, src.replace('/', os.sep))
        if os.path.exists(img_path):
            ext = os.path.splitext(img_path)[1].lower()
            mime_map = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', 
                       '.gif': 'image/gif', '.svg': 'image/svg+xml', '.webp': 'image/webp'}
            mime = mime_map.get(ext, 'image/png')
            with open(img_path, 'rb') as f:
                data = base64.b64encode(f.read()).decode('utf-8')
            return match.group(0).replace(src, f'data:{mime};base64,{data}')
        else:
            print(f"  ⚠ Image not found: {img_path}")
            return match.group(0)
    
    return img_pattern.sub(replace_img, html_content)


def main():
    base_dir = os.path.dirname(os.path.abspath(INPUT_FILE)) or '.'
    
    with open(INPUT_FILE, 'r', encoding='utf-8') as f:
        md_content = f.read()
    
    # Convert markdown to HTML
    md = markdown.Markdown(extensions=[
        'tables',
        'fenced_code',
        'codehilite',
        'toc',
        'attr_list',
        'md_in_html',
    ], extension_configs={
        'codehilite': {'css_class': 'highlight', 'guess_lang': False},
        'toc': {'permalink': False},
    })
    
    body_html = md.convert(md_content)
    
    # Embed local images as base64
    body_html = embed_images(body_html, base_dir)
    
    # Full styled HTML document
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Static Analysis of Malware Binary Files Using Graph-Based Machine Learning</title>
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');

:root {{
    --bg: #ffffff;
    --text: #1a1a2e;
    --text-secondary: #555;
    --accent: #2563eb;
    --accent-light: #dbeafe;
    --border: #e5e7eb;
    --code-bg: #f8f9fa;
    --table-header: #1e293b;
    --table-stripe: #f8fafc;
}}

* {{ margin: 0; padding: 0; box-sizing: border-box; }}

body {{
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    font-size: 11pt;
    line-height: 1.7;
    color: var(--text);
    background: var(--bg);
    max-width: 210mm;
    margin: 0 auto;
    padding: 20mm 18mm;
}}

/* Headings */
h1 {{
    font-size: 22pt;
    font-weight: 700;
    color: var(--table-header);
    margin-bottom: 8px;
    padding-bottom: 10px;
    border-bottom: 3px solid var(--accent);
    line-height: 1.3;
}}

h2 {{
    font-size: 16pt;
    font-weight: 600;
    color: var(--table-header);
    margin-top: 30px;
    margin-bottom: 12px;
    padding-bottom: 6px;
    border-bottom: 2px solid var(--border);
    page-break-after: avoid;
}}

h3 {{
    font-size: 13pt;
    font-weight: 600;
    color: #334155;
    margin-top: 22px;
    margin-bottom: 8px;
    page-break-after: avoid;
}}

h4 {{
    font-size: 11pt;
    font-weight: 600;
    color: #475569;
    margin-top: 16px;
    margin-bottom: 6px;
    page-break-after: avoid;
}}

/* Paragraphs */
p {{
    margin-bottom: 10px;
    text-align: justify;
}}

/* Blockquotes */
blockquote {{
    border-left: 4px solid var(--accent);
    background: var(--accent-light);
    padding: 12px 16px;
    margin: 14px 0;
    border-radius: 0 6px 6px 0;
    font-style: italic;
    color: #1e40af;
}}

blockquote p {{
    margin-bottom: 0;
}}

/* Tables */
table {{
    width: 100%;
    border-collapse: collapse;
    margin: 14px 0;
    font-size: 9.5pt;
    page-break-inside: avoid;
}}

thead th {{
    background: var(--table-header);
    color: white;
    padding: 8px 10px;
    text-align: left;
    font-weight: 600;
    font-size: 9pt;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}}

tbody td {{
    padding: 7px 10px;
    border-bottom: 1px solid var(--border);
}}

tbody tr:nth-child(even) {{
    background: var(--table-stripe);
}}

tbody tr:hover {{
    background: #e8f0fe;
}}

/* Code */
code {{
    font-family: 'JetBrains Mono', 'Consolas', monospace;
    font-size: 9pt;
    background: var(--code-bg);
    padding: 2px 5px;
    border-radius: 3px;
    border: 1px solid var(--border);
}}

pre {{
    background: #1e293b;
    color: #e2e8f0;
    padding: 14px 18px;
    border-radius: 8px;
    overflow-x: auto;
    margin: 14px 0;
    font-size: 9pt;
    line-height: 1.5;
    page-break-inside: avoid;
}}

pre code {{
    background: none;
    border: none;
    padding: 0;
    color: inherit;
    font-size: inherit;
}}

/* Lists */
ul, ol {{
    margin: 8px 0 12px 24px;
}}

li {{
    margin-bottom: 4px;
}}

/* Images */
img {{
    max-width: 100%;
    height: auto;
    display: block;
    margin: 14px auto;
    border-radius: 6px;
    border: 1px solid var(--border);
    page-break-inside: avoid;
}}

/* Horizontal rules */
hr {{
    border: none;
    height: 2px;
    background: linear-gradient(90deg, var(--accent), var(--border), var(--accent));
    margin: 30px 0;
}}

/* Strong and emphasis */
strong {{
    font-weight: 600;
    color: var(--table-header);
}}

em {{
    font-style: italic;
}}

/* Links */
a {{
    color: var(--accent);
    text-decoration: none;
}}

/* Print styles */
@media print {{
    body {{
        padding: 0;
        font-size: 10pt;
    }}
    
    h1 {{ page-break-before: avoid; }}
    h2 {{ page-break-before: auto; }}
    
    img {{
        max-width: 90%;
        page-break-before: auto;
        page-break-after: auto;
        page-break-inside: avoid;
    }}
    
    table, pre, blockquote {{
        page-break-inside: avoid;
    }}
    
    @page {{
        margin: 20mm 15mm;
        size: A4;
    }}
}}

/* Highlight / code highlight */
.highlight {{
    background: var(--code-bg);
    padding: 12px;
    border-radius: 6px;
    overflow-x: auto;
}}

/* TOC styling */
.toc {{
    background: #f8fafc;
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 16px 24px;
    margin: 20px 0;
}}

.toc ul {{
    list-style: none;
    margin-left: 16px;
}}

.toc > ul {{
    margin-left: 0;
}}
</style>
</head>
<body>
{body_html}
</body>
</html>"""
    
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        f.write(html)
    
    print(f"[OK] HTML generated: {os.path.abspath(OUTPUT_FILE)}")
    print(f"     Open this file in your browser and use Ctrl+P -> 'Save as PDF' to create the PDF.")
    print(f"     The file has embedded images and print-optimized styling.")


if __name__ == '__main__':
    main()
