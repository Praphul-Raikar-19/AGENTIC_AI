"""Generate realistic sample campus policy PDFs with explicit pages and sections.

Includes base handbook rules, valid superseding circulars, and intentional
inter-office circular conflicts to test RAG citation accuracy, conflict
detection, and human-in-the-loop escalation.
"""

from pathlib import Path
from fpdf import FPDF


DOCUMENTS_DIR = Path(__file__).resolve().parent / "documents"


class CampusPDF(FPDF):
    def __init__(self, doc_title: str, doc_code: str, issued_by: str, effective_date: str):
        super().__init__()
        self.doc_title = doc_title
        self.doc_code = doc_code
        self.issued_by = issued_by
        self.effective_date = effective_date
        self.set_auto_page_break(auto=True, margin=18)

    def header(self):
        self.set_font("Helvetica", "B", 11)
        self.cell(0, 6, f"NORTHBRIDGE INSTITUTE OF TECHNOLOGY - {self.doc_code}", ln=True)
        self.set_font("Helvetica", "", 8.5)
        self.set_text_color(90, 90, 90)
        self.cell(
            0,
            5,
            f"{self.doc_title} | Issued by: {self.issued_by} | Effective: {self.effective_date}",
            ln=True,
        )
        self.set_draw_color(180, 180, 180)
        self.line(10, self.get_y() + 1, 200, self.get_y() + 1)
        self.ln(5)
        self.set_text_color(20, 20, 20)

    def footer(self):
        self.set_y(-13)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(110, 110, 110)
        self.cell(0, 8, f"{self.doc_code} | Page {self.page_no()}", align="C")

    def add_section(self, heading: str, paragraphs: list[str]):
        self.set_font("Helvetica", "B", 11)
        self.set_text_color(15, 55, 110)
        self.multi_cell(0, 6.5, heading)
        self.ln(1.5)
        self.set_font("Helvetica", "", 10)
        self.set_text_color(25, 25, 25)
        for p in paragraphs:
            self.multi_cell(0, 5.5, p)
            self.ln(2)
        self.ln(2)


def build_handbook():
    pdf = CampusPDF(
        doc_title="Academic Regulations & Campus Policy Handbook (2025-26)",
        doc_code="HANDBOOK-2025",
        issued_by="Academic Council",
        effective_date="2025-08-01",
    )

    # Page 1: Attendance
    pdf.add_page()
    pdf.add_section(
        "Section 1.1 Minimum Attendance Requirement",
        [
            "All full-time undergraduate and postgraduate students must maintain a minimum of 75% attendance in each registered theory course to be eligible to appear in the End-Semester Examinations (ESE).",
            "Attendance is computed from the official date of semester commencement until the last working day of instruction.",
        ],
    )
    pdf.add_section(
        "Section 1.2 Medical Condonation Policy",
        [
            "Students whose attendance in a theory course falls between 65% and 74.9% due to genuine hospitalization, surgery, or severe infectious illness may apply for medical condonation.",
            "Condonation applications require approval from the Dean of Academics accompanied by a registered medical practitioner's certificate submitted within 14 calendar days of medical recovery.",
        ],
    )
    pdf.add_section(
        "Section 1.3 Laboratory and Practical Attendance",
        [
            "Laboratory, studio, and workshop courses require a minimum of 80% attendance. Up to 5% condonation (down to 75%) may be granted by the Head of Department for documented medical emergencies.",
        ],
    )

    # Page 2: Examinations
    pdf.add_page()
    pdf.add_section(
        "Section 2.1 Evaluation Weightage and Passing Criteria",
        [
            "Each credit course is evaluated on 40% Continuous Internal Assessment (CIA) and 60% End-Semester Examination (ESE).",
            "A student must score at least 40% in the ESE and 50% in aggregate (CIA + ESE combined) to earn a passing grade.",
        ],
    )
    pdf.add_section(
        "Section 2.2 Regular and Late Examination Registration",
        [
            "Regular examination registration closes 21 calendar days prior to the start of End-Semester Examinations.",
            "Late examination registration is permitted up to 5 calendar days before the ESE start date upon payment of a late registration fee of INR 500.",
        ],
    )
    pdf.add_section(
        "Section 2.3 Supplementary Examinations",
        [
            "Students with uncleared backlog courses may register for up to 3 supplementary examinations per semester during the scheduled supplementary exam cycle.",
        ],
    )

    # Page 3: Fees
    pdf.add_page()
    pdf.add_section(
        "Section 3.1 Tuition Fee Payment Deadlines",
        [
            "Semester tuition and laboratory fees are payable on or before July 15 for the Odd Semester and December 15 for the Even Semester through the official student fee portal.",
        ],
    )
    pdf.add_section(
        "Section 3.2 Late Fee Penalties and Academic Hold",
        [
            "Payments received after the due date attract a late penalty of INR 100 per calendar day, capped at a maximum of INR 2,000.",
            "If tuition dues remain unpaid beyond 20 calendar days past the deadline, course registration and portal access are placed on administrative hold until cleared.",
        ],
    )
    pdf.add_section(
        "Section 3.3 Program Withdrawal and Tuition Refund",
        [
            "Students withdrawing within 15 days of formal admission are eligible for an 80% refund of tuition fees after deducting a non-refundable INR 2,500 administrative processing fee.",
            "No tuition refund is granted after 30 calendar days from the official commencement of classes.",
        ],
    )

    # Page 4: Library
    pdf.add_page()
    pdf.add_section(
        "Section 4.1 Library Borrowing Entitlement",
        [
            "Undergraduate (UG) students are permitted to borrow up to 4 physical books at a time for a standard loan period of 14 days.",
            "Postgraduate (PG) and PhD scholars may borrow up to 6 physical books at a time for a loan period of 21 days.",
        ],
    )
    pdf.add_section(
        "Section 4.2 Library Overdue Fines",
        [
            "Books returned after the due date incur an overdue fine of INR 5 per book per day.",
        ],
    )
    pdf.add_section(
        "Section 4.3 Reference Collection and Non-Issuable Material",
        [
            "Reference textbooks, bound theses, rare manuscripts, and current print periodicals are strictly non-issuable and may only be consulted inside the Central Library reading hall.",
        ],
    )

    pdf.output(str(DOCUMENTS_DIR / "Academic_Regulations_Handbook_2025.pdf"))


def build_attendance_circular():
    pdf = CampusPDF(
        doc_title="Circular: Revised Attendance & Medical Condonation Rules",
        doc_code="CIRCULAR AC/2026/02",
        issued_by="Academic Council & Registrar",
        effective_date="2026-02-10",
    )
    pdf.add_page()
    pdf.add_section(
        "Section 1 Revised Medical Condonation Floor (Supersedes Handbook Section 1.2)",
        [
            "Effective Spring 2026, the minimum condonable attendance threshold for theory courses is raised from 65% to 70%. Students with less than 70% attendance in a theory course are normally ineligible for standard medical condonation.",
            "Medical certificates must be countersigned by the Campus Medical Officer within 7 calendar days of recovery (superseding the earlier 14-day window).",
            "Requests falling below 70% due to prolonged hospitalization are classified as extraordinary cases requiring formal Staff & Dean Academic Review.",
        ],
    )
    pdf.add_section(
        "Section 2 Strict Laboratory Attendance Policy (Supersedes Handbook Section 1.3)",
        [
            "No routine HOD medical or co-curricular condonation is permitted for laboratory, workshop, or practical courses.",
            "Students falling below 75% attendance in any laboratory course are detained unless granted an exceptional Vice-Chancellor / Dean Academic Review waiver upon staff verification.",
        ],
    )
    pdf.output(str(DOCUMENTS_DIR / "Circular_Attendance_Amendment_2026_02.pdf"))


def build_exam_controller_circular():
    pdf = CampusPDF(
        doc_title="Circular: Revised Exam Late Fee & Supplementary Cap",
        doc_code="CIRCULAR COE/2026/03",
        issued_by="Controller of Examinations",
        effective_date="2026-03-05",
    )
    pdf.add_page()
    pdf.add_section(
        "Section 1 Revised Late Exam Registration Fee (Amends Handbook Section 2.2)",
        [
            "With effect from the March 2026 examination cycle, the late examination registration fee is revised from INR 500 to INR 1,500.",
            "Late registration strictly closes 7 calendar days prior to the first End-Semester Examination paper. No fee waivers may be granted at the Examination Counter.",
        ],
    )
    pdf.add_section(
        "Section 2 Maximum Supplementary Papers Allowed (Amends Handbook Section 2.3)",
        [
            "To prevent excessive academic overload, a student may register for at most 2 supplementary backlog papers in a single semester (reduced from the previous cap of 3 papers).",
        ],
    )
    pdf.output(str(DOCUMENTS_DIR / "Circular_Exam_Controller_2026_03.pdf"))


def build_dean_academics_circular():
    pdf = CampusPDF(
        doc_title="Circular: Internship & Competition Academic Concessions",
        doc_code="CIRCULAR DA/2026/03B",
        issued_by="Office of the Dean of Academics",
        effective_date="2026-03-08",
    )
    pdf.add_page()
    pdf.add_section(
        "Section 1 Accredited Internship & Competition Examination Concessions",
        [
            "Students absent on institute-accredited semester internships or representing the college in national technical competitions who miss the regular exam registration deadline are granted a 100% waiver of late exam registration fees upon Faculty Mentor endorsement.",
            "Such students may also register for up to 4 supplementary or makeup papers in the same examination cycle to avoid graduation delay.",
        ],
    )
    pdf.add_section(
        "Section 2 Administrative Applicability Note",
        [
            "This concession operates independently of general examination counter procedures and does not explicitly mention or rescind Controller of Examinations Circular COE/2026/03 (dated 2026-03-05).",
            "Cases combining accredited duty concessions with backlog caps or late fee waivers must be flagged for Examination & Academic Staff resolution before communicating a binding decision.",
        ],
    )
    pdf.output(str(DOCUMENTS_DIR / "Circular_Dean_Academics_2026_03B.pdf"))


def build_library_circular():
    pdf = CampusPDF(
        doc_title="Circular: Central Library Entitlement & Digital Access Update",
        doc_code="CIRCULAR LIB/2026/01",
        issued_by="Chief Librarian",
        effective_date="2026-01-18",
    )
    pdf.add_page()
    pdf.add_section(
        "Section 1 Expanded Borrowing Limits (Supersedes Handbook Section 4.1)",
        [
            "Undergraduate (UG) borrowing entitlement is increased from 4 books to 6 physical books for a 14-day loan period.",
            "Postgraduate (PG) and PhD borrowing entitlement is increased from 6 books to 8 physical books for a 21-day loan period.",
        ],
    )
    pdf.add_section(
        "Section 2 Revised Overdue Fine and Grace Period (Supersedes Handbook Section 4.2)",
        [
            "A 2-calendar-day grace period applies immediately after the book due date with zero fine.",
            "Starting on day 3 overdue, a revised fine of INR 10 per book per day is charged (replacing the prior INR 5/day rule).",
        ],
    )
    pdf.add_section(
        "Section 3 Off-Campus Digital Library Access",
        [
            "Remote access to IEEE Xplore, ACM Digital Library, and SpringerLink requires institutional SSO login paired with Campus VPN.",
            "Sharing portal credentials with unauthorized users leads to a 30-day suspension of library borrowing privileges.",
        ],
    )
    pdf.output(str(DOCUMENTS_DIR / "Circular_Library_Update_2026_01.pdf"))


def build_fee_circular():
    pdf = CampusPDF(
        doc_title="Circular: Tuition Installment Plan & Scholarship Deferment",
        doc_code="CIRCULAR FIN/2026/01",
        issued_by="Finance & Accounts Office",
        effective_date="2026-01-25",
    )
    pdf.add_page()
    pdf.add_section(
        "Section 1 Two-Installment Tuition Payment Option (Supplements Handbook Section 3.1)",
        [
            "Students facing documented financial hardship may opt for a two-installment payment plan: 50% of semester tuition by the standard due date (July 15 / December 15) and the remaining 50% by October 15 (Odd) or March 15 (Even).",
            "A one-time administrative processing fee of INR 500 applies to the installment plan.",
        ],
    )
    pdf.add_section(
        "Section 2 Scholarship Deferment & Exceptional Refunds",
        [
            "Students awaiting sanctioned government or institutional merit scholarships are eligible for a 45-day fee-hold deferment upon submitting the scholarship sanction letter to the Accounts Desk.",
            "Any retroactive fee adjustment, medical withdrawal refund exception, or scholarship refund exceeding INR 10,000 requires Finance Officer and Staff approval.",
        ],
    )
    pdf.output(str(DOCUMENTS_DIR / "Circular_Fee_Installment_Scholarship_2026_01.pdf"))


def main():
    DOCUMENTS_DIR.mkdir(parents=True, exist_ok=True)
    build_handbook()
    build_attendance_circular()
    build_exam_controller_circular()
    build_dean_academics_circular()
    build_library_circular()
    build_fee_circular()
    print(f"Generated 6 campus policy PDFs in {DOCUMENTS_DIR}")


if __name__ == "__main__":
    main()
