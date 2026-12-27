import enum


class DocType(str, enum.Enum):
    syllabus = "syllabus"
    pyq = "pyq"


class DocStatus(str, enum.Enum):
    pending = "pending"
    parsing = "parsing"
    parsed = "parsed"
    failed = "failed"


class Mode(str, enum.Enum):
    normal = "normal"
    crash = "crash"


class SessionStatus(str, enum.Enum):
    planned = "planned"
    done = "done"
    missed = "missed"
    skipped = "skipped"
