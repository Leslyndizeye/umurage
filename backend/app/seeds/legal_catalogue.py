"""Idempotently add the proposed, unverified reference catalogue.

Run with: python -m app.seeds.legal_catalogue
The names are a provisional public-reference starting point; confirm them against
RRA's current internal organisation directory before marking them official.
"""
import asyncio
import re

from sqlalchemy import select

from app.cases.models import LegalRequestType, LegalWorkCategory, TaxRegime, TaxType
from app.database import AsyncSessionLocal
from app.departments.models import Department
import app.users.models  # Register User for Department.users relationship resolution.


def code_for(value: str) -> str:
    return re.sub(r"[^A-Z0-9]+", "_", value.upper()).strip("_")[:96]


ORG = [
    ("CG_OFFICE", "Office of the Commissioner General", "EXECUTIVE_OFFICE", None),
    ("DCG_CORPORATE", "Office of the Deputy Commissioner General and Commissioner for Corporate Services", "EXECUTIVE_OFFICE", None),
    ("CSD", "Customs Services Department", "DEPARTMENT", None),
    ("CSD_OPS", "Customs Operations Division", "DIVISION", "CSD"),
    ("CSD_SUPPORT", "Customs Operations Support Division", "DIVISION", "CSD"),
    ("DTD", "Domestic Taxes Department", "DEPARTMENT", None),
    ("DTD_AUDIT", "Taxpayer Audit Division", "DIVISION", "DTD"),
    ("DTD_DEBT", "Debt Management Division", "DIVISION", "DTD"),
    ("DTD_PROVINCIAL", "Provincial and Decentralized Revenue Division", "DIVISION", "DTD"),
    ("DTD_CONTROL", "Tax Control and Operational Support Division", "DIVISION", "DTD"),
    ("DTD_REGISTRATION", "Registration, Filing and Payment Monitoring Division", "DIVISION", "DTD"),
    ("LEGAL", "Legal Services and Board Affairs Department", "DEPARTMENT", None),
    ("ITDT", "Information Technology and Digital Transformation Department", "DEPARTMENT", None),
    ("FINANCE", "Finance Department", "DEPARTMENT", None),
    ("SRA", "Strategy and Risk Analysis Department", "DEPARTMENT", None),
    ("SRA_PRS", "Planning, Research and Statistics Division", "DIVISION", "SRA"),
    ("SRA_RMDA", "Risk Management and Data Analytics Division", "DIVISION", "SRA"),
    ("IAI", "Internal Audit and Integrity Department", "DEPARTMENT", None),
    ("SID", "Strategic Intelligence and Investigation Division", "DIVISION", None),
    ("TSC", "Taxpayer Services and Communications Division", "DIVISION", None),
    ("HR", "Human Resources Division", "DIVISION", None),
    ("RA", "Revenue Accounting Division", "DIVISION", None),
    ("AL", "Administration and Logistics Division", "DIVISION", None),
    ("SPIU", "Single Project Implementation Unit (SPIU)", "UNIT", None),
]

CATEGORIES = {
    "LEGAL_ADVICE": ("Legal Advice and Interpretation", ["Formal Legal Opinion", "General Legal Advice", "Legal Interpretation", "Legal Clarification", "Legality of Proposed Action", "Legal Risk Assessment", "Review of Administrative Decision"]),
    "TAX_DISPUTES": ("Tax Matters and Disputes", ["Tax Administrative Appeal", "Tax Assessment Dispute", "Tax Audit Legal Support", "Tax Refund or Credit Dispute", "Tax Debt and Recovery Advice", "Tax Payment Arrangement Review", "Waiver or Remission Legal Review", "Amicable Tax Dispute Resolution", "Formal Tax Ruling Request"]),
    "LITIGATION": ("Litigation and Court Proceedings", ["Tax Litigation", "Civil or Commercial Litigation", "Judicial Review", "Employment Litigation", "Defence of RRA in Court", "Representation Instructions", "Court Judgment or Order Review", "Enforcement of Judgment or Court Order"]),
    "LEGISLATION": ("Legislation, Policy and Regulatory Work", ["Draft New Legislation", "Amendment of Existing Legislation", "Review of Draft Law", "Review of Ministerial Order", "Review of Regulations", "Tax Policy Legal Review", "Review of Internal Policy or Procedure", "Legislative Research"]),
    "CONTRACTS": ("Contracts and Commercial Matters", ["Contract Drafting", "Contract Review", "Contract Amendment", "Contract Interpretation", "Contract Breach or Termination", "Memorandum of Understanding (MoU)", "Partnership or Cooperation Agreement", "Claims Against RRA"]),
    "PROCUREMENT": ("Procurement and Tender Matters", ["Procurement Legal Review", "Tender or Procurement Dispute"]),
    "GOVERNANCE": ("Board Affairs and Corporate Governance", ["Board Legal Advice", "Board Resolution Review", "Board Documentation", "Corporate Governance Advice", "Delegation of Authority Review", "Statutory or Institutional Compliance"]),
    "INVESTIGATIONS": ("Investigations and Enforcement", ["Tax Investigation Legal Support", "Tax Evasion Matter", "Evidence and Disclosure Advice", "Seizure or Forfeiture Matter", "Penalty or Enforcement Review"]),
    "CUSTOMS": ("Customs and International Trade Matters", ["Smuggling Matter", "Customs Classification or Valuation Dispute", "Customs Import or Export Dispute", "Customs Litigation"]),
    "EMPLOYMENT": ("Human Resources and Employment Law", ["Employment Contract Review", "Staff Disciplinary Matter", "Employment Grievance", "Termination or Dismissal Review", "Labour Dispute", "Workplace Misconduct Legal Advice"]),
    "PROPERTY": ("Property and Institutional Matters", ["Property or Land Matter", "Lease or Tenancy Agreement"]),
    "PRIVACY_IP": ("Data Protection, Privacy and Intellectual Property", ["Intellectual Property Matter", "Data Protection and Privacy", "Confidentiality or Information Disclosure"]),
    "RESEARCH_DRAFTING": ("Legal Research and Legal Drafting", ["Legal Research", "Legal Correspondence Drafting", "Legal Response Review"]),
    "JUDGMENT": ("Judgment and Court Order Enforcement", ["Previous Judgment or Precedent Review", "Enforcement of Judgment or Court Order"]),
    "OTHER": ("Other Legal Matter", ["Other Legal Matter"]),
}

TAXES = {
    "DOMESTIC": ("Domestic taxes", ["Personal Income Tax (PIT)", "Corporate Income Tax (CIT)", "Pay As You Earn (PAYE)", "Value Added Tax (VAT)", "Excise Duty", "Withholding Tax", "Gaming Tax", "Capital Gains Tax", "Mining Royalty Tax", "Motor Vehicle Registration Fee", "Road Maintenance Levy", "Tourism Tax"]),
    "LOCAL": ("Local government taxes and fees", ["Immovable Property Tax", "Trading License Tax", "Rental Income Tax", "Local Government Fees"]),
    "CUSTOMS_LEVIES": ("Customs duties and levies", ["Value Added Tax (VAT)", "Excise Duty", "Import Duty", "Withholding Tax 5%", "Infrastructure Development Levy (IDL)", "Strategic Reserves Levy (SRL)", "African Union Levy (AUL)", "Export Duty on Raw Hides and Skins", "Computer Processing Fee", "Quality Inspection Fee (QIF)", "Road Maintenance Fund", "Export Tax on Minerals", "Environmental Levy"]),
    "OTHER_REVENUE": ("Other statutory revenue", ["Non-tax revenue and other statutory revenue", "Other tax or statutory revenue (explain)" ]),
}


async def seed() -> None:
    async with AsyncSessionLocal() as db:
        units: dict[str, Department] = {}
        for code, name, unit_type, parent_code in ORG:
            unit = (await db.execute(select(Department).where(Department.code == code))).scalar_one_or_none()
            if unit is None:
                unit = Department(name=name, code=code, is_active=True, is_sample=False, unit_type=unit_type, verification_status="AWAITING_CONFIRMATION")
                db.add(unit)
                await db.flush()
            units[code] = unit
            if unit.parent_id is None and parent_code:
                unit.parent_id = units[parent_code].id

        # Keep legacy accounts and their FK intact, but remove the prototype-only
        # department from new case request selections.
        legacy = (await db.execute(select(Department).where(Department.code == "SAMPLE-LAW"))).scalar_one_or_none()
        if legacy:
            legacy.is_active = False

        existing_categories = {row.code: row for row in (await db.execute(select(LegalWorkCategory))).scalars()}
        for code, (name, types) in CATEGORIES.items():
            category = existing_categories.get(code)
            if category is None:
                category = LegalWorkCategory(code=code, name=name, is_other=(code == "OTHER"), verification_status="PROPOSED_TAXONOMY")
                db.add(category)
                await db.flush()
            existing_types = set((await db.execute(select(LegalRequestType.name).where(LegalRequestType.category_code == code))).scalars())
            for name_item in types:
                if name_item not in existing_types:
                    db.add(LegalRequestType(code=f"{code}_{code_for(name_item)}"[:100], category_code=code, name=name_item, is_other=(name_item == "Other Legal Matter")))

        for regime_code, (regime_name, names) in TAXES.items():
            regime = await db.get(TaxRegime, regime_code)
            if regime is None:
                db.add(TaxRegime(code=regime_code, name=regime_name))
                await db.flush()
            existing_names = set((await db.execute(select(TaxType.name).where(TaxType.regime_code == regime_code))).scalars())
            for tax_name in names:
                if tax_name not in existing_names:
                    db.add(TaxType(code=f"{regime_code}_{code_for(tax_name)}"[:100], regime_code=regime_code, name=tax_name))
        await db.commit()


if __name__ == "__main__":
    asyncio.run(seed())
