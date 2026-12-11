#!/usr/bin/env python3
"""Single source of truth for the Smart Classroom Twin metamodel (CMP453, Group 28).

Generates:
  cmp453.group28.classroom/model/classroom.ecore   (Ecore + OCL Pivot annotations)
  docs/classroom.oclinecore                         (readable OCLinEcore view, for the report)
  docs/constraints.json                             (invariants, used to build the report tables)

Run:  python3 tools/gen_metamodel.py   (from the submission1 folder)
"""
import json
import os
from xml.sax.saxutils import escape

NS_URI = "http://www.hacettepe.edu.tr/cmp453/group28/classroom"
NS_PREFIX = "classroom"
PKG = "classroom"

ECORE_TYPES = {"EString", "EInt", "EDouble", "EBoolean"}
OCL_TYPE = {"EString": "String", "EInt": "Integer", "EDouble": "Real", "EBoolean": "Boolean"}
PIVOT = "http://www.eclipse.org/emf/2002/Ecore/OCL/Pivot"

# ---------------------------------------------------------------- enumerations
ENUMS = [
    ("DayOfWeek", ["MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY"]),
    ("DeviceState", ["OFF", "ON"]),
    ("HVACMode", ["OFF", "HEATING", "COOLING", "AUTOMATIC"]),
    ("Quantity", ["OCCUPANCY", "TEMPERATURE", "ILLUMINANCE"]),
    ("ComparisonOperator", ["EQUAL", "GREATER_THAN", "LESS_THAN"]),
    ("ThresholdKind", ["ABSOLUTE", "PERCENT_OF_CAPACITY"]),
    ("NotificationLevel", ["INFO", "WARNING", "CRITICAL"]),
]


def A(name, type_, lb=0, ub=1, default=None):
    # EMF treats a single-valued primitive/enum attribute whose value equals its default
    # (0, 0.0, first literal) as "not set", so lowerBound=1 would reject legitimate values
    # such as threshold 0 or day MONDAY. Only EString attributes (default null) get lowerBound 1;
    # the value ranges of numeric attributes are enforced by OCL invariants instead.
    if type_ != "EString":
        lb = 0
    return dict(kind="attr", name=name, type=type_, lb=lb, ub=ub, default=default)


def R(name, type_, lb=0, ub=1, containment=False, opposite=None):
    return dict(kind="ref", name=name, type=type_, lb=lb, ub=ub, containment=containment, opposite=opposite)


def C(name, abstract=False, supers=(), feats=(), ops=(), invs=()):
    return dict(name=name, abstract=abstract, supers=list(supers), feats=list(feats), ops=list(ops), invs=list(invs))


# ---------------------------------------------------------------- classes
CLASSES = [
    # ---- root
    C("ClassroomTwinModel", feats=[
        A("name", "EString", 1),
        R("classrooms", "Classroom", 0, -1, containment=True),
        R("courses", "Course", 0, -1, containment=True),
        R("notificationService", "NotificationService", 0, 1, containment=True),
        R("rules", "AutomationRule", 0, -1, containment=True),
        R("simulations", "Simulation", 0, -1, containment=True),
    ], invs=[
        ("DC01_UniqueClassroomId", "classrooms->isUnique(c | c.id)"),
        ("WF01_UniqueCourseCode", "courses->isUnique(c | c.code)"),
        ("WF02_UniqueRuleName", "rules->isUnique(r | r.name)"),
    ]),

    # ---- classroom structure
    C("Classroom", feats=[
        A("id", "EString", 1),
        A("name", "EString"),
        A("capacity", "EInt", 1),
        A("floor", "EInt"),
        R("equipment", "Equipment", 0, -1, containment=True),
        R("sensors", "Sensor", 0, -1, containment=True, opposite="classroom"),
        R("schedule", "ScheduleEntry", 0, -1, containment=True),
    ], invs=[
        ("DC02_PositiveCapacity", "capacity > 0"),
        ("DC03_UniqueEquipmentId", "equipment->isUnique(e | e.id)"),
        ("DC04_UniqueSensorId", "sensors->isUnique(s | s.id)"),
        ("DC09_NoScheduleConflict",
         "schedule->forAll(a, b | (a <> b and a.day = b.day and a.course <> b.course\n"
         "    and a.startTime <> null and a.endTime <> null and b.startTime <> null and b.endTime <> null)\n"
         "  implies (a.endTime.toMinutes() <= b.startTime.toMinutes()\n"
         "           or b.endTime.toMinutes() <= a.startTime.toMinutes()))"),
        ("DC10_EnrollmentWithinCapacity",
         "schedule->forAll(e | e.course <> null implies e.course.registeredStudents <= capacity)"),
    ]),

    # ---- equipment
    C("Equipment", abstract=True, feats=[
        A("id", "EString", 1),
        A("initialState", "DeviceState", 0, 1, "OFF"),
    ]),
    C("Projector", supers=["Equipment"]),
    C("Light", supers=["Equipment"]),
    C("HVAC", supers=["Equipment"], feats=[
        A("initialMode", "HVACMode", 0, 1, "OFF"),
    ]),

    # ---- sensors
    C("Sensor", abstract=True, feats=[
        A("id", "EString", 1),
        A("measurementInterval", "EInt", 1),
        R("classroom", "Classroom", 1, 1, opposite="sensors"),
    ], invs=[
        ("WF03_PositiveMeasurementInterval", "measurementInterval > 0"),
    ]),
    C("OccupancySensor", supers=["Sensor"]),
    C("TemperatureSensor", supers=["Sensor"]),
    C("IlluminanceSensor", supers=["Sensor"]),

    # ---- courses and schedules
    C("Course", feats=[
        A("code", "EString", 1),
        A("name", "EString"),
        A("registeredStudents", "EInt", 1),
    ], invs=[
        ("WF04_NonNegativeEnrollment", "registeredStudents >= 0"),
    ]),
    C("ScheduleEntry", feats=[
        A("day", "DayOfWeek", 1),
        R("startTime", "TimeOfDay", 1, 1, containment=True),
        R("endTime", "TimeOfDay", 1, 1, containment=True),
        R("course", "Course", 1, 1),
    ], invs=[
        ("DC08_StartBeforeEnd",
         "(startTime <> null and endTime <> null) implies startTime.toMinutes() < endTime.toMinutes()"),
    ]),
    C("TimeOfDay", feats=[
        A("hour", "EInt", 1),
        A("minute", "EInt"),
    ], ops=[
        ("toMinutes", "EInt", "hour * 60 + minute"),
    ], invs=[
        ("WF05_ValidTimeOfDay", "hour >= 0 and hour <= 23 and minute >= 0 and minute <= 59"),
    ]),

    # ---- notification mechanism
    C("NotificationService", feats=[
        A("name", "EString", 1),
    ]),

    # ---- automation rules
    C("AutomationRule", feats=[
        A("name", "EString", 1),
        R("classroom", "Classroom", 1, 1),
        R("conditions", "Condition", 1, -1, containment=True),
        R("actions", "Action", 1, -1, containment=True),
    ], invs=[
        ("DC13_ActionTargetInRuleClassroom",
         "classroom <> null implies actions->forAll(a | a.oclIsKindOf(DeviceAction) implies\n"
         "    classroom.equipment->includes(a.oclAsType(DeviceAction).target))"),
    ]),

    # ---- conditions
    C("Condition", abstract=True),
    C("ComparisonCondition", supers=["Condition"], feats=[
        A("quantity", "Quantity", 1),
        A("operator", "ComparisonOperator", 1),
        A("threshold", "EDouble", 1),
        A("thresholdKind", "ThresholdKind", 0, 1, "ABSOLUTE"),
    ], invs=[
        ("WF06_PercentOnlyForOccupancy",
         "thresholdKind = ThresholdKind::PERCENT_OF_CAPACITY implies\n"
         "    (quantity = Quantity::OCCUPANCY and threshold > 0 and threshold <= 100)"),
        ("WF07_NonNegativeThreshold", "quantity <> Quantity::TEMPERATURE implies threshold >= 0"),
    ]),
    C("AndCondition", supers=["Condition"], feats=[
        R("operands", "Condition", 2, -1, containment=True),
    ]),
    C("TemporalCondition", supers=["Condition"], feats=[
        A("durationMinutes", "EInt", 1),
        R("condition", "Condition", 1, 1, containment=True),
    ], invs=[
        ("WF08_PositiveTemporalDuration", "durationMinutes > 0"),
    ]),

    # ---- actions
    C("Action", abstract=True),
    C("DeviceAction", abstract=True, supers=["Action"], feats=[
        R("target", "Equipment", 1, 1),
    ]),
    C("TurnOnAction", supers=["DeviceAction"]),
    C("TurnOffAction", supers=["DeviceAction"]),
    C("SetModeAction", supers=["DeviceAction"], feats=[
        A("mode", "HVACMode", 1),
    ], invs=[
        ("DC14_SetModeTargetsHVAC", "target <> null implies target.oclIsKindOf(HVAC)"),
    ]),
    C("NotifyAction", supers=["Action"], feats=[
        A("message", "EString", 1),
        A("level", "NotificationLevel", 0, 1, "WARNING"),
        R("service", "NotificationService", 1, 1),
    ], invs=[
        ("WF09_NonEmptyMessage", "message <> null and message.size() > 0"),
    ]),

    # ---- simulation
    C("Simulation", feats=[
        A("name", "EString", 1),
        R("classroom", "Classroom", 1, 1),
        A("day", "DayOfWeek"),
        R("startTime", "TimeOfDay", 1, 1, containment=True),
        A("durationMinutes", "EInt", 1),
        A("timeStepMinutes", "EInt", 0, 1, "5"),
        R("readings", "ScriptedReading", 0, -1, containment=True),
    ], invs=[
        ("DC15_PositiveSimulationParameters", "durationMinutes > 0 and timeStepMinutes > 0"),
        ("WF10_StepNotLongerThanDuration", "timeStepMinutes <= durationMinutes"),
        ("WF11_ReadingSensorInClassroom",
         "classroom <> null implies readings->forAll(r | r.sensor <> null implies classroom.sensors->includes(r.sensor))"),
        ("WF12_ReadingWithinSimulationWindow",
         "startTime <> null implies readings->forAll(r | r.time <> null implies\n"
         "    (r.time.toMinutes() >= startTime.toMinutes()\n"
         "     and r.time.toMinutes() <= startTime.toMinutes() + durationMinutes))"),
        ("DC11_ScriptedOccupancyValid",
         "classroom <> null implies readings->forAll(r |\n"
         "    (r.sensor <> null and r.sensor.oclIsKindOf(OccupancySensor)) implies\n"
         "    (r.value >= 0 and r.value <= classroom.capacity and r.value.floor() = r.value))"),
    ]),
    C("ScriptedReading", feats=[
        R("time", "TimeOfDay", 1, 1, containment=True),
        R("sensor", "Sensor", 1, 1),
        A("value", "EDouble", 1),
    ]),
]


# ---------------------------------------------------------------- emit .ecore
def etype(t):
    if t in ECORE_TYPES:
        return f"ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//{t}"
    return f"#//{t}"


def x(s):
    return escape(s, {'"': "&quot;", "\n": "&#xA;"})


def emit_ecore():
    out = []
    w = out.append
    w('<?xml version="1.0" encoding="UTF-8"?>')
    w('<ecore:EPackage xmi:version="2.0" xmlns:xmi="http://www.omg.org/XMI" '
      'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"')
    w(f'    xmlns:ecore="http://www.eclipse.org/emf/2002/Ecore" name="{PKG}" nsURI="{NS_URI}" nsPrefix="{NS_PREFIX}">')
    w('  <eAnnotations source="http://www.eclipse.org/emf/2002/Ecore">')
    for k in ("invocationDelegates", "settingDelegates", "validationDelegates"):
        w(f'    <details key="{k}" value="{PIVOT}"/>')
    w('  </eAnnotations>')

    for c in CLASSES:
        attrs = f'name="{c["name"]}"'
        if c["abstract"]:
            attrs += ' abstract="true"'
        if c["supers"]:
            attrs += ' eSuperTypes="' + " ".join(f"#//{s}" for s in c["supers"]) + '"'
        w(f'  <eClassifiers xsi:type="ecore:EClass" {attrs}>')
        if c["invs"]:
            w('    <eAnnotations source="http://www.eclipse.org/emf/2002/Ecore">')
            w(f'      <details key="constraints" value="{" ".join(n for n, _ in c["invs"])}"/>')
            w('    </eAnnotations>')
            w(f'    <eAnnotations source="{PIVOT}">')
            for n, e in c["invs"]:
                w(f'      <details key="{n}" value="{x(e)}"/>')
            w('    </eAnnotations>')
        for name, t, body in c["ops"]:
            w(f'    <eOperations name="{name}" lowerBound="1" eType="{etype(t)}">')
            w(f'      <eAnnotations source="{PIVOT}">')
            w(f'        <details key="body" value="{x(body)}"/>')
            w('      </eAnnotations>')
            w('    </eOperations>')
        for f in c["feats"]:
            bounds = ""
            if f["lb"]:
                bounds += f' lowerBound="{f["lb"]}"'
            if f["ub"] != 1:
                bounds += f' upperBound="{f["ub"]}"'
            if f["kind"] == "attr":
                d = f' defaultValueLiteral="{f["default"]}"' if f["default"] is not None else ""
                w(f'    <eStructuralFeatures xsi:type="ecore:EAttribute" name="{f["name"]}"{bounds} '
                  f'eType="{etype(f["type"])}"{d}/>')
            else:
                extra = ' containment="true"' if f["containment"] else ""
                if f["opposite"]:
                    extra += f' eOpposite="#//{f["type"]}/{f["opposite"]}"'
                w(f'    <eStructuralFeatures xsi:type="ecore:EReference" name="{f["name"]}"{bounds} '
                  f'eType="#//{f["type"]}"{extra}/>')
        w('  </eClassifiers>')

    for name, lits in ENUMS:
        w(f'  <eClassifiers xsi:type="ecore:EEnum" name="{name}">')
        for i, l in enumerate(lits):
            v = f' value="{i}"' if i else ""
            w(f'    <eLiterals name="{l}"{v}/>')
        w('  </eClassifiers>')
    w('</ecore:EPackage>')
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- emit OCLinEcore text
def mult(lb, ub):
    if lb == 0 and ub == 1:
        return "[?]"
    if lb == 1 and ub == 1:
        return "[1]"
    u = "*" if ub == -1 else str(ub)
    return f"[{lb}..{u}]" if lb else f"[{u}]"


def ocltype(t):
    return "ecore::" + t if t in ECORE_TYPES else t


def emit_oclinecore():
    out = []
    w = out.append
    w("import ecore : 'http://www.eclipse.org/emf/2002/Ecore';")
    w("")
    w(f"package {PKG} : {NS_PREFIX} = '{NS_URI}'")
    w("{")
    for c in CLASSES:
        head = ("abstract class " if c["abstract"] else "class ") + c["name"]
        if c["supers"]:
            head += " extends " + ", ".join(c["supers"])
        w("    " + head)
        w("    {")
        for name, t, body in c["ops"]:
            w(f"        operation {name}() : {ocltype(t)}[1]")
            w("        {")
            w(f"            body: {body};")
            w("        }")
        for f in c["feats"]:
            m = mult(f["lb"], f["ub"])
            if f["kind"] == "attr":
                d = f" = '{f['default']}'" if f["default"] is not None else ""
                w(f"        attribute {f['name']} : {ocltype(f['type'])}{m}{d};")
            else:
                quals = []
                if f["containment"]:
                    quals.append("composes")
                opp = f"#{f['opposite']}" if f["opposite"] else ""
                q = " { " + ", ".join(quals) + " }" if quals else ""
                w(f"        property {f['name']}{opp} : {f['type']}{m}{q};")
        for n, e in c["invs"]:
            e2 = e.replace("\n", "\n            ")
            w(f"        invariant {n}:")
            w(f"            {e2};")
        w("    }")
    for name, lits in ENUMS:
        w(f"    enum {name} {{ " + " ".join(f"literal {l};" for l in lits) + " }")
    w("}")
    return "\n".join(out) + "\n"


def project_dir(base):
    """cmp453.group28.classroom inside `base` (working copy) or next to it (git repository layout)."""
    for cand in (os.path.join(base, "cmp453.group28.classroom"),
                 os.path.join(os.path.dirname(base), "cmp453.group28.classroom")):
        if os.path.isdir(cand):
            return cand
    raise SystemExit("cmp453.group28.classroom project folder not found")

if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(here)
    ecore_path = os.path.join(project_dir(root), "model", "classroom.ecore")
    with open(ecore_path, "w", encoding="utf-8") as fh:
        fh.write(emit_ecore())
    with open(os.path.join(root, "docs", "classroom.oclinecore"), "w", encoding="utf-8") as fh:
        fh.write(emit_oclinecore())
    with open(os.path.join(root, "docs", "constraints.json"), "w", encoding="utf-8") as fh:
        json.dump([{"class": c["name"], "name": n, "expr": e} for c in CLASSES for n, e in c["invs"]],
                  fh, indent=2)
    n_inv = sum(len(c["invs"]) for c in CLASSES)
    print(f"classes={len(CLASSES)} enums={len(ENUMS)} invariants={n_inv}")
    print("wrote", ecore_path)
