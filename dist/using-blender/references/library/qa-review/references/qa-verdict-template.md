# QA Verdict Template

```markdown
## QA Verdict: [Asset / Task ID]

- **Result:** PASS | PASS WITH NOTES | PARTIAL | FAIL
- **Task Type / Profile / Engine:** [task_type] / [profile] / [engine]
- **Export Maturity:** PREPARED_FOR_EXPORT | EXPORTED | IMPORTED_IN_ENGINE | VALIDATED_IN_ENGINE
- **Budgets:** [tris vs profile] / [materials & VRAM vs profile]
- **Scripts Consolidated:** [audit_source_model, audit_rig_and_weights, ...]
- **Screenshots Verified on Disk:** [front, back, left, right, 3/4, xray, closeups]

### Dimension Breakdown
| Dimension | Status | Blocker | Major | Minor | Note |
|---|---|---|---|---|---|
| structural | PASS/FAIL/WARN | 0 | 0 | 0 | 0 |
| geometric | PASS/FAIL/WARN | 0 | 0 | 0 | 0 |
| anatomical | PASS/FAIL/WARN | 0 | 0 | 0 | 0 |
| visual | PASS/FAIL/WARN | 0 | 0 | 0 | 0 |
| functional | PASS/FAIL/WARN | 0 | 0 | 0 | 0 |

### Contradictions Detected
- [None or contradictions flagged by `run_qa_gate.py`]

### Blockers / Majors / Minors
- [Severity, dimension, origin classification, and exact metric vs threshold]

### Unverified Checks & Limitations
- [Explicit list of mandatory/optional unverified validations, e.g. engine runtime test]

### Next Actions / Retest After
- [Concrete fixes required before upgrading PARTIAL/FAIL to PASS]
```
