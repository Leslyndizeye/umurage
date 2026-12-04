# UMURAGE Assumptions

UMURAGE is a prototype. The entries below identify information that has not been supplied or officially confirmed.

## Current assumptions

| ID | Assumption | Status | Required official data |
|---|---|---|---|
| ASM-001 | RRA department names and organizational structure are not confirmed. | Open | Official department catalogue |
| ASM-002 | User roles are limited to Assigned Staff, Supervisor, Director, Commissioner, and Commissioner General for the prototype workflow. | Proposed | Confirmed role and permission policy |
| ASM-003 | The five-stage approval workflow is fixed for prototype implementation. | Proposed | Confirmed approval policy |
| ASM-004 | Local filesystem storage is suitable for development only. | Proposed | Approved production storage configuration |
| ASM-005 | Prototype signing labels are not legally valid electronic signatures. | Confirmed for prototype | Official signing and correspondence policy |
| ASM-006 | No official RRA department list or employee directory was provided. | Open | Official department catalogue and employee directory |
| ASM-007 | `ADMIN` is a sample application-administration role for prototype user and department access only; it is not an approval-workflow stage. | Proposed | Confirmed application administration policy |
| ASM-008 | Case references use the provisional format `UM-YYYYMMDD-XXXXXXXX`; the backend generates the random suffix and the database enforces uniqueness. | Prototype only | Official case-reference format |
| ASM-009 | Request types and tax classifications labelled `SAMPLE` are placeholders and must be replaced with approved catalogues before operational use. | Open | Approved legal request and tax catalogues |
| ASM-010 | Case visibility is limited to the registrar, assigned Legal Officer and assigned Supervisor. | Prototype policy | Approved case access and escalation policy |
| ASM-011 | Supporting files use private local filesystem storage for development. Files are not stored in the public web directory and do not have public URLs. | Development only | Managed encrypted object storage, backup, retention and malware scanning |

## Sample data policy

- Seed and test records must be fictional.
- The canonical sample placeholders are:
  - Company: `SAMPLE COMPANY LTD`
  - TIN: `000000000`
  - Case reference: `UMG-SAMPLE-001`
  - Email: `sample.contact@example.test`
  - Phone: `+250 000 000 000`
- Seeded records must use `SAMPLE — ` prefixes and `is_sample = true` where supported.
- Do not embed real taxpayer or case information.
