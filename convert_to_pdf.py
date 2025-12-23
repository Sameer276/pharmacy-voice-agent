from fpdf import FPDF
import re

# Path to the markdown file
md_path = r"C:\Users\LOQ\.gemini\antigravity\brain\b240f176-823e-49d2-95b0-26e0c70e624d\walkthrough.md"
pdf_output = r"C:\Users\LOQ\OneDrive\Desktop\Projects\Voice-agent\Voice_Agent_Walkthrough.pdf"

# Read markdown content
with open(md_path, 'r', encoding='utf-8') as f:
    md_content = f.read()

# Create PDF
pdf = FPDF()
pdf.set_auto_page_break(auto=True, margin=15)
pdf.add_page()

# Add Unicode font
pdf.add_font('DejaVu', '', 'C:/Windows/Fonts/arial.ttf', uni=True)
pdf.add_font('DejaVu', 'B', 'C:/Windows/Fonts/arialbd.ttf', uni=True)
pdf.add_font('Consolas', '', 'C:/Windows/Fonts/consola.ttf', uni=True)

def clean_text(text):
    """Remove markdown syntax and clean text for PDF"""
    # Remove mermaid blocks
    text = re.sub(r'```mermaid[\s\S]*?```', '[Diagram - see original markdown file]', text)
    # Remove code blocks but keep content
    text = re.sub(r'```\w*\n', '', text)
    text = re.sub(r'```', '', text)
    # Remove links but keep text
    text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)
    # Remove bold/italic markers
    text = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)
    text = re.sub(r'\*([^*]+)\*', r'\1', text)
    # Remove inline code backticks
    text = re.sub(r'`([^`]+)`', r'\1', text)
    return text.strip()

lines = md_content.split('\n')
in_code_block = False
in_mermaid = False
code_content = []

for line in lines:
    try:
        # Handle code blocks
        if line.startswith('```'):
            if in_code_block or in_mermaid:
                # End of code block
                in_code_block = False
                in_mermaid = False
                if code_content:
                    pdf.set_font('Consolas', '', 7)
                    pdf.set_fill_color(45, 45, 45)
                    pdf.set_text_color(248, 248, 242)
                    for code_line in code_content:
                        # Truncate long lines
                        if len(code_line) > 90:
                            code_line = code_line[:87] + '...'
                        pdf.cell(0, 4, code_line if code_line else ' ', ln=True, fill=True)
                    pdf.set_text_color(0, 0, 0)
                    code_content = []
                    pdf.ln(2)
            else:
                # Start of code block
                if 'mermaid' in line:
                    in_mermaid = True
                    pdf.set_font('DejaVu', '', 9)
                    pdf.set_text_color(100, 100, 100)
                    pdf.cell(0, 6, '[Diagram - please view in markdown viewer]', ln=True)
                    pdf.set_text_color(0, 0, 0)
                else:
                    in_code_block = True
            continue
        
        if in_mermaid:
            continue
            
        if in_code_block:
            code_content.append(line)
            continue
        
        # Handle headers
        if line.startswith('# '):
            pdf.set_font('DejaVu', 'B', 18)
            pdf.set_text_color(44, 62, 80)
            pdf.ln(4)
            pdf.multi_cell(0, 10, clean_text(line[2:]))
            pdf.set_draw_color(52, 152, 219)
            pdf.line(10, pdf.get_y(), 200, pdf.get_y())
            pdf.ln(2)
        elif line.startswith('## '):
            pdf.set_font('DejaVu', 'B', 14)
            pdf.set_text_color(52, 73, 94)
            pdf.ln(6)
            pdf.multi_cell(0, 8, clean_text(line[3:]))
            pdf.set_draw_color(189, 195, 199)
            pdf.line(10, pdf.get_y(), 200, pdf.get_y())
            pdf.ln(2)
        elif line.startswith('### '):
            pdf.set_font('DejaVu', 'B', 12)
            pdf.set_text_color(127, 140, 141)
            pdf.ln(4)
            pdf.multi_cell(0, 7, clean_text(line[4:]))
        elif line.startswith('#### '):
            pdf.set_font('DejaVu', 'B', 11)
            pdf.set_text_color(149, 165, 166)
            pdf.ln(2)
            pdf.multi_cell(0, 6, clean_text(line[5:]))
        elif line.startswith('---'):
            pdf.set_draw_color(236, 240, 241)
            pdf.line(10, pdf.get_y() + 3, 200, pdf.get_y() + 3)
            pdf.ln(6)
        elif line.startswith('| '):
            # Table row
            pdf.set_font('DejaVu', '', 8)
            pdf.set_text_color(0, 0, 0)
            cells = [c.strip() for c in line.split('|')[1:-1]]
            if cells and not all(c.replace('-', '').replace(':', '') == '' for c in cells):
                col_width = 60
                for i, cell in enumerate(cells[:3]):  # Max 3 columns
                    cell_text = clean_text(cell)[:25]  # Truncate
                    pdf.cell(col_width, 6, cell_text, border=1)
                pdf.ln()
        elif line.startswith('- ') or line.startswith('* '):
            pdf.set_font('DejaVu', '', 9)
            pdf.set_text_color(51, 51, 51)
            bullet_text = clean_text(line[2:])
            if bullet_text:
                pdf.cell(5, 5, chr(8226), ln=False)
                pdf.multi_cell(0, 5, bullet_text)
        elif line.strip():
            # Regular paragraph
            pdf.set_font('DejaVu', '', 9)
            pdf.set_text_color(51, 51, 51)
            cleaned = clean_text(line)
            if cleaned:
                pdf.multi_cell(0, 5, cleaned)
        else:
            pdf.ln(1)
    except Exception as e:
        # Skip problematic lines
        continue

# Save PDF
pdf.output(pdf_output)
print(f"PDF created successfully: {pdf_output}")
