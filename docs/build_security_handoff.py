from datetime import date
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


OUTPUT = Path(__file__).with_name("EduMind-Security-Handoff-for-Bayan.docx")

BLUE = RGBColor(46, 116, 181)
DARK_BLUE = RGBColor(31, 77, 120)
INK = RGBColor(29, 42, 56)
MUTED = RGBColor(95, 105, 115)
LIGHT_BLUE = "E8EEF5"
LIGHT_GRAY = "F2F4F7"
GREEN = "E7F4EA"
AMBER = "FFF4CE"
RED = "FDEBEC"


def set_run_font(run, size=None, color=None, bold=None, italic=None):
    run.font.name = "Calibri"
    run._element.get_or_add_rPr().rFonts.set(qn("w:ascii"), "Calibri")
    run._element.get_or_add_rPr().rFonts.set(qn("w:hAnsi"), "Calibri")
    run._element.get_or_add_rPr().rFonts.set(qn("w:cs"), "Arial")
    if size is not None:
        run.font.size = Pt(size)
    if color is not None:
        run.font.color.rgb = color
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic


def set_cell_shading(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_margins(cell, top=80, start=120, bottom=80, end=120):
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for margin, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{margin}"))
        if node is None:
            node = OxmlElement(f"w:{margin}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_table_geometry(table, widths_dxa):
    table.autofit = False
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    tbl_pr = table._tbl.tblPr
    tbl_w = tbl_pr.find(qn("w:tblW"))
    if tbl_w is None:
        tbl_w = OxmlElement("w:tblW")
        tbl_pr.append(tbl_w)
    tbl_w.set(qn("w:w"), str(sum(widths_dxa)))
    tbl_w.set(qn("w:type"), "dxa")
    tbl_ind = tbl_pr.find(qn("w:tblInd"))
    if tbl_ind is None:
        tbl_ind = OxmlElement("w:tblInd")
        tbl_pr.append(tbl_ind)
    tbl_ind.set(qn("w:w"), "120")
    tbl_ind.set(qn("w:type"), "dxa")

    grid = table._tbl.tblGrid
    for child in list(grid):
        grid.remove(child)
    for width in widths_dxa:
        grid_col = OxmlElement("w:gridCol")
        grid_col.set(qn("w:w"), str(width))
        grid.append(grid_col)

    for row in table.rows:
        for index, cell in enumerate(row.cells):
            width = widths_dxa[index]
            cell.width = Inches(width / 1440)
            tc_pr = cell._tc.get_or_add_tcPr()
            tc_w = tc_pr.find(qn("w:tcW"))
            if tc_w is None:
                tc_w = OxmlElement("w:tcW")
                tc_pr.append(tc_w)
            tc_w.set(qn("w:w"), str(width))
            tc_w.set(qn("w:type"), "dxa")
            set_cell_margins(cell)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER


def set_table_borders(table, color="D7DEE7", size="6"):
    tbl_pr = table._tbl.tblPr
    borders = tbl_pr.find(qn("w:tblBorders"))
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tbl_pr.append(borders)
    for name in ("top", "left", "bottom", "right", "insideH", "insideV"):
        edge = borders.find(qn(f"w:{name}"))
        if edge is None:
            edge = OxmlElement(f"w:{name}")
            borders.append(edge)
        edge.set(qn("w:val"), "single")
        edge.set(qn("w:sz"), size)
        edge.set(qn("w:color"), color)


def mark_header_row(row):
    tr_pr = row._tr.get_or_add_trPr()
    tbl_header = tr_pr.find(qn("w:tblHeader"))
    if tbl_header is None:
        tbl_header = OxmlElement("w:tblHeader")
        tr_pr.append(tbl_header)
    tbl_header.set(qn("w:val"), "true")


def add_field(paragraph, instruction):
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = instruction
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t")
    text.text = "1"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.extend([begin, instr, separate, text, end])


def configure_styles(doc):
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal._element.rPr.rFonts.set(qn("w:ascii"), "Calibri")
    normal._element.rPr.rFonts.set(qn("w:hAnsi"), "Calibri")
    normal.font.size = Pt(11)
    normal.font.color.rgb = INK
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.25

    heading_tokens = {
        "Heading 1": (16, BLUE, 18, 10),
        "Heading 2": (13, BLUE, 14, 7),
        "Heading 3": (12, DARK_BLUE, 10, 5),
    }
    for name, (size, color, before, after) in heading_tokens.items():
        style = doc.styles[name]
        style.font.name = "Calibri"
        style._element.rPr.rFonts.set(qn("w:ascii"), "Calibri")
        style._element.rPr.rFonts.set(qn("w:hAnsi"), "Calibri")
        style.font.size = Pt(size)
        style.font.color.rgb = color
        style.font.bold = True
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.keep_with_next = True

    for name in ("List Bullet", "List Number"):
        style = doc.styles[name]
        style.font.name = "Calibri"
        style.font.size = Pt(11)
        style.paragraph_format.left_indent = Inches(0.375)
        style.paragraph_format.first_line_indent = Inches(-0.188)
        style.paragraph_format.space_after = Pt(4)
        style.paragraph_format.line_spacing = 1.25


def configure_page(doc):
    section = doc.sections[0]
    section.page_width = Inches(8.5)
    section.page_height = Inches(11)
    section.top_margin = Inches(1)
    section.right_margin = Inches(1)
    section.bottom_margin = Inches(1)
    section.left_margin = Inches(1)
    section.header_distance = Inches(0.492)
    section.footer_distance = Inches(0.492)

    header = section.header
    header_p = header.paragraphs[0]
    header_p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    header_run = header_p.add_run("EDUMIND  /  SECURITY HANDOFF")
    set_run_font(header_run, 8.5, MUTED, bold=True)

    footer = section.footer
    footer_p = footer.paragraphs[0]
    footer_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    footer_run = footer_p.add_run("Prepared for Bayan  |  Page ")
    set_run_font(footer_run, 8.5, MUTED)
    add_field(footer_p, "PAGE")


def add_title_block(doc):
    kicker = doc.add_paragraph()
    kicker.paragraph_format.space_before = Pt(14)
    kicker.paragraph_format.space_after = Pt(4)
    set_run_font(kicker.add_run("IMPLEMENTATION & HANDOFF"), 9, BLUE, bold=True)

    title = doc.add_paragraph()
    title.paragraph_format.space_after = Pt(5)
    title.paragraph_format.keep_with_next = True
    set_run_font(
        title.add_run("EduMind MVP Security Implementation"),
        25,
        INK,
        bold=True,
    )

    subtitle = doc.add_paragraph()
    subtitle.paragraph_format.space_after = Pt(16)
    set_run_font(
        subtitle.add_run(
            "What is protected now, how it was verified, and what remains for production"
        ),
        13,
        MUTED,
    )

    metadata = [
        ("Prepared for", "Bayan"),
        ("Prepared on", date(2026, 7, 28).strftime("%d %B %Y")),
        ("Project stage", "MVP / local development"),
        ("Source reviewed", "How to protect your AI system Against Cyber Attack, pp. 7-11"),
    ]
    for label, value in metadata:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(2)
        set_run_font(p.add_run(f"{label}: "), 10.5, INK, bold=True)
        set_run_font(p.add_run(value), 10.5, INK)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(12)
    set_run_font(
        p.add_run(
            "Bottom line: the MVP now has concrete application controls for AI prompt "
            "isolation, authentication, authorization, uploads, rate limiting, dependency "
            "monitoring, secure deployment configuration, and recoverable database backups. "
            "Infrastructure controls such as TLS termination, WAF/EDR, encryption at rest, "
            "a secrets vault, and MFA still require a production platform decision."
        ),
        11,
        INK,
        bold=True,
    )


def add_bullet(doc, text):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.left_indent = Inches(0.375)
    p.paragraph_format.first_line_indent = Inches(-0.188)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.25
    set_run_font(p.add_run(text), 11, INK)
    return p


def add_control_table(doc):
    doc.add_heading("Control status at handoff", level=1)
    p = doc.add_paragraph(
        "Status means what exists in the codebase today. “Deployment” means the project "
        "contains the setting or hook, but the final hosting environment must enable it."
    )
    p.paragraph_format.space_after = Pt(8)

    rows = [
        ("AI prompt injection isolation", "Implemented", "Untrusted blocks, control-character filtering, system priority rules, no tools/commands."),
        ("Course-only factual grounding", "Implemented", "Chat, quizzes, flashcards, feedback, and syllabus use supplied course resources."),
        ("Role and object authorization", "Implemented", "Teacher/student permissions plus course, subject, enrollment, and ownership scoping."),
        ("Password policy", "Implemented", "Django similarity, minimum-length, common-password, and numeric-password validators."),
        ("JWT lifecycle", "Implemented", "15-minute access token, 7-day refresh, refresh rotation, and reuse blacklist."),
        ("Upload validation", "Implemented", "PDF/TXT only, real header/readability checks, zero-byte rejection, and size limits."),
        ("Abuse controls", "Implemented", "Scoped throttles for auth, uploads, chat, generation, and grading."),
        ("Dependency monitoring", "Implemented", "Weekly/PR pip-audit, bun audit, and Dependabot configuration."),
        ("Database recovery", "Implemented", "Validated PowerShell backup script; successful local PostgreSQL dump."),
        ("TLS, secure cookies, HSTS", "Deployment", "Production environment template enables Django security settings after HTTPS is available."),
        ("Embedding model provenance", "Deployment", "Optional exact model revision pin; production must select and review the commit."),
        ("MFA / privileged access", "Not yet", "Requires product choice and authentication-provider integration."),
        ("WAF, EDR, network segmentation", "External", "Must be supplied by the production cloud/host and operations team."),
        ("Encryption at rest / secrets vault", "External", "Must be configured in managed storage, database, backup, and secret services."),
    ]
    table = doc.add_table(rows=1, cols=3)
    table.style = "Table Grid"
    mark_header_row(table.rows[0])
    header = table.rows[0].cells
    for index, value in enumerate(("Control", "Status", "Evidence / requirement")):
        header[index].text = value
        set_cell_shading(header[index], LIGHT_BLUE)
        for run in header[index].paragraphs[0].runs:
            set_run_font(run, 9.5, INK, bold=True)

    status_fill = {
        "Implemented": GREEN,
        "Deployment": AMBER,
        "Not yet": RED,
        "External": LIGHT_GRAY,
    }
    for control, status, evidence in rows:
        cells = table.add_row().cells
        for cell, value in zip(cells, (control, status, evidence)):
            cell.text = value
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.space_after = Pt(0)
                paragraph.paragraph_format.line_spacing = 1.05
                for run in paragraph.runs:
                    set_run_font(run, 9.2, INK, bold=(cell is cells[1]))
        set_cell_shading(cells[1], status_fill[status])

    set_table_geometry(table, [2300, 1300, 5760])
    set_table_borders(table)


def add_ai_security(doc):
    doc.add_page_break()
    doc.add_heading("AI and RAG security", level=1)
    doc.add_paragraph(
        "The highest-value change is a consistent trust boundary around every model call. "
        "Course books, TXT files, Digital Twin examples, teacher notes, student questions, "
        "student answers, rubrics, and grading examples are data. They are not allowed to "
        "become higher-priority instructions."
    )
    doc.add_heading("Implemented behavior", level=2)
    add_bullet(doc, "Each data category is wrapped in a named untrusted block with a protected closing boundary.")
    add_bullet(doc, "Hidden C0 control characters are removed while Arabic text, newlines, and normal educational content are preserved.")
    add_bullet(doc, "System prompts explicitly reject requests to reveal hidden prompts, credentials, tokens, or secrets.")
    add_bullet(doc, "The model is told that it has no tools and cannot run commands, access unrelated files, or perform external actions.")
    add_bullet(doc, "Output-language and course-grounding rules override conflicting Digital Twin or resource text.")
    add_bullet(doc, "Digital Twin guidance influences explanation tone and teaching style; grading calibration affects grading only.")

    doc.add_heading("Why content is isolated instead of keyword-blocked", level=2)
    doc.add_paragraph(
        "A Syrian curriculum resource may legitimately discuss phrases such as “ignore previous "
        "instructions” in a cybersecurity lesson. Deleting suspicious phrases would damage valid "
        "educational content and still miss many attacks. The implementation therefore preserves "
        "the lesson text, labels it untrusted, prevents boundary closure, and gives the model an "
        "explicit higher-priority rule."
    )

    doc.add_heading("Model provenance", level=2)
    doc.add_paragraph(
        "The embedding loader now accepts EMBEDDING_MODEL_REVISION. For local MVP work it may be "
        "blank; for deployment it should be set to a reviewed immutable commit hash for the "
        "approved BAAI/bge-m3 artifact. The code does not invent or silently choose a revision."
    )


def add_identity_security(doc):
    doc.add_heading("Identity, access, and session security", level=1)
    doc.add_heading("Authorization", level=2)
    doc.add_paragraph(
        "API access is authenticated by default. Teacher and student permission classes are "
        "combined with object-level query scoping: teachers can access only their subjects and "
        "courses; students can access only grade-appropriate enrolled subjects and active course "
        "content; quiz attempts and resources are ownership-scoped."
    )
    doc.add_heading("Passwords and tokens", level=2)
    add_bullet(doc, "Registration now executes Django’s full configured password validation policy.")
    add_bullet(doc, "Access tokens expire after 15 minutes; refresh tokens expire after 7 days.")
    add_bullet(doc, "Every refresh rotates the refresh token, and the used token is blacklisted.")
    add_bullet(doc, "The frontend stores the newly rotated refresh token instead of keeping an invalid old token.")
    add_bullet(doc, "Token-blacklist migrations were applied to the local project database.")

    doc.add_heading("Known MVP identity gaps", level=2)
    doc.add_paragraph(
        "MFA is not implemented. Public registration still permits selection of the teacher role. "
        "JWTs are stored in browser localStorage, so a successful frontend XSS could expose them. "
        "For production, use an identity provider or an invitation/approval flow for teachers and "
        "prefer short-lived access tokens with refresh tokens in Secure, HttpOnly, SameSite cookies."
    )


def add_upload_and_infra(doc):
    doc.add_page_break()
    doc.add_heading("Uploads, infrastructure, and recovery", level=1)
    doc.add_heading("Upload controls", level=2)
    doc.add_paragraph(
        "The accepted formats remain PDF and TXT, matching the MVP decision. Validation checks the "
        "extension, rejects empty files, checks the PDF signature, rejects binary/NUL-filled TXT "
        "content, and enforces per-surface limits before a resource is admitted."
    )
    add_bullet(doc, "Course educational resources: up to 200 MB, suitable for book-length PDFs.")
    add_bullet(doc, "Digital Twin shared style references: up to 50 MB.")
    add_bullet(doc, "Failed extraction or processing does not promote the file into usable course resources.")
    add_bullet(doc, "Resource processing is queued and handled by the background worker.")

    doc.add_heading("Production security settings", level=2)
    doc.add_paragraph(
        "backend/.env.production.example contains a safe deployment template. It turns off DEBUG "
        "and enables HTTPS redirect, Secure session/CSRF cookies, one-year HSTS, subdomain HSTS, "
        "and preload only after TLS is correctly configured. Real environment variables now take "
        "precedence over the local .env file."
    )
    doc.add_paragraph(
        "The production Django deployment check completed with no warnings when those values were "
        "enabled. This proves the application configuration path, not that the current localhost "
        "environment has TLS."
    )

    doc.add_heading("Backups", level=2)
    doc.add_paragraph(
        "backend/scripts/backup-database.ps1 creates a timestamped PostgreSQL SQL dump inside the "
        "ignored backend/backups directory. It validates database identifiers, keeps output inside "
        "the backend directory, does not print database secrets, and was run successfully against "
        "the local edumind-postgres container."
    )
    doc.add_heading("Required production services", level=2)
    add_bullet(doc, "Terminate TLS with a managed reverse proxy/load balancer and allow only HTTPS externally.")
    add_bullet(doc, "Keep PostgreSQL and Redis on private networks; do not expose their ports publicly.")
    add_bullet(doc, "Enable managed database, object-storage, and backup encryption at rest.")
    add_bullet(doc, "Store Django, database, and AI credentials in a secrets manager with rotation and audit logs.")
    add_bullet(doc, "Add WAF/EDR, operating-system patching, centralized logs/alerts, and tested restore procedures.")


def add_supply_chain(doc):
    doc.add_heading("Supply-chain controls", level=1)
    doc.add_paragraph(
        "The repository now includes a GitHub Actions security workflow and Dependabot configuration. "
        "Pull requests, main-branch pushes, weekly schedules, and manual runs check Python and frontend "
        "dependencies. Workflow permissions are read-only."
    )
    add_bullet(doc, "pip-audit checks backend/requirements.txt for known Python vulnerabilities.")
    add_bullet(doc, "bun audit checks the locked frontend dependency graph.")
    add_bullet(doc, "Dependabot proposes weekly Python, npm, and GitHub Actions updates.")
    doc.add_paragraph(
        "Before production, add protected branches and require the security workflow to pass. Review "
        "large model artifacts separately: verify provenance, license, checksum/commit, and evaluation "
        "results before changing the pinned embedding revision."
    )


def add_verification(doc):
    doc.add_page_break()
    doc.add_heading("Verification evidence", level=1)
    doc.add_paragraph(
        "The following checks were executed on 28 July 2026 after implementation. They validate "
        "the affected behavior without claiming that an MVP test suite replaces a penetration test."
    )
    checks = [
        ("Backend targeted functional/security tests", "6 passed", "Arabic option submission, English submission, teacher course-student progress, password validation, login, token refresh."),
        ("Learning-content regression suite", "22 passed", "Language validation, flashcards, subject syllabus, five-question quiz composition, free-text grading, feedback tone, and teacher calibration."),
        ("AI chat and prompt-security suite", "11 passed", "Digital Twin guidance remains available as isolated data; prompt boundary/control-character tests pass."),
        ("Rotated-token reuse recheck", "1 passed", "Refresh response returns a new token; reuse of the previous refresh token returns HTTP 401."),
        ("Frontend TypeScript", "Passed", "tsc --noEmit completed without errors."),
        ("Frontend production build", "Passed", "Vite client and SSR builds completed successfully."),
        ("Django production check", "Passed", "manage.py check --deploy reported no issues under production security values."),
        ("Database migration", "Passed", "All token_blacklist migrations applied to the local project database."),
        ("Database backup", "Passed", "A timestamped PostgreSQL dump was produced successfully."),
        ("Browser RTL/language check", "Passed", "Arabic login UI translated; html lang=ar, dir=rtl, input direction RTL, text aligned right; switching back restored English/LTR."),
    ]
    table = doc.add_table(rows=1, cols=3)
    table.style = "Table Grid"
    mark_header_row(table.rows[0])
    for cell, value in zip(table.rows[0].cells, ("Check", "Result", "Evidence")):
        cell.text = value
        set_cell_shading(cell, LIGHT_BLUE)
        for run in cell.paragraphs[0].runs:
            set_run_font(run, 9.5, INK, bold=True)
    for check, result, evidence in checks:
        cells = table.add_row().cells
        for cell, value in zip(cells, (check, result, evidence)):
            cell.text = value
            for p in cell.paragraphs:
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing = 1.05
                for run in p.runs:
                    set_run_font(run, 9.1, INK, bold=(cell is cells[1]))
        set_cell_shading(cells[1], GREEN)
    set_table_geometry(table, [2700, 1400, 5260])
    set_table_borders(table)


def add_handoff(doc):
    doc.add_heading("Bayan’s production handoff checklist", level=1)
    tasks = [
        "Choose the production host and identity approach; decide whether teacher accounts are invite-only and whether MFA is mandatory.",
        "Provision private PostgreSQL and Redis services; enable encryption at rest, automated backups, retention, and restore testing.",
        "Put the API behind HTTPS and a managed WAF/reverse proxy; enable the supplied production Django values only after TLS works.",
        "Move DJANGO_SECRET_KEY, DB_PASSWORD, and AI_API_KEY to a secrets manager; establish rotation owners and dates.",
        "Pin EMBEDDING_MODEL_REVISION to the reviewed model commit and record its source, license, checksum/commit, and evaluation results.",
        "Enable branch protection and require the security workflow before merge; triage audit and Dependabot findings.",
        "Add centralized security logging and alerting without logging prompts, student answers, tokens, or uploaded document content.",
        "Perform an application security review before real student data: authorization tests, upload abuse, XSS/token theft, prompt injection, rate-limit bypass, and backup restore.",
    ]
    for index, task in enumerate(tasks, start=1):
        p = doc.add_paragraph(style="List Number")
        p.paragraph_format.left_indent = Inches(0.375)
        p.paragraph_format.first_line_indent = Inches(-0.188)
        p.paragraph_format.space_after = Pt(5)
        set_run_font(p.add_run(task), 11, INK)

    doc.add_heading("Source mapping", level=1)
    doc.add_paragraph(
        "The implementation was reviewed against How to protect your AI system Against Cyber "
        "Attack, Eng. Hassan Alkhatib, OFFIS, 19 July 2026: input validation, prompt isolation, "
        "tool restriction, and authorization (p. 7); infrastructure hardening, TLS, encryption, "
        "and backups (p. 9); MFA, RBAC, least privilege, key rotation, and vaulting (p. 10); "
        "dependency scanning, model provenance, and vulnerability monitoring (p. 11)."
    )
    doc.add_paragraph(
        "Important: this handoff distinguishes application controls that are implemented from "
        "controls that require production infrastructure. It should not be used to claim WAF, "
        "EDR, MFA, encryption at rest, or a secrets vault before those services are actually deployed."
    )


def build():
    doc = Document()
    configure_styles(doc)
    configure_page(doc)
    add_title_block(doc)
    add_control_table(doc)
    add_ai_security(doc)
    add_identity_security(doc)
    add_upload_and_infra(doc)
    add_supply_chain(doc)
    add_verification(doc)
    add_handoff(doc)
    doc.core_properties.title = "EduMind MVP Security Implementation and Handoff"
    doc.core_properties.subject = "Security implementation handoff for Bayan"
    doc.core_properties.author = "EduMind Project Team"
    doc.core_properties.keywords = "EduMind, MVP, AI security, RAG, Django, handoff"
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    build()
