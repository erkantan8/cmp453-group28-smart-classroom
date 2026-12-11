# Smart Classroom Twin — CMP453 Group 28

CMP453 Software Development (2026 Fall) course project: a domain-specific language for modelling smart classrooms and running them as a digital twin.

Members: Erkan Tan (2220356098), Mustafa Furkan Ateş (2220356176)

## Submission 1: metamodel

| Path | Content |
|---|---|
| `cmp453.group28.classroom/` | Eclipse project: `model/classroom.ecore` (metamodel with OCL invariants), `model/classroom.aird` (Ecore Tools class diagram), `examples/eng101-valid.xmi`, `examples/eng101-invalid.xmi` |
| `submission1/report/` | Report (`.docx`, `.pdf`) and its images |
| `submission1/docs/` | Metamodel in OCLinEcore notation, invariant list, command-line validation output |
| `submission1/tools/` | Scripts that generate the metamodel and the report, and validate the models |

- Package Ns URI: `http://www.hacettepe.edu.tr/cmp453/group28/classroom`
- 27 classes, 7 enumerations, 23 OCL invariants (`DC01_…`–`DC15_…` for the domain constraints, `WF01_…`–`WF12_…` for extra well-formedness rules).

### Open in Eclipse

Eclipse IDE for Java and DSL Developers 2026-09 with Sirius, Ecore Tools and the OCL Examples and Editors SDK.

1. File → Import → General → Existing Projects into Workspace → select this repository folder → `cmp453.group28.classroom`.
2. Diagram: open `model/classroom.aird`, or right-click `classroom.ecore` → Initialize Ecore Diagram.
3. Validation: open an `.xmi` with the Sample Reflective Ecore Model Editor, right-click the root → Validate. The valid model reports "Validation completed successfully"; the invalid model reports 12 errors (DC-01, 02, 03, 04, 08, 09, 10, 11, 12, 13, 14, 15).

### Regenerate

`submission1/tools/gen_metamodel.py` is the single source of the metamodel. After changing it:

```sh
cd submission1
python3 tools/gen_metamodel.py      # classroom.ecore, docs/classroom.oclinecore, docs/constraints.json
python3 tools/check_models.py ../cmp453.group28.classroom/examples/*.xmi   # quick offline check
python3 tools/build_report.py       # report .docx (export the PDF from Word)
```

`tools/HeadlessValidate.java` runs the same EMF + OCL validation as Eclipse from the command line; compile and run it with the Eclipse installation's bundled JRE and `plugins/*` on the classpath.

## Submission 2

DSL concrete syntax (Xtext) and the Java digital twin simulator — to follow.
