#!/usr/bin/env python3
"""Builds the Submission 1 report (.docx) on top of the course template's package,
so the template's styles (Heading 1-3, ListParagraph, TableGrid, Code) are kept.

Inputs : ../CMP453_Submission_1_Report_Template.docx, docs/constraints.json,
         docs/classroom.oclinecore, report/images/*.png (optional; placeholders otherwise),
         report/validation_messages.json (optional; exact Eclipse messages for 6.2)
Output : report/CMP453_Group28_Submission1_Report.docx
"""
import json
import os
import re
import struct
import zipfile
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # submission1/
TEMPLATE = next(t for t in (os.path.join(HERE, "CMP453_Submission_1_Report_Template.docx"),
                            os.path.join(os.path.dirname(HERE), "CMP453_Submission_1_Report_Template.docx"))
                if os.path.exists(t))
OUT = os.path.join(HERE, "report", "CMP453_Group28_Submission1_Report.docx")
IMG_DIR = os.path.join(HERE, "report", "images")
TEXT_W = 9360  # dxa, Letter with 1" margins

INV = {c["name"]: c for c in json.load(open(os.path.join(HERE, "docs", "constraints.json")))}

body = []
media = []  # (zip name, bytes, rId)


# ------------------------------------------------------------------ inline markup
def runs(text, size=None, italic=False):
    """**bold**, `code`, !!todo!! (yellow highlight)."""
    out = []
    for part in re.split(r"(\*\*.+?\*\*|`.+?`|!!.+?!!)", text):
        if not part:
            continue
        rpr = []
        if part.startswith("**"):
            part = part[2:-2]
            rpr.append("<w:b/><w:bCs/>")
        elif part.startswith("`"):
            part = part[1:-1]
            rpr.append('<w:rFonts w:ascii="Consolas" w:hAnsi="Consolas" w:cs="Consolas"/>')
        elif part.startswith("!!"):
            part = part[2:-2]
            rpr.append('<w:b/><w:highlight w:val="yellow"/>')
        if italic:
            rpr.append("<w:i/><w:iCs/>")
        if size:
            rpr.append(f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>')
        lines = part.split("\n")
        for i, line in enumerate(lines):
            br = "<w:br/>" if i else ""
            out.append(f'<w:r><w:rPr>{"".join(rpr)}</w:rPr>{br}<w:t xml:space="preserve">{escape(line)}</w:t></w:r>')
    return "".join(out)


def p(text="", style=None, size=None, italic=False, spacing_after=None, keep_next=False, align=None):
    ppr = ""
    if style:
        ppr += f'<w:pStyle w:val="{style}"/>'
    if keep_next:
        ppr += "<w:keepNext/>"
    if spacing_after is not None:
        ppr += f'<w:spacing w:after="{spacing_after}"/>'
    if align:
        ppr += f'<w:jc w:val="{align}"/>'
    return f"<w:p><w:pPr>{ppr}</w:pPr>{runs(text, size, italic)}</w:p>"


def h1(t): body.append(p(t, "Heading1"))
def h2(t): body.append(p(t, "Heading2"))
def h3(t): body.append(p(t, "Heading3"))
def para(t, **kw): body.append(p(t, **kw))


def bullets(items):
    for t in items:
        body.append(f'<w:p><w:pPr><w:pStyle w:val="ListParagraph"/><w:numPr><w:ilvl w:val="0"/>'
                    f'<w:numId w:val="2"/></w:numPr></w:pPr>{runs(t)}</w:p>')


def code_block(text):
    for line in text.rstrip("\n").split("\n"):
        body.append(p(line if line else " ", "Code", size=16, spacing_after=0))


def table(widths, header, rows, size=18):
    assert sum(widths) == TEXT_W, (sum(widths), widths)
    grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in widths)
    out = [f'<w:tbl><w:tblPr><w:tblStyle w:val="TableGrid"/><w:tblW w:w="{TEXT_W}" w:type="dxa"/>'
           f'<w:tblBorders>' + "".join(f'<w:{s} w:val="single" w:sz="4" w:space="0" w:color="808080"/>'
                                       for s in ("top", "left", "bottom", "right", "insideH", "insideV")) +
           f'</w:tblBorders><w:tblLayout w:type="fixed"/><w:tblCellMar><w:top w:w="29" w:type="dxa"/>'
           f'<w:left w:w="72" w:type="dxa"/><w:bottom w:w="29" w:type="dxa"/><w:right w:w="72" w:type="dxa"/>'
           f'</w:tblCellMar><w:tblLook w:val="04A0" w:firstRow="1" w:lastRow="0" '
           f'w:firstColumn="0" w:lastColumn="0" w:noHBand="0" w:noVBand="1"/></w:tblPr><w:tblGrid>{grid}</w:tblGrid>']

    def cell(text, w, shade=None, span=1, keep=False):
        tcpr = f'<w:tcW w:w="{w}" w:type="dxa"/>'
        if span > 1:
            tcpr += f'<w:gridSpan w:val="{span}"/>'
        if shade:
            tcpr += f'<w:shd w:val="clear" w:color="auto" w:fill="{shade}"/>'
        paras = "".join(p(x, size=size, spacing_after=0, keep_next=keep) for x in str(text).split("\n\n"))
        return f"<w:tc><w:tcPr>{tcpr}</w:tcPr>{paras}</w:tc>"

    out.append('<w:tr><w:trPr><w:tblHeader/><w:cantSplit/></w:trPr>' +
               "".join(cell(f"**{h}**", w, "D9E2F3", keep=True) for h, w in zip(header, widths)) + "</w:tr>")
    for r in rows:
        if isinstance(r, str):  # group row
            out.append("<w:tr><w:trPr><w:cantSplit/></w:trPr>" + cell(f"**{r}**", TEXT_W, "F2F2F2", len(widths)) + "</w:tr>")
        else:
            out.append("<w:tr><w:trPr><w:cantSplit/></w:trPr>" + "".join(cell(c, w) for c, w in zip(r, widths)) + "</w:tr>")
    out.append("</w:tbl>")
    body.append("".join(out))
    body.append(p("", spacing_after=60))


def png_size(path):
    with open(path, "rb") as fh:
        head = fh.read(24)
    return struct.unpack(">II", head[16:24])


def image_or_placeholder(fname, placeholder, max_w_in=6.5, max_h_in=8.0, dpi=None):
    path = os.path.join(IMG_DIR, fname)
    if not os.path.exists(path):
        para(f"!![{placeholder} — file report/images/{fname}]!!", align="center")
        return
    w, h = png_size(path)
    if dpi:  # screenshots: do not enlarge beyond their native size
        max_w_in = min(max_w_in, w / dpi)
    emu_w = int(max_w_in * 914400)
    emu_h = int(emu_w * h / w)
    if emu_h > max_h_in * 914400:
        emu_h = int(max_h_in * 914400)
        emu_w = int(emu_h * w / h)
    rid = f"rIdImg{len(media) + 1}"
    n = len(media) + 1
    media.append((f"word/media/image{n}.png", open(path, "rb").read(), rid))
    body.append(
        f'<w:p><w:pPr><w:jc w:val="center"/></w:pPr><w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'
        f'<wp:extent cx="{emu_w}" cy="{emu_h}"/><wp:docPr id="{n}" name="Picture {n}"/>'
        f'<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
        f'<pic:pic><pic:nvPicPr><pic:cNvPr id="{n}" name="{fname}"/><pic:cNvPicPr/></pic:nvPicPr>'
        f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
        f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{emu_w}" cy="{emu_h}"/></a:xfrm>'
        f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic>'
        f'</wp:inline></w:drawing></w:r></w:p>')


def ocl(name):
    e = INV[name]["expr"]
    e = re.sub(r"\s*\n\s*", " ", e)
    return f"`{name}`:\n\n`{e}`"


# ================================================================== CONTENT
h1("CMP453 Submission 1 Report: Smart Classroom Twin Metamodel")

table([4384, 4976], ["Item", "Value"], [
    ["Group number", "28"],
    ["Members (name, student ID)", "Erkan Tan (2220356098)\n\nMustafa Furkan Ateş (2220356176)"],
    ["Repository link", "https://github.com/erkantan8/cmp453-group28-smart-classroom"],
    ["Eclipse project name", "`cmp453.group28.classroom`"],
    ["Package Ns URI", "`http://www.hacettepe.edu.tr/cmp453/group28/classroom`"],
], size=20)

# ------------------------------------------------------------------ 1
h2("1. Metamodel diagram")
image_or_placeholder("metamodel.png", "INSERT: Ecore Tools class diagram")
para("Figure 1: Ecore class diagram of the `classroom` package (Ecore Tools).", italic=True, align="center", size=18)
para("The root class `ClassroomTwinModel` contains five parts: (1) the classroom structure, where each "
     "`Classroom` owns its `Equipment`, `Sensor` and `ScheduleEntry` objects; (2) the `Course` catalogue; "
     "(3) the `NotificationService`; (4) the `AutomationRule`s, each with a tree of `Condition`s and a list of "
     "`Action`s; and (5) the `Simulation` configurations with optional scripted sensor readings. Every object "
     "except the root has exactly one container; all other links (schedule entry to course, rule to classroom, "
     "action to device, reading to sensor) are cross-references.")
para("Figure 1 is embedded at full resolution and can be zoomed in the PDF. So that every class name is "
     "readable on the page, Figures 1a–1d repeat the same diagram area by area.")
for fname, cap, mh in [
    ("metamodel-1a-enums.png", "Figure 1a: Enumerations.", 2.0),
    ("metamodel-1b-devices-rules.png", "Figure 1b: Equipment hierarchy, conditions and actions.", 4.5),
    ("metamodel-1c-classroom-simulation.png",
     "Figure 1c: Classroom, schedule, automation rule, simulation and the root class.", 6.2),
    ("metamodel-1d-sensors-courses.png", "Figure 1d: Sensors, course catalogue, notifications and the root class.", 6.2),
]:
    image_or_placeholder(fname, "INSERT: " + cap, max_h_in=mh)
    para(cap, italic=True, align="center", size=18)

# ------------------------------------------------------------------ 2
h2("2. Metamodel description")
table([1900, 1250, 3610, 2600], ["Element", "Kind", "Responsibility", "Attributes (name : type)"], [
    "Root",
    ["ClassroomTwinModel", "Class (root)", "Root of every model. Contains the classrooms, courses, the notification "
     "service, the automation rules and the simulation configurations.", "name : EString"],
    "Classroom structure and devices",
    ["Classroom", "Class", "A physical teaching space. Owns its equipment, sensors and schedule entries.",
     "id : EString\n\nname : EString\n\ncapacity : EInt\n\nfloor : EInt"],
    ["Equipment", "Abstract class", "Common base of all devices installed in a classroom. The concrete subclass "
     "is the equipment type; initialState is the operational state at the start of a simulation.",
     "id : EString\n\ninitialState : DeviceState"],
    ["Projector", "Class", "A projector that displays course materials.", "–"],
    ["Light", "Class", "The classroom lighting; can be switched on or off.", "–"],
    ["HVAC", "Class", "A heating/cooling unit. In addition to its on/off state it has an operating mode.",
     "initialMode : HVACMode"],
    ["Sensor", "Abstract class", "Common base of all sensors: an identifier unique within the classroom, a "
     "measurement interval in minutes and the owning classroom. The concrete subclass is the sensor type.",
     "id : EString\n\nmeasurementInterval : EInt (min)"],
    ["OccupancySensor", "Class", "Measures the number of people in the classroom.", "–"],
    ["TemperatureSensor", "Class", "Measures the classroom temperature in °C.", "–"],
    ["IlluminanceSensor", "Class", "Measures the classroom illuminance in lux.", "–"],
    "Courses and schedules",
    ["Course", "Class", "An academic course with its registered student count. Kept in a shared catalogue so that "
     "it can be scheduled in more than one classroom.", "code : EString\n\nname : EString\n\nregisteredStudents : EInt"],
    ["ScheduleEntry", "Class", "States that a course takes place in the owning classroom on a weekday between "
     "a start and an end time.", "day : DayOfWeek"],
    ["TimeOfDay", "Class (value)", "A time of day (hh:mm) used by schedule entries, simulations and readings. "
     "Operation `toMinutes()` returns the minutes since midnight so that times can be compared in OCL.",
     "hour : EInt\n\nminute : EInt"],
    "Automation rules",
    ["AutomationRule", "Class", "A uniquely named rule bound to one classroom. When all of its conditions hold, "
     "its actions are executed.", "name : EString"],
    ["Condition", "Abstract class", "Base of the condition tree that is evaluated on the classroom's digital state.", "–"],
    ["ComparisonCondition", "Class", "Compares one classroom state variable with a threshold using =, > or <. "
     "The threshold is either an absolute value or a percentage of the classroom capacity.",
     "quantity : Quantity\n\noperator : ComparisonOperator\n\nthreshold : EDouble\n\nthresholdKind : ThresholdKind"],
    ["AndCondition", "Class", "Logical AND of two or more sub-conditions.", "–"],
    ["TemporalCondition", "Class", "Holds when its inner condition has been continuously true for "
     "durationMinutes of simulated time.", "durationMinutes : EInt"],
    ["Action", "Abstract class", "Base of the operations a rule performs when it is triggered.", "–"],
    ["DeviceAction", "Abstract class", "An action on one existing device (target).", "–"],
    ["TurnOnAction", "Class", "Switches the target device on.", "–"],
    ["TurnOffAction", "Class", "Switches the target device off.", "–"],
    ["SetModeAction", "Class", "Changes the operating mode of an HVAC target.", "mode : HVACMode"],
    ["NotifyAction", "Class", "Generates a system notification through the notification service.",
     "message : EString\n\nlevel : NotificationLevel"],
    ["NotificationService", "Class", "The system notification mechanism that notify actions refer to.", "name : EString"],
    "Simulation",
    ["Simulation", "Class", "Execution parameters for one classroom: day, start time, duration and time step in "
     "minutes, and optional scripted sensor readings.",
     "name : EString\n\nday : DayOfWeek\n\ndurationMinutes : EInt\n\ntimeStepMinutes : EInt (default 5)"],
    ["ScriptedReading", "Class", "Scenario input: the value a sensor reports from a given simulated time on. The "
     "simulator keeps reporting it at the sensor's interval until the next scripted value.", "value : EDouble"],
    "Enumerations",
    ["DayOfWeek", "Enumeration", "Days of the week.", "MONDAY, TUESDAY, …, SUNDAY"],
    ["DeviceState", "Enumeration", "Operational state of a device (inactive / active).", "OFF, ON"],
    ["HVACMode", "Enumeration", "HVAC operating modes.", "OFF, HEATING, COOLING, AUTOMATIC"],
    ["Quantity", "Enumeration", "The classroom state variables a condition can test.", "OCCUPANCY, TEMPERATURE, ILLUMINANCE"],
    ["ComparisonOperator", "Enumeration", "The required comparison types.", "EQUAL, GREATER_THAN, LESS_THAN"],
    ["ThresholdKind", "Enumeration", "How a comparison threshold is interpreted.", "ABSOLUTE, PERCENT_OF_CAPACITY"],
    ["NotificationLevel", "Enumeration", "Severity of a generated notification.", "INFO, WARNING, CRITICAL"],
])
para("**Abstract classes and inheritance.** `Equipment` and `Sensor` hold what all devices and sensors share "
     "(an identifier unique in the classroom; the measurement interval for sensors); their concrete subclasses are "
     "the allowed types. `Condition` and `Action` are the roots of the condition and action hierarchies, so a rule "
     "can hold any mix of them. `DeviceAction` groups the three actions that need a target device, so the target "
     "reference and its check (DC-13) are defined once.")

# ------------------------------------------------------------------ 3
h2("3. Relationship specification")
table([1550, 1500, 1450, 1150, 850, 2860], ["Source class", "Reference", "Target class", "Kind", "Multiplicity", "Why"], [
    ["ClassroomTwinModel", "classrooms", "Classroom", "Containment", "0..*", "The root owns every classroom (guidance in section 11)."],
    ["ClassroomTwinModel", "courses", "Course", "Containment", "0..*", "A course is a catalogue entry that may be scheduled in several classrooms, so the root owns it, not a classroom."],
    ["ClassroomTwinModel", "notificationService", "NotificationService", "Containment", "0..1", "One system-wide notification mechanism. It must exist as soon as a notify action refers to it."],
    ["ClassroomTwinModel", "rules", "AutomationRule", "Containment", "0..*", "Rules are kept at the root (section 11); each rule names its classroom."],
    ["ClassroomTwinModel", "simulations", "Simulation", "Containment", "0..*", "Several run configurations can be kept for one model."],
    ["Classroom", "equipment", "Equipment", "Containment", "0..*", "Relationship 1. A device belongs to one classroom; ids are unique per classroom (DC-03)."],
    ["Classroom", "sensors", "Sensor", "Containment (opposite: Sensor.classroom)", "0..*", "Relationship 2."],
    ["Sensor", "classroom", "Classroom", "Container (opposite of sensors)", "1..1", "Relationship 5 and DC-05: every sensor belongs to exactly one classroom."],
    ["Classroom", "schedule", "ScheduleEntry", "Containment", "0..*", "Relationship 3. Entries live in their classroom, so DC-09 and DC-10 are checked per classroom."],
    ["ScheduleEntry", "course", "Course", "Reference", "1..1", "Relationship 4: exactly one course, which is owned by the catalogue."],
    ["ScheduleEntry", "startTime, endTime", "TimeOfDay", "Containment", "1..1 each", "Value objects owned by the entry."],
    ["AutomationRule", "classroom", "Classroom", "Reference", "1..1", "Rules are evaluated for their classroom (OR-03); used to check action targets (DC-13)."],
    ["AutomationRule", "conditions", "Condition", "Containment", "1..*", "Relationship 6 and DC-12. The list is conjunctive: all must hold."],
    ["AutomationRule", "actions", "Action", "Containment", "1..*", "Relationship 7 and DC-12. Executed in list order."],
    ["AndCondition", "operands", "Condition", "Containment", "2..*", "An AND needs at least two operands; any condition type can be nested."],
    ["TemporalCondition", "condition", "Condition", "Containment", "1..1", "The condition that must stay true for the duration."],
    ["DeviceAction", "target", "Equipment", "Reference", "1..1", "Relationship 8: an action points to an existing device and does not own it."],
    ["NotifyAction", "service", "NotificationService", "Reference", "1..1", "Relationship 8: the notification mechanism."],
    ["Simulation", "classroom", "Classroom", "Reference", "1..1", "Relationship 9: a simulation runs on one defined classroom."],
    ["Simulation", "startTime", "TimeOfDay", "Containment", "1..1", "Start of the simulated period."],
    ["Simulation", "readings", "ScriptedReading", "Containment", "0..*", "Optional scenario input, e.g. the ENG-101 event list."],
    ["ScriptedReading", "time", "TimeOfDay", "Containment", "1..1", "Simulated time at which the value applies."],
    ["ScriptedReading", "sensor", "Sensor", "Reference", "1..1", "The sensor whose value changes."],
])

h3("Design decisions")
bullets([
    "**Automation rules.** A rule has a classroom, a conjunctive list of conditions and an ordered list of "
    "actions. Conditions follow the Composite pattern: `ComparisonCondition` is the leaf (equality, greater-than, "
    "less-than), `AndCondition` combines two or more conditions and `TemporalCondition` wraps one condition with a "
    "duration. This covers every condition type in section 3.8, and the types nest. Both forms of AND are "
    "deliberate: the list mirrors the specification (\"one or more conditions\", relationship 6), while "
    "`AndCondition` is needed when an AND sits inside another condition, e.g. \"occupied and warmer than 26 °C "
    "for 10 minutes\" = `TemporalCondition(10, AndCondition(…))`, which a flat list cannot express. Comparisons test classroom state variables (`Quantity`) rather than individual sensors, because "
    "rules are evaluated on the classroom's digital state (OR-02, OR-03). R-03's \"90% of capacity\" is written as "
    "`thresholdKind = PERCENT_OF_CAPACITY`, so the rule stays correct when the capacity changes. Actions are "
    "`TurnOnAction`, `TurnOffAction` and `SetModeAction` (all `DeviceAction`s with one target) and `NotifyAction`.",
    "**Schedules and temporal conditions.** A `ScheduleEntry` is owned by its classroom and refers to a course in "
    "the catalogue. Times are `TimeOfDay` value objects (hour, minute) with the OCL operation `toMinutes()`, so "
    "DC-08 and DC-09 compare integers. A temporal condition only declares its duration in minutes; the simulator "
    "measures it on elapsed simulation time (assumption 6) and keeps the \"true since\" time and the "
    "trigger-once flag (assumption 7) as runtime state.",
    "**Design time versus runtime.** The model holds configuration only: classrooms and capacities, devices with "
    "their initial state and mode, sensors with their intervals, schedules, rules, simulation parameters and "
    "optional scripted readings. Current occupancy, temperature and illuminance, current device states, rule "
    "timers, the event log and notifications are runtime state of the Submission 2 simulator (the initial state "
    "may also be supplied as a JSON input file). For this reason DC-11 is a runtime check; the model only checks "
    "the scripted occupancy values it contains. This follows the course guideline (Session 1 guide) that runtime "
    "values usually do not belong in the metamodel. Occupancy (3.6) and the environmental measurements (3.7) are "
    "therefore represented by everything a designer specifies about them: the measured quantity "
    "(`Quantity::OCCUPANCY`, `TEMPERATURE`, `ILLUMINANCE`), the sensor that measures it (`OccupancySensor`, "
    "`TemperatureSensor`, `IlluminanceSensor`), the rule conditions that test it "
    "(`ComparisonCondition.quantity`) and its scenario values (`ScriptedReading`). Registered enrollment stays a "
    "separate attribute (`Course.registeredStudents`), as section 3.6 requires.",
    "**Types as subclasses.** Equipment and sensor types are concrete subclasses of abstract classes instead of a "
    "type attribute. This enforces DC-06 and DC-07 by structure, gives HVAC its mode without putting an unused mode "
    "on lights and projectors, and lets DSL references be typed. The alternative, a type enumeration with an "
    "optional mode attribute, was rejected because it needs extra constraints for the mode.",
    "**Lower bounds of numeric and enumeration attributes.** EMF treats a value equal to the default (0, 0.0, "
    "MONDAY, OCCUPANCY) as unset, so a lower bound of 1 would reject legitimate values such as threshold 0 in "
    "R-01. These attributes therefore have lower bound 0 and their ranges are checked in OCL; identifiers and "
    "names (EString) have lower bound 1.",
    "**Alternatives not chosen.** Rules contained in their classroom: rejected because section 11 places rules "
    "at the root, and an explicit classroom reference keeps the classroom free of behaviour. Times as strings "
    "such as \"09:00\": rejected because they cannot be compared reliably in OCL. One root condition per rule: "
    "rejected because the specification describes a rule as having one or more conditions.",
])

# ------------------------------------------------------------------ 4
h2("4. Constraint specification")
para("Structure = enforced by the metamodel (multiplicity, containment, abstract class). OCL = invariant in "
     "`classroom.ecore`, named after its DC. Runtime = depends on simulation state and is checked by the simulator "
     "in Submission 2. WF rows are additional well-formedness rules.")
S = "Structure"
table([700, 1750, 1100, 1450, 4360], ["ID", "Constraint (short)", "Enforced by", "Class",
                                     "Invariant name and OCL expression, or the structural element"], [
    ["DC-01", "Unique classroom identifier", "Structure + OCL", "Classroom, ClassroomTwinModel",
     "`Classroom.id` has multiplicity 1..1 (an identifier is required).\n\n" + ocl("DC01_UniqueClassroomId")],
    ["DC-02", "Capacity is a positive integer", "OCL", "Classroom", "Type EInt.\n\n" + ocl("DC02_PositiveCapacity")],
    ["DC-03", "Equipment ids unique within classroom", "OCL", "Classroom", ocl("DC03_UniqueEquipmentId")],
    ["DC-04", "Sensor ids unique within classroom", "OCL", "Classroom", ocl("DC04_UniqueSensorId")],
    ["DC-05", "Every sensor belongs to exactly one classroom", S, "Sensor",
     "Containment `Classroom.sensors` with the opposite container reference `Sensor.classroom [1..1]`: containment "
     "gives at most one owner, the lower bound 1 makes an unowned sensor a multiplicity error."],
    ["DC-06", "Only the defined sensor types", S, "Sensor",
     "`Sensor` is abstract; only `OccupancySensor`, `TemperatureSensor` and `IlluminanceSensor` can be instantiated."],
    ["DC-07", "Only the defined equipment types", S, "Equipment",
     "`Equipment` is abstract; only `Projector`, `Light` and `HVAC` can be instantiated."],
    ["DC-08", "Start time before end time", "OCL", "ScheduleEntry", ocl("DC08_StartBeforeEnd")],
    ["DC-09", "No overlapping courses on the same day", "OCL", "Classroom", ocl("DC09_NoScheduleConflict")],
    ["DC-10", "Enrollment within classroom capacity", "OCL", "Classroom", ocl("DC10_EnrollmentWithinCapacity")],
    ["DC-11", "Occupancy non-negative and within capacity", "Runtime (+ OCL on scripted input)", "Simulation",
     "Actual occupancy only exists while the simulation runs, so the Submission 2 simulator checks every occupancy "
     "reading against 0 and the capacity. The scripted readings in the model are checked statically:\n\n"
     + ocl("DC11_ScriptedOccupancyValid")],
    ["DC-12", "Rule has at least one condition and one action", S, "AutomationRule",
     "`AutomationRule.conditions [1..*]` and `AutomationRule.actions [1..*]`."],
    ["DC-13", "Equipment action targets an existing device of a compatible type", "Structure + OCL", "AutomationRule",
     "`DeviceAction.target [1..1]` typed `Equipment` (an existing device must be referenced); `NotifyAction.service "
     "[1..1]`. Turn on/off is compatible with every device; set mode is restricted by DC-14. The device must belong "
     "to the rule's classroom:\n\n" + ocl("DC13_ActionTargetInRuleClassroom")],
    ["DC-14", "HVAC mode changes only target HVAC", "OCL", "SetModeAction", ocl("DC14_SetModeTargetsHVAC")],
    ["DC-15", "Duration and time interval positive", "OCL", "Simulation", ocl("DC15_PositiveSimulationParameters")],
    ["WF-01", "Course codes unique", "OCL", "ClassroomTwinModel", ocl("WF01_UniqueCourseCode")],
    ["WF-02", "Rule names unique (section 3.8)", "OCL", "ClassroomTwinModel", ocl("WF02_UniqueRuleName")],
    ["WF-03", "Measurement interval positive", "OCL", "Sensor", ocl("WF03_PositiveMeasurementInterval")],
    ["WF-04", "Registered students non-negative", "OCL", "Course", ocl("WF04_NonNegativeEnrollment")],
    ["WF-05", "Valid time of day", "OCL", "TimeOfDay", ocl("WF05_ValidTimeOfDay")],
    ["WF-06", "Percentage thresholds only for occupancy, in (0, 100]", "OCL", "ComparisonCondition",
     ocl("WF06_PercentOnlyForOccupancy")],
    ["WF-07", "Occupancy and illuminance thresholds non-negative", "OCL", "ComparisonCondition",
     ocl("WF07_NonNegativeThreshold")],
    ["WF-08", "Temporal duration positive", "OCL", "TemporalCondition", ocl("WF08_PositiveTemporalDuration")],
    ["WF-09", "Notification message not empty", "OCL", "NotifyAction", ocl("WF09_NonEmptyMessage")],
    ["WF-10", "Time step not longer than duration", "OCL", "Simulation", ocl("WF10_StepNotLongerThanDuration")],
    ["WF-11", "Scripted reading uses a sensor of the simulated classroom", "OCL", "Simulation",
     ocl("WF11_ReadingSensorInClassroom")],
    ["WF-12", "Scripted reading within the simulated period", "OCL", "Simulation",
     ocl("WF12_ReadingWithinSimulationWindow")],
    ["WF-13", "AND has at least two operands", S, "AndCondition", "`AndCondition.operands [2..*]`."],
], size=17)

# ------------------------------------------------------------------ 5
h2("5. Traceability table")
para("Rows cover the concepts (3.1–3.10), the relationships (4.1–4.9), the constraints (DC-01–DC-15) and the "
     "required rules (R-01–R-03) of the Domain Analysis Specification. Every metamodel class appears in at least "
     "one row.")
table([800, 2300, 3560, 2700], ["ID", "Requirement (short)", "Metamodel element(s)", "Constraint name"], [
    "Domain concepts (section 3)",
    ["3.1", "Classroom: identifier, name, capacity, floor; holds equipment, sensors, schedule",
     "Classroom (id, name, capacity, floor, equipment, sensors, schedule), ClassroomTwinModel.classrooms",
     "DC01_UniqueClassroomId, DC02_PositiveCapacity"],
    ["3.2", "Equipment: projector, light, HVAC; id, type, operational state; HVAC mode; lights on/off",
     "Equipment (id, initialState), Projector, Light, HVAC (initialMode), DeviceState, HVACMode",
     "DC03_UniqueEquipmentId"],
    ["3.3", "Sensor: occupancy, temperature, illuminance; id, type, interval; one classroom",
     "Sensor (id, measurementInterval, classroom), OccupancySensor, TemperatureSensor, IlluminanceSensor",
     "DC04_UniqueSensorId, WF03_PositiveMeasurementInterval"],
    ["3.4", "Course: code, name, registered student count", "Course (code, name, registeredStudents), "
     "ClassroomTwinModel.courses", "WF01_UniqueCourseCode, WF04_NonNegativeEnrollment"],
    ["3.5", "Schedule entry: day, start, end, course; no overlap; enrollment within capacity",
     "ScheduleEntry (day, startTime, endTime, course), TimeOfDay, DayOfWeek, Classroom.schedule",
     "DC08_StartBeforeEnd, DC09_NoScheduleConflict, DC10_EnrollmentWithinCapacity, WF05_ValidTimeOfDay"],
    ["3.6", "Occupancy: current number of people, from occupancy sensors; distinct from enrollment",
     "Quantity::OCCUPANCY (state variable), OccupancySensor (source), ComparisonCondition.quantity (tested by rules, "
     "incl. ThresholdKind::PERCENT_OF_CAPACITY), ScriptedReading (scenario values); the current value is simulator "
     "runtime state. Enrollment is the separate attribute Course.registeredStudents",
     "DC11_ScriptedOccupancyValid (+ runtime check in Submission 2), WF06_PercentOnlyForOccupancy"],
    ["3.7", "Environmental measurements: temperature (°C), illuminance (lux)",
     "Quantity::TEMPERATURE / ILLUMINANCE (state variables), TemperatureSensor, IlluminanceSensor (sources), "
     "ComparisonCondition.quantity (tested by rules), ScriptedReading.value (scenario values); the current values "
     "are simulator runtime state", "WF07_NonNegativeThreshold"],
    ["3.8", "Automation rule: unique name, conditions (=, >, <, AND, temporal), actions",
     "AutomationRule, Condition, ComparisonCondition, ComparisonOperator, ThresholdKind, AndCondition, "
     "TemporalCondition, Quantity", "WF02_UniqueRuleName, WF06_PercentOnlyForOccupancy, WF07_NonNegativeThreshold, "
     "WF08_PositiveTemporalDuration"],
    ["3.9", "Action: turn on, turn off, set mode, notify; valid equipment or notification mechanism",
     "Action, DeviceAction (target), TurnOnAction, TurnOffAction, SetModeAction (mode), NotifyAction (message, "
     "level, service), NotificationService, NotificationLevel",
     "DC13_ActionTargetInRuleClassroom, DC14_SetModeTargetsHVAC, WF09_NonEmptyMessage"],
    ["3.10", "Simulation: start time, duration, time interval", "Simulation (classroom, day, startTime, "
     "durationMinutes, timeStepMinutes, readings), ScriptedReading (time, sensor, value)",
     "DC15_PositiveSimulationParameters, WF10_StepNotLongerThanDuration, WF11_ReadingSensorInClassroom, "
     "WF12_ReadingWithinSimulationWindow"],
    "Domain relationships (section 4)",
    ["4.1", "Classroom contains 0..* equipment", "Classroom.equipment (containment 0..*)", "–"],
    ["4.2", "Classroom contains 0..* sensors", "Classroom.sensors (containment 0..*)", "–"],
    ["4.3", "Classroom has 0..* schedule entries", "Classroom.schedule (containment 0..*)", "–"],
    ["4.4", "Schedule entry refers to exactly one course", "ScheduleEntry.course (reference 1..1)", "–"],
    ["4.5", "Sensor belongs to exactly one classroom", "Sensor.classroom (container 1..1)", "–"],
    ["4.6", "Rule contains at least one condition", "AutomationRule.conditions (containment 1..*)", "–"],
    ["4.7", "Rule contains at least one action", "AutomationRule.actions (containment 1..*)", "–"],
    ["4.8", "Action references a valid device or the notification service",
     "DeviceAction.target (1..1), NotifyAction.service (1..1)", "DC13_ActionTargetInRuleClassroom, DC14_SetModeTargetsHVAC"],
    ["4.9", "Simulation operates on a defined classroom", "Simulation.classroom (reference 1..1)", "WF11_ReadingSensorInClassroom"],
    "Domain constraints (section 5)",
    ["DC-01", "Unique classroom identifier", "Classroom.id, ClassroomTwinModel.classrooms", "DC01_UniqueClassroomId"],
    ["DC-02", "Positive capacity", "Classroom.capacity", "DC02_PositiveCapacity"],
    ["DC-03", "Unique equipment id in classroom", "Equipment.id, Classroom.equipment", "DC03_UniqueEquipmentId"],
    ["DC-04", "Unique sensor id in classroom", "Sensor.id, Classroom.sensors", "DC04_UniqueSensorId"],
    ["DC-05", "Sensor ownership", "Classroom.sensors / Sensor.classroom [1..1]", "– (structure)"],
    ["DC-06", "Valid sensor types", "abstract Sensor; OccupancySensor, TemperatureSensor, IlluminanceSensor", "– (structure)"],
    ["DC-07", "Valid equipment types", "abstract Equipment; Projector, Light, HVAC", "– (structure)"],
    ["DC-08", "Start before end", "ScheduleEntry.startTime/endTime, TimeOfDay.toMinutes()", "DC08_StartBeforeEnd"],
    ["DC-09", "No schedule conflicts", "Classroom.schedule, ScheduleEntry.day, TimeOfDay", "DC09_NoScheduleConflict"],
    ["DC-10", "Enrollment within capacity", "Course.registeredStudents, Classroom.capacity", "DC10_EnrollmentWithinCapacity"],
    ["DC-11", "Occupancy validity", "Simulator runtime state; Simulation.readings, ScriptedReading", "DC11_ScriptedOccupancyValid (+ runtime)"],
    ["DC-12", "Rule completeness", "AutomationRule.conditions [1..*], AutomationRule.actions [1..*]", "– (structure)"],
    ["DC-13", "Valid action target", "DeviceAction.target, AutomationRule.classroom, NotifyAction.service", "DC13_ActionTargetInRuleClassroom"],
    ["DC-14", "Valid HVAC mode change", "SetModeAction (target, mode), HVAC", "DC14_SetModeTargetsHVAC"],
    ["DC-15", "Simulation parameters positive", "Simulation.durationMinutes, Simulation.timeStepMinutes", "DC15_PositiveSimulationParameters"],
    "Required automation rules (section 7)",
    ["R-01", "Occupancy = 0 for 10 minutes → light off",
     "TemporalCondition(10, ComparisonCondition(OCCUPANCY, EQUAL, 0)) + TurnOffAction(L1)", "WF08_PositiveTemporalDuration"],
    ["R-02", "Occupancy > 0 AND temperature > 26 °C → HVAC cooling",
     "AndCondition(ComparisonCondition(OCCUPANCY, GREATER_THAN, 0), ComparisonCondition(TEMPERATURE, GREATER_THAN, 26)) "
     "+ SetModeAction(AC1, COOLING)", "DC14_SetModeTargetsHVAC"],
    ["R-03", "Occupancy > 90% of capacity → notification",
     "ComparisonCondition(OCCUPANCY, GREATER_THAN, 90, PERCENT_OF_CAPACITY) + NotifyAction(WARNING)",
     "WF06_PercentOnlyForOccupancy"],
])
para("How each constraint is enforced is described in section 4. Constraint names match the invariant names in "
     "`classroom.ecore` exactly.", italic=True, size=18)

# ------------------------------------------------------------------ 6
h2("6. Example models")
h3("6.1 Valid model")
para("File: `examples/eng101-valid.xmi`. It describes the Engineering Building scenario: classroom ENG-101 "
     "(capacity 120, floor 1) with projector P1, light L1 and HVAC AC1, sensors OS1, TS1 and IS1 (interval 5 min), "
     "the course CENG301 on Monday 09:00–11:00 with 95 students, rules R-01, R-02 and R-03, and a simulation on "
     "Monday from 09:00 for 120 minutes in 5-minute steps. The scenario events are scripted readings: occupancy 95 "
     "at 09:00, temperature 27 °C at 09:30, occupancy 110 at 10:00 and occupancy 0 at 10:30 (with initial "
     "values 24 °C and 500 lux at 09:00). Validation completes without errors.")
image_or_placeholder("valid-tree.png", "INSERT: screenshot of the valid model tree", max_h_in=6.5, dpi=120)
para("Figure 2: The ENG-101 model in the Sample Reflective Ecore Model Editor.", italic=True, align="center", size=18)
image_or_placeholder("valid-validation.png", "INSERT: screenshot 'Validation completed successfully'", max_h_in=3, dpi=120)
para("Figure 3: Validation result of the valid model.", italic=True, align="center", size=18)

h3("6.2 Invalid model")
para("File: `examples/eng101-invalid.xmi`, a copy of ENG-101 with one violation per element, so that every "
     "message maps to one constraint: a multiplicity violation and eleven OCL invariants. DC-05, DC-06 and DC-07 "
     "cannot be violated in the editor at all, because the structure does not allow such a model to be built.")
image_or_placeholder("invalid-validation.png", "INSERT: screenshot of the validation errors", max_h_in=6, dpi=120)
para("Figure 4: Validation result of the invalid model.", italic=True, align="center", size=18)

msgs_path = os.path.join(HERE, "report", "validation_messages.json")
msgs = json.load(open(msgs_path)) if os.path.exists(msgs_path) else {}
M = lambda key: msgs.get(key, "!!paste message from Eclipse!!")
table([3300, 1900, 1900, 2260], ["Error message (as shown by Eclipse)", "Element", "Constraint violated (ID and name)",
                                 "What was changed to break it"], [
    [M("DC01"), "Classroom Twin Model EngineeringBuildingInvalid", "DC-01 DC01_UniqueClassroomId", "A second classroom also has id ENG-101."],
    [M("DC02"), "Classroom Duplicate Id Classroom (second classroom)", "DC-02 DC02_PositiveCapacity", "Capacity set to 0."],
    [M("DC03"), "Classroom Engineering Building Smart Classroom (ENG-101)", "DC-03 DC03_UniqueEquipmentId", "Two lights with id L1."],
    [M("DC04"), "Classroom Engineering Building Smart Classroom (ENG-101)", "DC-04 DC04_UniqueSensorId", "The illuminance sensor also has id OS1."],
    [M("DC08"), "Schedule Entry TUESDAY (CENG303)", "DC-08 DC08_StartBeforeEnd", "Start 14:00, end 13:00."],
    [M("DC09"), "Classroom Engineering Building Smart Classroom (ENG-101)", "DC-09 DC09_NoScheduleConflict", "CENG302 added on Monday 10:00–12:00, overlapping CENG301 09:00–11:00."],
    [M("DC10"), "Classroom Engineering Building Smart Classroom (ENG-101)", "DC-10 DC10_EnrollmentWithinCapacity", "CENG401 (150 students) scheduled in ENG-101 (capacity 120)."],
    [M("DC11"), "Simulation ENG-101 Monday Session", "DC-11 DC11_ScriptedOccupancyValid", "Scripted occupancy reading 130 at 09:00."],
    [M("DC12"), "Automation Rule R-03", "DC-12 multiplicity of actions [1..*]", "The notify action of R-03 was removed."],
    [M("DC13"), "Automation Rule R-01", "DC-13 DC13_ActionTargetInRuleClassroom", "R-01 turns off L2, a light of the other classroom."],
    [M("DC14"), "Set Mode Action COOLING (rule R-02)", "DC-14 DC14_SetModeTargetsHVAC", "Target changed from AC1 to light L1."],
    [M("DC15"), "Simulation ENG-101 Monday Session", "DC-15 DC15_PositiveSimulationParameters", "Time step set to 0."],
], size=17)

# ------------------------------------------------------------------ appendix
h2("Appendix A. Metamodel in OCLinEcore notation")
para("The same metamodel as `classroom.ecore`, shown as text (Open With → OCLinEcore Editor).", italic=True, size=18)
code_block(open(os.path.join(HERE, "docs", "classroom.oclinecore"), encoding="utf-8").read())

# ================================================================== write package
NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
      'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
      'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
      'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"')
SECT = ('<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" '
        'w:left="1440" w:header="720" w:footer="720" w:gutter="0"/></w:sectPr>')
document = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {NS}><w:body>'
            + "".join(body) + SECT + "</w:body></w:document>")

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with zipfile.ZipFile(TEMPLATE) as zin, zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as zout:
    for item in zin.infolist():
        if item.filename.endswith("/"):
            continue
        data = zin.read(item.filename)
        if item.filename == "word/document.xml":
            data = document.encode("utf-8")
        elif item.filename == "word/_rels/document.xml.rels" and media:
            rels = "".join(f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
                           f'relationships/image" Target="{name[5:]}"/>' for name, _, rid in media)
            data = data.decode("utf-8").replace("</Relationships>", rels + "</Relationships>").encode("utf-8")
        elif item.filename == "[Content_Types].xml" and media:
            data = data.decode("utf-8").replace(
                "<Default Extension=\"xml\"", '<Default Extension="png" ContentType="image/png"/><Default Extension="xml"'
            ).encode("utf-8")
        elif item.filename == "docProps/core.xml":
            s = data.decode("utf-8")
            s = re.sub(r"<dc:title>.*?</dc:title>", "<dc:title>CMP453 Group 28 Submission 1 Report</dc:title>", s)
            data = s.encode("utf-8")
        zout.writestr(item, data)
    for name, data, _ in media:
        zout.writestr(name, data)

todo = document.count('w:highlight w:val="yellow"')
print(f"wrote {OUT}  (images embedded: {len(media)}, placeholders left: {todo})")
