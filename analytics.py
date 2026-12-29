"""Data loading, cleaning and calculations (no UI code)."""
import io, re
import numpy as np
import pandas as pd

GRADES = [(90, "O"), (80, "A+"), (70, "A"), (60, "B+"), (50, "B"), (40, "C"), (0, "F")]

def grade(p):
    return "NA" if pd.isna(p) else next(g for cut, g in GRADES if p >= cut)

def read_file(file, name):
    if name.lower().endswith(".csv"):
        return pd.read_csv(file, encoding="utf-8-sig")
    return pd.read_excel(file)

def clean(raw, pass_mark=35):
    """Return (clean data, {slot column: subject name}, list of issues)."""
    d = raw.copy()
    d.columns = [re.sub(r"\W+", "_", str(c).strip().lower()) for c in d.columns]
    if d.columns.duplicated().any():
        raise ValueError("Two columns have the same name. Rename one and upload again.")
    slots = sorted((c for c in d if re.fullmatch(r"subject_\d+_marks", c)), key=lambda c: int(c.split("_")[1]))
    missing = [c for c in ("roll_no", "student_name") if c not in d]
    if missing or not slots:
        raise ValueError(f"Missing columns: {', '.join(missing) or 'subject_1_marks …'}. "
                         "Required: roll_no, student_name, subject_N_marks.")
    issues = []
    for c in ("roll_no", "student_name", "branch"):
        if c in d:
            d[c] = d[c].astype("string").str.strip().replace("", pd.NA)
    d["roll_no"] = d.roll_no.str.upper()
    if "branch" not in d:
        d["branch"] = "Unknown"
    d["branch"] = d.branch.fillna("Unknown").str.upper()
    n = len(d); d = d.dropna(subset=["roll_no", "student_name"])
    if n - len(d): issues.append(f"Removed {n-len(d)} rows without a roll number or name.")
    n = len(d); d = d.drop_duplicates("roll_no").reset_index(drop=True)
    if n - len(d): issues.append(f"Removed {n-len(d)} repeated roll numbers (first record kept).")
    if d.empty:
        raise ValueError("No valid student records were found.")
    if "attendance_percentage" not in d:
        d["attendance_percentage"] = np.nan
    for c in slots + ["attendance_percentage"]:
        v = pd.to_numeric(d[c], errors="coerce").astype(float)
        bad = (d[c].notna() & v.isna()) | (v.notna() & ~v.between(0, 100))
        if bad.any(): issues.append(f"{c}: {bad.sum()} invalid values treated as missing.")
        d[c] = v.where(v.between(0, 100))
    names = {}
    for c in slots:
        col = c.replace("marks", "name")
        u = d[col].dropna().unique() if col in d else []
        label = str(u[0]).strip() if len(u) == 1 else f"Subject {c.split('_')[1]}"
        names[c] = label if label not in names.values() else f"{label} ({c.split('_')[1]})"
    old = {c: d[c].copy() for c in ("total_marks", "percentage", "result") if c in d}
    full = d[slots].notna().all(axis=1)
    d["total_marks"] = d[slots].sum(axis=1).where(full)
    d["percentage"] = (d.total_marks / len(slots)).round(2)
    d["sgpa"] = (d.percentage / 10).round(2)
    d["grade"] = d.percentage.map(grade)
    d["failed_subjects"] = (d[slots] < pass_mark).sum(axis=1)
    d["result"] = np.select([d.failed_subjects > 0, full], ["Fail", "Pass"], "Incomplete")
    if (~full).any(): issues.append(f"{(~full).sum()} students have missing marks and are not ranked.")
    for c, v in old.items():
        if c == "result":
            diff = v.astype(str).str.strip().str.title() != d[c]
        else:
            diff = (pd.to_numeric(v, errors="coerce") - d[c]).abs() > 0.02
        if diff.any(): issues.append(f"{c}: {diff.sum()} file values differ from recalculated values.")
    return d, names, issues

def rank(d):
    """Passed students by total; ties share a rank (1, 1, 3)."""
    r = d[d.result == "Pass"].copy()
    r["rank"] = r.total_marks.rank(method="min", ascending=False).astype(int)
    return r.sort_values(["rank", "roll_no"])

def toppers(d, names):
    rows = [d[d[c] == d[c].max()][["roll_no", "student_name", "branch"]].assign(subject=s, marks=d[c].max())
            for c, s in names.items()]
    return pd.concat(rows)[["subject", "student_name", "roll_no", "branch", "marks"]]

def branches(d):
    g = d.groupby("branch")
    b = pd.DataFrame({"students": g.size(), "average_percentage": g.percentage.mean(),
                      "pass_percentage": g.result.apply(lambda s: (s == "Pass").sum() / max((s != "Incomplete").sum(), 1) * 100),
                      "average_attendance": g.attendance_percentage.mean()}).round(2)
    b["score"] = ((b.average_percentage + b.pass_percentage) / 2).round(2)
    b["rank"] = b.score.rank(method="min", ascending=False).astype("Int64")
    return b.sort_values("rank").reset_index()

def risks(d, min_att=75, low_pct=50):
    out = []
    for _, r in d.iterrows():
        why = []
        if r.failed_subjects: why.append(f"{r.failed_subjects} failed subject(s)")
        if r.percentage < low_pct: why.append("low marks")
        low_att = r.attendance_percentage < min_att
        if low_att: why.append("low attendance")
        if why:
            level = "High" if r.failed_subjects >= 2 or (r.failed_subjects and low_att) else "Medium"
            out.append([r.roll_no, r.student_name, r.branch, r.percentage, r.attendance_percentage, level, ", ".join(why)])
    cols = ["roll_no", "student_name", "branch", "percentage", "attendance", "risk", "reasons"]
    return pd.DataFrame(out, columns=cols).sort_values(["risk", "percentage"])

def recommend(row, names, pass_mark):
    marks = row[list(names)].astype(float)
    tips = []
    for c, m in marks.dropna().sort_values().items():
        if m < pass_mark: tips.append(f"{names[c]}: {m:g}. Needs at least {pass_mark-m:g} more marks to pass.")
        elif m < marks.mean() - 8: tips.append(f"{names[c]}: {m:g}, {marks.mean()-m:.0f} below this student’s own average.")
    return tips or ["No weak subject stands out. Keep the current study balance."]

def safe(df):
    """Stop spreadsheet formula injection from uploaded text."""
    return df.apply(lambda s: s.map(lambda v: "'" + v if isinstance(v, str) and v.startswith(("=", "+", "-", "@")) else v))

def to_csv(df):
    return safe(df).to_csv(index=False).encode("utf-8-sig")

def to_excel(sheets):
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        for name, df in sheets.items():
            safe(df).to_excel(w, sheet_name=name[:31], index=False)
    return buf.getvalue()
