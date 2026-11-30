"""Script to generate realistic 5-page sample HR policy PDF and TXT for testing."""

import os
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.pdfgen import canvas
import pypdf

PAGES = [
    # Page 1
    [
        ("Title", "ACME GLOBAL TECHNOLOGIES"),
        ("Subtitle", "Employee Handbook & Corporate Human Resources Policies"),
        ("Meta", "Document ID: POL-HR-2026-V4 | Effective Date: January 1, 2026 | Scope: Global"),
        ("Heading", "1. Introduction, Scope & Standard Working Hours"),
        ("Body", "This handbook outlines the standard operating human resources policies and procedures applicable to all full-time, part-time, and contract personnel at Acme Global Technologies ('the Company'). All personnel are required to review, acknowledge, and adhere to these guidelines throughout their tenure."),
        ("Body", "1.1 Standard Working Hours: Standard working hours are Monday through Friday, 9:00 AM to 5:00 PM local time, totaling 40 working hours per week. Flexible working arrangements may be arranged with prior written approval from the departmental manager, provided that core collaboration hours are maintained."),
        ("Body", "1.2 Attendance & Portal Logging: All employees are required to log daily attendance and project hours using the Acme Internal HR Portal before 6:00 PM every Friday. Failure to submit timesheets for two consecutive pay periods may result in payroll processing delays."),
        ("Heading", "2. Code of Conduct & Workplace Ethics"),
        ("Body", "2.1 Professional Conduct: Acme Global Technologies is committed to maintaining a safe, inclusive, professional, and respectful environment free from harassment, discrimination, or retaliation of any kind."),
        ("Body", "2.2 Confidentiality & Non-Disclosure: Employees must safeguard all proprietary software, customer data, and trade secrets. Unauthorized disclosure or copying of internal source code or databases will result in immediate termination of employment and potential legal action."),
    ],
    # Page 2
    [
        ("Heading", "3. Annual Leave Policy"),
        ("Body", "3.1 Entitlement & Accrual: All full-time permanent employees are entitled to 20 working days of paid annual leave per calendar year (January 1 through December 31). Annual leave accrues on a pro-rata basis at the rate of 1.67 working days for each completed calendar month of active service. Part-time employees receive pro-rata leave corresponding to their contracted hours."),
        ("Body", "3.2 Request and Approval Procedure: Employees must submit leave requests through the Acme Internal HR Portal. For leave requests of three (3) or more consecutive working days, employees must submit requests at least two (2) weeks (14 calendar days) in advance. For shorter leave requests of one to two (1-2) working days, a minimum of 48 hours notice is required. All leave requests are subject to approval by the direct reporting manager, taking into account operational and project continuity."),
        ("Body", "3.3 Carry-Over Rules: Employees are strongly encouraged to utilize their full annual leave entitlement within the active calendar year. However, an employee may carry forward a maximum of five (5) unused annual leave days into the subsequent calendar year. Carried-over days must be fully utilized prior to March 31 of that following year. Any remaining unused leave beyond five days, or carried-over days not used before March 31, shall be forfeited without financial compensation."),
        ("Body", "3.4 Leave Encashment: Unused annual leave cannot be encashed or exchanged for cash compensation during ongoing employment. In the event of resignation or termination of employment, accrued and unused statutory annual leave up to the date of departure will be settled in the final paycheck."),
    ],
    # Page 3
    [
        ("Heading", "4. Sick Leave and Medical Absence"),
        ("Body", "4.1 Entitlement: Full-time employees are allocated ten (10) working days of paid sick leave per calendar year. Sick leave is available from the first day of employment and does not carry over into subsequent years."),
        ("Body", "4.2 Notification Requirements: In the event of unexpected illness or medical emergency, employees must notify their line manager and HR via email or Slack by no later than 9:30 AM on the first day of absence."),
        ("Body", "4.3 Medical Certification: For sick leave absences exceeding two (2) consecutive working days, employees must submit a signed medical certificate from a registered physician or healthcare practitioner upon returning to work. Repeated uncertified medical absences may result in a formal HR review."),
        ("Heading", "5. Parental & Compassionate Leave"),
        ("Body", "5.1 Primary Caregiver Parental Leave: Eligible full-time employees are entitled to sixteen (16) weeks of fully paid parental leave following the birth, adoption, or surrogacy placement of a child."),
        ("Body", "5.2 Secondary Caregiver Parental Leave: Eligible secondary caregivers are entitled to four (4) weeks of fully paid parental leave, which must be taken within twelve (12) months of the child's birth or placement."),
        ("Body", "5.3 Compassionate & Bereavement Leave: Up to five (5) consecutive paid working days are granted in the unfortunate event of the death of an immediate family member (spouse, child, parent, sibling). Up to two (2) paid days are granted for extended family members."),
    ],
    # Page 4
    [
        ("Heading", "6. Remote Work & Work From Home (WFH)"),
        ("Body", "6.1 Hybrid Work Eligibility: All full-time employees who have successfully completed their three-month probationary period are eligible to apply for the hybrid work model, permitting remote work up to two (2) days per week."),
        ("Body", "6.2 Core Working Hours: On remote working days, employees must remain accessible via Slack and email during core collaboration hours between 10:00 AM and 4:00 PM local time."),
        ("Body", "6.3 Home Office Equipment Stipend: The company provides a one-time reimbursement of up to $500 for ergonomic home workstation furniture and peripherals upon submission of receipts within 60 days of starting employment."),
        ("Heading", "7. Notice Period and Resignation"),
        ("Body", "7.1 Probationary Notice Period: During the initial three (3) month probationary period, employment may be terminated by either party with two (2) weeks written notice."),
        ("Body", "7.2 Confirmed Employee Notice Period: Following successful completion of probation, full-time employees are required to provide thirty (30) calendar days written notice of resignation to HR and their department lead."),
        ("Body", "7.3 Executive Notice Period: Employees at Director level or above must provide sixty (60) calendar days written notice."),
        ("Body", "7.4 Payment in Lieu & Garden Leave: Acme Global Technologies reserves the right to place departing employees on paid garden leave or provide payment in lieu of notice for the duration of the notice period."),
    ],
    # Page 5
    [
        ("Heading", "8. Travel & Expense Claims Policy"),
        ("Body", "8.1 Business Travel & Per Diem: Employees traveling on company business receive a daily meal per diem allowance of up to $75 per day. Alcoholic beverages and personal entertainment are non-reimbursable."),
        ("Body", "8.2 Mileage Reimbursement: Employees using their personal vehicle for pre-approved business travel are reimbursed at the standard rate of $0.65 per mile, excluding regular daily commute to the primary office."),
        ("Body", "8.3 Expense Claim Timelines & Receipts: All expense claims must be submitted through Concur within thirty (30) days of incurring the expense. Itemized VAT/tax receipts are mandatory for all claims over $25. Claims submitted beyond the 30-day window will be rejected."),
        ("Body", "8.4 Approval Authorization: Expenses up to $500 may be approved by the immediate team manager. Any individual expense exceeding $500 requires written approval from the Department Vice President or Finance Director."),
        ("Heading", "9. Disciplinary Policy & Grievance Mechanism"),
        ("Body", "9.1 Escalation Process: Workplace grievances should first be addressed informally with the direct manager. If unresolved, a formal written grievance may be filed with the HR Director, who will initiate a confidential inquiry within 5 business days."),
        ("Body", "9.2 Disciplinary Actions: Misconduct, insubordination, or repeated performance deficits will be addressed through a progressive 3-stage process: verbal warning, written performance improvement plan (PIP), and final termination."),
    ]
]


class NumberedCanvas(canvas.Canvas):
    """Canvas that performs a two-pass calculation to draw 'Page X of Y' footers."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_number(num_pages)
            canvas.Canvas.showPage(self)
        canvas.Canvas.save(self)

    def draw_page_number(self, page_count):
        self.saveState()
        self.setFont("Helvetica", 9)
        self.setFillColor(colors.HexColor("#718096"))
        page_text = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(612 - 54, 36, page_text)
        self.drawString(54, 36, "ACME GLOBAL TECHNOLOGIES - HR POLICIES (CONFIDENTIAL)")
        self.setStrokeColor(colors.HexColor("#E2E8F0"))
        self.setLineWidth(0.5)
        self.line(54, 48, 612 - 54, 48)
        self.restoreState()


def generate_pdf(pdf_path: str):
    doc = SimpleDocTemplate(
        pdf_path,
        pagesize=letter,
        leftMargin=54,
        rightMargin=54,
        topMargin=54,
        bottomMargin=60
    )
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=20,
        leading=24,
        textColor=colors.HexColor("#1A365D"),
        spaceAfter=6
    )
    subtitle_style = ParagraphStyle(
        'DocSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=12,
        leading=16,
        textColor=colors.HexColor("#2B6CB0"),
        spaceAfter=4
    )
    meta_style = ParagraphStyle(
        'DocMeta',
        parent=styles['Normal'],
        fontName='Helvetica-Oblique',
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#718096"),
        spaceAfter=14
    )
    heading_style = ParagraphStyle(
        'SectionHeading',
        parent=styles['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=13,
        leading=17,
        textColor=colors.HexColor("#2D3748"),
        spaceBefore=10,
        spaceAfter=6
    )
    body_style = ParagraphStyle(
        'BodyDark',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#2D3748"),
        spaceAfter=8
    )

    story = []

    for page_idx, elements in enumerate(PAGES):
        for el_type, text in elements:
            if el_type == "Title":
                story.append(Paragraph(text, title_style))
            elif el_type == "Subtitle":
                story.append(Paragraph(text, subtitle_style))
            elif el_type == "Meta":
                story.append(Paragraph(text, meta_style))
                story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#CBD5E0"), spaceAfter=12))
            elif el_type == "Heading":
                story.append(Paragraph(text, heading_style))
            elif el_type == "Body":
                story.append(Paragraph(text, body_style))
        if page_idx < len(PAGES) - 1:
            story.append(PageBreak())

    doc.build(story, canvasmaker=NumberedCanvas)


def generate_txt(txt_path: str):
    lines = []
    for page_idx, elements in enumerate(PAGES, start=1):
        lines.append(f"--- PAGE {page_idx} ---")
        for el_type, text in elements:
            if el_type in ("Title", "Subtitle"):
                lines.append(text.upper())
            elif el_type == "Heading":
                lines.append(f"\n{text}")
            elif el_type == "Meta":
                lines.append(f"[{text}]\n")
            else:
                lines.append(text)
        lines.append("\n")
    
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines).strip() + "\n")


def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    pdf_out = os.path.join(base_dir, "sample_hr_policy.pdf")
    txt_out = os.path.join(base_dir, "sample_hr_policy.txt")

    print(f"Generating {pdf_out}...")
    generate_pdf(pdf_out)
    print(f"Generating {txt_out}...")
    generate_txt(txt_out)

    # Validate generated PDF with pypdf
    reader = pypdf.PdfReader(pdf_out)
    num_pages = len(reader.pages)
    print(f"Validation: PDF has {num_pages} pages.")
    assert num_pages == 5, f"Expected 5 pages, got {num_pages}"

    for i, page in enumerate(reader.pages):
        text = page.extract_text()
        print(f"  Page {i+1}: extracted {len(text)} characters.")
        assert len(text) > 100, f"Page {i+1} has too little text"

    print("Success: Generated valid 5-page sample HR policy PDF and TXT.")


if __name__ == "__main__":
    main()
