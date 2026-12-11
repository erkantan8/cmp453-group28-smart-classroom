#!/usr/bin/env python3
"""Offline sanity check of the example models against classroom.ecore (no Eclipse needed).

1. Structural conformance: xsi:type, feature names, enum literals, reference paths,
   multiplicities (lower bounds), abstract classes.
2. A Python re-implementation of every OCL invariant, to predict what Eclipse's
   Validate will report. Eclipse remains the authority; this only catches mistakes early.
"""
import sys
import xml.etree.ElementTree as ET

XSI = "{http://www.w3.org/2001/XMLSchema-instance}"


def load_ecore(path):
    root = ET.parse(path).getroot()
    classes, enums = {}, {}
    for c in root.findall("eClassifiers"):
        kind = c.get(XSI + "type")
        if kind == "ecore:EEnum":
            enums[c.get("name")] = [l.get("name") for l in c.findall("eLiterals")]
        else:
            feats = {}
            for f in c.findall("eStructuralFeatures"):
                t = f.get("eType")
                feats[f.get("name")] = dict(
                    kind="attr" if f.get(XSI + "type") == "ecore:EAttribute" else "ref",
                    type=t.split("#//")[-1],
                    lb=int(f.get("lowerBound", "0")),
                    ub=int(f.get("upperBound", "1")),
                    containment=f.get("containment") == "true",
                    container=bool(f.get("eOpposite")) and f.get("containment") != "true"
                    and f.get(XSI + "type") == "ecore:EReference"
                    and any(g.get("name") == f.get("eOpposite").split("/")[-1] and g.get("containment") == "true"
                            for cc in root.findall("eClassifiers") if cc.get("name") == t.split("#//")[-1]
                            for g in cc.findall("eStructuralFeatures")),
                )
            supers = [s.split("#//")[-1] for s in (c.get("eSuperTypes") or "").split()]
            classes[c.get("name")] = dict(abstract=c.get("abstract") == "true", supers=supers, feats=feats)
    return classes, enums


class Obj:
    def __init__(self, cls, el, parent, path):
        self.cls, self.el, self.parent, self.path = cls, el, parent, path
        self.attrs, self.children = {}, {}

    def __repr__(self):
        return f"{self.cls}({self.attrs.get('id') or self.attrs.get('name') or self.attrs.get('code') or self.path})"


def main(model_path):
    classes, enums = load_ecore(ECORE_PATH)
    errors = []

    def all_feats(c):
        out = {}
        for s in classes[c]["supers"]:
            out.update(all_feats(s))
        out.update(classes[c]["feats"])
        return out

    def is_kind(c, target):
        return c == target or any(is_kind(s, target) for s in classes[c]["supers"])

    root_el = ET.parse(model_path).getroot()
    objs_by_path = {}
    refs = []

    def build(el, cls, parent, path):
        if cls not in classes:
            errors.append(f"STRUCT unknown class {cls} at {path}")
            return None
        if classes[cls]["abstract"]:
            errors.append(f"STRUCT abstract class {cls} instantiated at {path}")
        o = Obj(cls, el, parent, path)
        objs_by_path[path] = o
        feats = all_feats(cls)
        for k, v in el.attrib.items():
            if k.startswith("{") or k in ("version",):
                continue
            if k not in feats:
                errors.append(f"STRUCT {cls} has no feature '{k}' at {path}")
                continue
            f = feats[k]
            if f["kind"] == "attr":
                t = f["type"]
                if t in enums:
                    if v not in enums[t]:
                        errors.append(f"STRUCT bad literal {v} for {t} at {path}")
                    o.attrs[k] = v
                elif t == "EInt":
                    o.attrs[k] = int(v)
                elif t == "EDouble":
                    o.attrs[k] = float(v)
                else:
                    o.attrs[k] = v
            else:
                refs.append((o, k, f, v))
        counts = {}
        for child in el:
            if not isinstance(child.tag, str) or child.tag is ET.Comment:
                continue
            k = child.tag
            if k not in feats or not feats[k]["containment"]:
                errors.append(f"STRUCT {cls} has no containment '{k}' at {path}")
                continue
            i = counts.get(k, 0)
            counts[k] = i + 1
            ctype = (child.get(XSI + "type") or "").split(":")[-1] or feats[k]["type"]
            if not is_kind(ctype, feats[k]["type"]):
                errors.append(f"STRUCT {ctype} not a {feats[k]['type']} at {path}/@{k}")
            cpath = f"{path}/@{k}" + (f".{i}" if feats[k]["ub"] != 1 else "")
            co = build(child, ctype, o, cpath)
            if co:
                o.children.setdefault(k, []).append(co)
        return o

    rcls = root_el.tag.split("}")[-1].split(":")[-1]
    root = build(root_el, rcls.replace("classroom:", ""), None, "/")

    for o, k, f, v in refs:
        targets = []
        for p in v.split():
            t = objs_by_path.get(p)
            if t is None:
                errors.append(f"STRUCT unresolved reference {k}={p} at {o.path}")
            elif not is_kind(t.cls, f["type"]):
                errors.append(f"STRUCT reference {k} -> {t.cls} is not a {f['type']} at {o.path}")
            else:
                targets.append(t)
        o.children[k] = targets

    # multiplicity check
    for o in objs_by_path.values():
        for k, f in all_feats(o.cls).items():
            if f.get("container"):
                n = 1 if o.parent else 0
            elif f["kind"] == "attr":
                n = 1 if k in o.attrs else 0
            else:
                n = len(o.children.get(k, []))
            if n < f["lb"]:
                errors.append(f"MULT  {o!r}: feature '{k}' has {n} values, needs at least {f['lb']}")

    # ---- OCL invariants re-implemented
    g = lambda o, k: o.children.get(k, [])
    one = lambda o, k: (o.children.get(k) or [None])[0]
    a = lambda o, k, d=None: o.attrs.get(k, d)
    mins = lambda t: a(t, "hour", 0) * 60 + a(t, "minute", 0)

    def inv(o, name, ok):
        if not ok:
            errors.append(f"OCL   {name} violated on {o!r}")

    for o in objs_by_path.values():
        c = o.cls
        if c == "ClassroomTwinModel":
            ids = [a(x, "id") for x in g(o, "classrooms")]
            inv(o, "DC01_UniqueClassroomId", len(ids) == len(set(ids)))
            codes = [a(x, "code") for x in g(o, "courses")]
            inv(o, "WF01_UniqueCourseCode", len(codes) == len(set(codes)))
            rn = [a(x, "name") for x in g(o, "rules")]
            inv(o, "WF02_UniqueRuleName", len(rn) == len(set(rn)))
        if c == "Classroom":
            cap = a(o, "capacity", 0)
            inv(o, "DC02_PositiveCapacity", cap > 0)
            e = [a(x, "id") for x in g(o, "equipment")]
            inv(o, "DC03_UniqueEquipmentId", len(e) == len(set(e)))
            s = [a(x, "id") for x in g(o, "sensors")]
            inv(o, "DC04_UniqueSensorId", len(s) == len(set(s)))
            sch = g(o, "schedule")
            ok = True
            for x in sch:
                for y in sch:
                    if x is not y and a(x, "day", "MONDAY") == a(y, "day", "MONDAY") and one(x, "course") is not one(y, "course"):
                        if not (mins(one(x, "endTime")) <= mins(one(y, "startTime")) or mins(one(y, "endTime")) <= mins(one(x, "startTime"))):
                            ok = False
            inv(o, "DC09_NoScheduleConflict", ok)
            inv(o, "DC10_EnrollmentWithinCapacity",
                all(one(x, "course") is None or a(one(x, "course"), "registeredStudents", 0) <= cap for x in sch))
        if is_kind(c, "Sensor"):
            inv(o, "WF03_PositiveMeasurementInterval", a(o, "measurementInterval", 0) > 0)
        if c == "Course":
            inv(o, "WF04_NonNegativeEnrollment", a(o, "registeredStudents", 0) >= 0)
        if c == "ScheduleEntry":
            st, en = one(o, "startTime"), one(o, "endTime")
            inv(o, "DC08_StartBeforeEnd", st is None or en is None or mins(st) < mins(en))
        if c == "TimeOfDay":
            inv(o, "WF05_ValidTimeOfDay", 0 <= a(o, "hour", 0) <= 23 and 0 <= a(o, "minute", 0) <= 59)
        if c == "AutomationRule":
            room = one(o, "classroom")
            inv(o, "DC13_ActionTargetInRuleClassroom", room is None or all(
                not is_kind(x.cls, "DeviceAction") or one(x, "target") in g(room, "equipment") for x in g(o, "actions")))
        if c == "ComparisonCondition":
            q, th, kind = a(o, "quantity", "OCCUPANCY"), a(o, "threshold", 0.0), a(o, "thresholdKind", "ABSOLUTE")
            inv(o, "WF06_PercentOnlyForOccupancy", kind != "PERCENT_OF_CAPACITY" or (q == "OCCUPANCY" and 0 < th <= 100))
            inv(o, "WF07_NonNegativeThreshold", q == "TEMPERATURE" or th >= 0)
        if c == "TemporalCondition":
            inv(o, "WF08_PositiveTemporalDuration", a(o, "durationMinutes", 0) > 0)
        if c == "SetModeAction":
            t = one(o, "target")
            inv(o, "DC14_SetModeTargetsHVAC", t is None or is_kind(t.cls, "HVAC"))
        if c == "NotifyAction":
            inv(o, "WF09_NonEmptyMessage", bool(a(o, "message")))
        if c == "Simulation":
            d, st = a(o, "durationMinutes", 0), a(o, "timeStepMinutes", 5)
            inv(o, "DC15_PositiveSimulationParameters", d > 0 and st > 0)
            inv(o, "WF10_StepNotLongerThanDuration", st <= d)
            room, start = one(o, "classroom"), one(o, "startTime")
            rd = g(o, "readings")
            inv(o, "WF11_ReadingSensorInClassroom",
                room is None or all(one(r, "sensor") is None or one(r, "sensor") in g(room, "sensors") for r in rd))
            inv(o, "WF12_ReadingWithinSimulationWindow", start is None or all(
                one(r, "time") is None or mins(start) <= mins(one(r, "time")) <= mins(start) + d for r in rd))
            inv(o, "DC11_ScriptedOccupancyValid", room is None or all(
                not (one(r, "sensor") is not None and one(r, "sensor").cls == "OccupancySensor")
                or (0 <= a(r, "value", 0.0) <= a(room, "capacity", 0) and float(a(r, "value", 0.0)).is_integer())
                for r in rd))

    print(f"== {model_path}: {len(objs_by_path)} objects, {len(errors)} problem(s)")
    for e in errors:
        print("  ", e)
    return errors


def project_dir(base):
    """cmp453.group28.classroom inside `base` (working copy) or next to it (git repository layout)."""
    for cand in (os.path.join(base, "cmp453.group28.classroom"),
                 os.path.join(os.path.dirname(base), "cmp453.group28.classroom")):
        if os.path.isdir(cand):
            return cand
    raise SystemExit("cmp453.group28.classroom project folder not found")

if __name__ == "__main__":
    import os
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ECORE_PATH = os.path.join(project_dir(here), "model", "classroom.ecore")
    for p in sys.argv[1:]:
        main(p)
