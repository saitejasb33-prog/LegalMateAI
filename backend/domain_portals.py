"""Educational domain portal definitions for LegalMateAI's four supported legal domains."""

from __future__ import annotations

from typing import Dict

DOMAIN_PORTALS: Dict[str, dict] = {
    "tenant_rental": {
        "category": "tenant_rental",
        "heading": "Know Your Tenant & Rental Rights",
        "subtitle": "Understand rental agreements, security deposits, landlord-tenant duties, and dispute procedures.",
        "topics": [
            {
                "id": "security-deposit",
                "title": "Security Deposit Return & Deductions",
                "icon": "shield",
                "summary": "Rules governing refundable deposits, itemized deduction proof, and return timelines upon move-out.",
                "explanation": (
                    "Tenants are generally entitled to the return of their security deposit after handing over peaceful possession, "
                    "subject only to documented unpaid rent or verified damage beyond normal wear and tear."
                ),
                "examples": [
                    "Taking timestamped move-in and move-out photos to prevent arbitrary repair deductions.",
                    "Sending a written notice requesting deposit settlement with bank transfer details.",
                ],
                "why_it_matters": "Protects tenants against wrongful withholding of substantial upfront rental deposits.",
                "keywords": "security deposit refund deduction wear tear move out",
            },
            {
                "id": "rental-agreement",
                "title": "Written Rental Agreements & Lock-In Clauses",
                "icon": "book-open",
                "summary": "Clarity on tenure, notice periods, rent escalation terms, and renewal conditions.",
                "explanation": (
                    "A written lease or leave-and-license agreement records the agreed rent, duration, notice period, "
                    "maintenance split, and termination terms so neither party faces surprise changes."
                ),
                "examples": [
                    "Reviewing notice period symmetry (e.g., 1 month notice for both landlord and tenant).",
                    "Verifying whether utility bills and society charges are included or billed separately.",
                ],
                "why_it_matters": "Written terms act as primary evidence before a Rent Authority or court.",
                "keywords": "lease agreement notice period lock-in rent increase renewal",
            },
            {
                "id": "landlord-tenant-duties",
                "title": "Landlord & Tenant Maintenance Duties",
                "icon": "layers",
                "summary": "Division between structural/essential repairs and day-to-day upkeep, plus privacy rights.",
                "explanation": (
                    "Tenants typically handle minor day-to-day upkeep while structural repairs and essential utilities "
                    "such as plumbing or electrical safety remain the landlord's obligation unless agreed otherwise. "
                    "Landlords should provide reasonable prior notice before inspecting occupied premises."
                ),
                "examples": [
                    "Reporting roof leaks or major plumbing failures in writing with repair requests.",
                    "Requesting 24-hour prior notice before property inspections.",
                ],
                "why_it_matters": "Prevents unannounced entry, essential service cut-offs, and unfair repair disputes.",
                "keywords": "maintenance repair privacy entry essential services electricity water",
            },
            {
                "id": "eviction-notice",
                "title": "Due Process & Protection Against Arbitrary Eviction",
                "icon": "scale",
                "summary": "Right to written notice and lawful procedure rather than abrupt lockouts.",
                "explanation": (
                    "Eviction or early termination generally requires formal written notice for valid contractual or statutory "
                    "grounds rather than forced lockouts or utility disconnection."
                ),
                "examples": [
                    "Preserving rent receipts and written communication if threatened with sudden eviction.",
                    "Checking notice duration specified in your signed rental agreement.",
                ],
                "why_it_matters": "Safeguards housing stability and ensures disputes follow lawful channels.",
                "keywords": "eviction notice lockout termination possession rent authority",
            },
        ],
        "guides": [
            {
                "id": "tenant-complaint-procedure",
                "title": "Tenant Complaint Procedures",
                "summary": "Preserve your lease, payment receipts, and move-out photos; send a written demand first; escalate to the local Rent Authority or statutory forum if unresolved.",
            },
            {
                "id": "deposit-checklist",
                "title": "Move-Out & Deposit Checklist",
                "summary": "Jointly inspect the premises, capture dated video/photos, settle final utility meter readings, and obtain a signed key handover receipt.",
            },
            {
                "id": "relevant-authorities-tenant",
                "title": "Relevant Tenancy Authorities",
                "summary": "Depending on your jurisdiction and uploaded rules: Rent Authority, Rent Controller, Rent Tribunal, or Civil/Small Causes Court (confirm locally).",
            },
        ],
    },
    "student_grievance": {
        "category": "student_grievance",
        "heading": "Know Your Student Grievance Rights",
        "subtitle": "Understand academic grievance channels, fee refunds, original document protection, and institutional accountability.",
        "topics": [
            {
                "id": "original-documents",
                "title": "Protection of Original Certificates & Marksheets",
                "icon": "shield",
                "summary": "Institutions generally verify originals and return them rather than withholding them as leverage.",
                "explanation": (
                    "Students have the right to retain their original academic certificates and marksheets after verification. "
                    "Withholding original documents to block transfers or extract disputed fees is widely restricted under higher-education regulations."
                ),
                "examples": [
                    "Submitting self-attested copies after presenting originals for admission verification.",
                    "Requesting immediate return of certificates in writing when withdrawing admission.",
                ],
                "why_it_matters": "Prevents institutions from blocking a student's future admissions or employment.",
                "keywords": "original certificate marksheet document withhold return transfer",
            },
            {
                "id": "fee-refunds",
                "title": "Admission Cancellation & Fee Refund Rules",
                "icon": "info",
                "summary": "Transparent refund schedules and caution-deposit return policies.",
                "explanation": (
                    "Higher education regulations and institutional prospectuses typically specify refund percentages and processing "
                    "timelines based on when a student submits a written withdrawal request."
                ),
                "examples": [
                    "Obtaining a dated acknowledgment receipt when applying for admission cancellation.",
                    "Checking caution deposit refund forms before leaving the hostel or program.",
                ],
                "why_it_matters": "Protects students and families from arbitrary forfeiture of tuition and security deposits.",
                "keywords": "fee refund admission cancellation withdrawal caution deposit",
            },
            {
                "id": "academic-evaluation",
                "title": "Fair Evaluation, Attendance & Examination Grievances",
                "icon": "book-open",
                "summary": "Right to transparent grading criteria, re-evaluation procedures, and fair hearing.",
                "explanation": (
                    "Students may request answer-script inspection, re-totaling, or review of unfair disciplinary actions "
                    "through documented institutional examination and grievance committees."
                ),
                "examples": [
                    "Applying for marks verification or answer-book photocopy within published university deadlines.",
                    "Filing a formal appeal if medical documentation for attendance shortfall was overlooked.",
                ],
                "why_it_matters": "Ensures academic decisions follow published rules rather than arbitrary discretion.",
                "keywords": "exam evaluation grading marksheet attendance disciplinary grievance",
            },
            {
                "id": "sgrc-ombudsperson",
                "title": "Student Grievance Redressal Committee & Ombudsperson",
                "icon": "scale",
                "summary": "Structured escalation path from institutional committee to independent Ombudsperson.",
                "explanation": (
                    "Students can submit formal written complaints to their institution's Student Grievance Redressal Committee (SGRC) "
                    "and escalate unresolved matters to an appointed Ombudsperson or regulatory portal."
                ),
                "examples": [
                    "Submitting a concise written grievance with admission receipt and correspondence copies.",
                    "Escalating unanswered institutional complaints to the university Ombudsperson.",
                ],
                "why_it_matters": "Creates an independent review mechanism with documented timelines.",
                "keywords": "SGRC grievance redressal committee ombudsperson UGC appeal",
            },
        ],
        "guides": [
            {
                "id": "student-complaint-steps",
                "title": "University Complaint Procedures",
                "summary": "Document dates and emails, submit a written grievance to the SGRC or Dean of Student Affairs, retain acknowledgement receipts, and escalate to the Ombudsperson if unresolved.",
            },
            {
                "id": "student-authorities",
                "title": "Relevant Student Authorities",
                "summary": "Institutional Student Grievance Redressal Committee (SGRC), University Ombudsperson, Anti-Ragging Committee, or national higher-education grievance portals (verify applicable regulator).",
            },
            {
                "id": "student-evidence",
                "title": "Key Records to Preserve",
                "summary": "Fee receipts, admission prospectus/brochure, withdrawal acknowledgment, email threads, and exam hall tickets.",
            },
        ],
    },
    "workplace_leave": {
        "category": "workplace_leave",
        "heading": "Know Your Workplace Leave Rights",
        "subtitle": "Understand leave categories, medical/parental entitlements, notice rules, and grievance escalation.",
        "topics": [
            {
                "id": "earned-casual-leave",
                "title": "Earned, Annual & Casual Leave Entitlements",
                "icon": "layers",
                "summary": "Clarity on accrued annual/earned leave, casual leave, carry-forward, and encashment.",
                "explanation": (
                    "Employment policies and statutory labour rules generally define annual accrual of earned/privilege leave "
                    "and short-term casual leave, including carry-forward caps and unused leave encashment upon separation."
                ),
                "examples": [
                    "Checking HR policy leave balance accrual rates and carry-forward limits at year-end.",
                    "Confirming whether unused earned leave is encashed in final settlement.",
                ],
                "why_it_matters": "Ensures employees receive earned rest days and fair settlement of accrued leave.",
                "keywords": "earned leave annual leave casual leave privilege carry forward encashment",
            },
            {
                "id": "sick-medical-leave",
                "title": "Sick & Medical Leave Protections",
                "icon": "shield",
                "summary": "Right to take medical leave for illness or recovery with documented medical proof when required.",
                "explanation": (
                    "Workplace policies generally allow paid or statutory sick leave during illness; extended absences may "
                    "require a registered medical practitioner's certificate as specified in the employee handbook."
                ),
                "examples": [
                    "Notifying your manager/HR promptly and submitting a medical certificate for multi-day illness.",
                    "Verifying whether sick leave is separate from earned annual leave.",
                ],
                "why_it_matters": "Protects employee health without risking unfair disciplinary penalties.",
                "keywords": "sick leave medical certificate illness hospitalization",
            },
            {
                "id": "parental-maternity-leave",
                "title": "Maternity, Paternity & Family Leave",
                "icon": "info",
                "summary": "Statutory and policy protections around childbirth, adoption, and caregiving leave.",
                "explanation": (
                    "Eligible employees are protected by statutory maternity benefit provisions and organizational parental/paternity "
                    "policies, including job protection during approved leave periods."
                ),
                "examples": [
                    "Submitting written leave notice and medical/expected-date documentation within policy timelines.",
                    "Checking eligibility tenure and paid duration under uploaded company HR policies.",
                ],
                "why_it_matters": "Safeguards income continuity and job security during major family events.",
                "keywords": "maternity leave paternity parental childcare benefit",
            },
            {
                "id": "leave-denial-escalation",
                "title": "Unfair Leave Denial & HR / Labour Escalation",
                "icon": "scale",
                "summary": "Written appeal steps when earned or medical leave is improperly denied or deducted.",
                "explanation": (
                    "If approved or statutory leave is arbitrarily denied or salary is wrongly deducted, employees should "
                    "request written reasons from HR and escalate through internal grievance officers or statutory labour authorities."
                ),
                "examples": [
                    "Keeping copies of leave portal requests, approvals, and medical records.",
                    "Escalating unresolved statutory leave violations to the Labour Commissioner.",
                ],
                "why_it_matters": "Prevents arbitrary wage deductions and retaliatory scheduling.",
                "keywords": "leave denied salary deduction HR grievance officer labour commissioner",
            },
        ],
        "guides": [
            {
                "id": "leave-procedure",
                "title": "Leave Request & Escalation Steps",
                "summary": "Apply in writing via the official HR system, retain screenshots/approvals, request written reasons for any denial, and escalate to HR Grievance Officer or Labour Commissioner if statutory rights are breached.",
            },
            {
                "id": "leave-authorities",
                "title": "Relevant Workplace Authorities",
                "summary": "Human Resources / Grievance Redressal Officer, Internal Committee (where applicable), and statutory Labour Commissioner / Inspector (verify jurisdiction).",
            },
            {
                "id": "leave-documents",
                "title": "Supporting Records",
                "summary": "Employment contract, employee leave policy PDF, leave balance statements, medical certificates, and email approvals.",
            },
        ],
    },
}
