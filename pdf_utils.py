import os
import math
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Frame, PageTemplate, Flowable, NextPageTemplate
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT

class SectionBox(Flowable):
    """A custom Flowable to draw a styled box with content inside."""
    def __init__(self, width, content, styles, palette):
        Flowable.__init__(self)
        self.width = width
        self.content = content
        self.styles = styles
        self.palette = palette
        self.box_height = 0
        # Store calculated heights from wrap phase
        self.heading_h = 0
        self.description_h = 0
        self.code_h = 0

    def wrap(self, availWidth, availHeight):
        # Prepare content paragraphs with appropriate styles
        self.heading = Paragraph(f"<b>{self.content.get('subheading', 'Unnamed Section')}</b>", self.styles['CustomSubHeading'])
        self.description = Paragraph(f"{self.content.get('body', '# No description')}", self.styles['CustomBodyText'])
        self.code = Paragraph(self.content.get('code', '').replace('\n', '<br/>'), self.styles['CustomCode'])

        # Calculate and store the height required by the content
        self.heading_h = self.heading.wrap(self.width - 10*mm, availHeight)[1]
        self.description_h = self.description.wrap(self.width - 10*mm, availHeight)[1]
        self.code_h = self.code.wrap(self.width - 10*mm, availHeight)[1]
        
        self.box_height = self.heading_h + self.description_h + self.code_h + 15*mm  # Total height with padding
        return (self.width, self.box_height)

    def draw(self):
        self.canv.saveState()
        self.canv.setFillColor(self.palette['bg'])
        self.canv.setStrokeColor(self.palette['border'])
        self.canv.setLineWidth(0.5)
        self.canv.roundRect(0, 0, self.width, self.box_height, 3*mm, stroke=1, fill=1)
        
        y_pos = self.box_height - 7*mm  # Start drawing from top with padding
        
        # Use the stored heights for positioning
        self.heading.drawOn(self.canv, 5*mm, y_pos - self.heading_h)
        y_pos -= (self.heading_h + 2*mm)
        
        self.description.drawOn(self.canv, 5*mm, y_pos - self.description_h)
        y_pos -= (self.description_h + 2*mm)
        
        self.code.drawOn(self.canv, 5*mm, y_pos - self.code_h)
        
        self.canv.restoreState()

def create_pdf(topic: str, content: list, detail_level: str, palette: dict) -> str:
    """Generates the PDF file with dynamic columns and font sizes."""
    output_dir = "output"
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
    
    filename = os.path.join(output_dir, f"{topic.replace(' ', '_')}_cheatsheet.pdf")
    doc = SimpleDocTemplate(filename,
                            pagesize=(297*mm, 210*mm),  # Landscape
                            leftMargin=10*mm, rightMargin=10*mm,
                            topMargin=15*mm, bottomMargin=15*mm)

    # Adjust font sizes based on detail level
    if detail_level == "Basic":
        font_size_modifier = 0
    elif detail_level == "Detailed":
        font_size_modifier = -1
    else:  # Comprehensive
        font_size_modifier = -2

    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name='CustomTitle', parent=styles['Title'], fontName='Helvetica-Bold', fontSize=24, alignment=TA_LEFT, spaceAfter=8*mm, textColor=palette['text']))
    styles.add(ParagraphStyle(name='CustomSubHeading', parent=styles['h2'], fontName='Helvetica-Bold', fontSize=10 + font_size_modifier, textColor=palette['text']))
    styles.add(ParagraphStyle(name='CustomBodyText', parent=styles['BodyText'], fontName='Helvetica-Oblique', fontSize=8 + font_size_modifier, textColor=colors.HexColor("#4A5568") if palette['text'] != colors.HexColor("#EBF4FF") else colors.HexColor("#A0AEC0"), leading=10 + font_size_modifier))
    styles.add(ParagraphStyle(name='CustomCode', parent=styles['Code'], fontName='Courier', fontSize=8 + font_size_modifier, textColor=palette['text'], leading=9 + font_size_modifier))

    # Define column layout
    if detail_level == "Basic": num_cols = 2
    elif detail_level == "Detailed": num_cols = 3
    else: num_cols = 4
        
    col_width = (doc.width - (num_cols - 1) * 5*mm) / num_cols
    frames = [Frame(doc.leftMargin + i * (col_width + 5*mm), doc.bottomMargin, col_width, doc.height, id=f'col{i}') for i in range(num_cols)]
    
    # Create a page template with the frames
    multi_col_template = PageTemplate(id='MultiCol', frames=frames)
    doc.addPageTemplates([multi_col_template])
    
    # Build the story
    story = [NextPageTemplate('MultiCol'), Paragraph(f"<b>{topic.title()} Cheatsheet</b>", styles['CustomTitle'])]
    
    for item in content:
        box = SectionBox(col_width, item, styles, palette)
        story.append(box)
        story.append(Spacer(1, 4*mm)) # Space between boxes

    doc.build(story)
    return filename
