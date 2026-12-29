import html
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import analytics as A

st.set_page_config("EduTrack AI", "🎓", layout="wide")
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;800&display=swap');
html,body,h1,h2,h3,p,label{font-family:'Plus Jakarta Sans',sans-serif}
[data-testid=stSidebar]{background:#0B1F4D}
[data-testid=stSidebar] :is(p,label,h2,span){color:#fff}
[data-testid=stSidebar] [data-testid=stFileUploaderDropzone] :is(span,small,button,p),[data-testid=stSidebar] [data-baseweb] :is(span,input){color:#0B1F4D}
.hero{background:linear-gradient(110deg,#0B1F4D,#6D28D9 70%,#0891B2);border-radius:20px;padding:22px 28px;color:#fff;margin-bottom:18px}
.hero h1{color:#fff;margin:0;padding:0}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:14px;margin-bottom:18px}
.kpi{background:#fff;border-radius:16px;padding:16px;border-top:4px solid #06B6D4;box-shadow:0 6px 18px #0b1f4d14}
.kpi b{display:block;font-size:1.9rem;color:#0B1F4D}
.podium{display:flex;gap:14px;align-items:flex-end;justify-content:center;flex-wrap:wrap}
.win{flex:1;min-width:230px;max-width:340px;border-radius:20px 20px 8px 8px;padding:18px;text-align:center;color:#0B1F4D}
.r1{background:linear-gradient(#FFF1A8,#F5B301);min-height:280px;order:2}
.r2{background:linear-gradient(#F8FAFC,#B8C2D1);min-height:250px;order:1}
.r3{background:linear-gradient(#F6D2B0,#C9773D);min-height:225px;order:3}
@media(max-width:700px){.win{order:0;max-width:none}}
</style>""", unsafe_allow_html=True)

@st.cache_data(show_spinner="Reading data…")
def load(content, name):
    import io
    return A.read_file(io.BytesIO(content), name)

def show(fig):
    fig.update_layout(template="plotly_white", margin=dict(l=10, r=10, t=50, b=10),
                      colorway=["#6D28D9", "#06B6D4", "#0B1F4D", "#F5B301"])
    st.plotly_chart(fig, width="stretch")

def table(df):
    st.dataframe(df, width="stretch", hide_index=True)

def downloads(label, df, key):
    a, b = st.columns(2)
    a.download_button(f"Download {label} (CSV)", A.to_csv(df), f"{key}.csv", "text/csv", key=key + "c")
    b.download_button(f"Download {label} (Excel)", A.to_excel({label: df}), f"{key}.xlsx", key=key + "x")

sb = st.sidebar
sb.header("🎓 EduTrack AI")
page = sb.radio("Go to", ["Dashboard", "Rankings", "Charts", "Students", "Risk and advice",
                          "Branches", "What-if", "Insights", "Data", "Reports"])
up = sb.file_uploader("Upload CSV or Excel", type=["csv", "xlsx"])
pass_mark = sb.number_input("Pass mark per subject", 0, 100, 35)
min_att = sb.number_input("Minimum attendance %", 0, 100, 75)
try:
    if up:
        raw = load(up.getvalue(), up.name)
    else:
        here = Path(__file__).parent
        path = next((p for p in (here / "final_cleaned_student_performance_dataset.csv", here / "student_data.xlsx") if p.exists()), None)
        if path is None:
            st.info("Upload a CSV or Excel file from the sidebar to begin."); st.stop()
        raw = load(path.read_bytes(), path.name)
    data, names, issues = A.clean(raw, pass_mark)
except Exception as e:
    st.error(f"This file could not be analysed. {e}"); st.stop()

sel_b = sb.multiselect("Branch filter", sorted(data.branch.unique()))
d = data[data.branch.isin(sel_b)] if sel_b else data
if "class" in data:
    sel_c = sb.multiselect("Class filter", sorted(data["class"].dropna().astype(str).unique()))
    if sel_c: d = d[d["class"].astype(str).isin(sel_c)]
if d.empty:
    st.warning("No students match these filters. Change the branch or class filter."); st.stop()

ranked, top = A.rank(d), A.toppers(d, names)
passed, failed = (d.result == "Pass").sum(), (d.result == "Fail").sum()
rated = max(passed + failed, 1)
subject = pd.DataFrame({"subject": list(names.values()), "average": d[list(names)].mean().values,
                        "Pass": (d[list(names)] >= pass_mark).sum().values,
                        "Fail": (d[list(names)] < pass_mark).sum().values})
cols = ["rank", "student_name", "roll_no", "branch", "total_marks", "percentage", "sgpa", "attendance_percentage"]
st.markdown(f"<div class=hero><h1>EduTrack AI: {page}</h1>Smart student performance analysis for {len(d)} students</div>", unsafe_allow_html=True)

def podium():
    cards = ""
    for _, r in ranked[ranked["rank"] <= 3].iterrows():
        k = r["rank"]
        cards += (f"<div class='win r{k}'><h2>{['🥇 1st','🥈 2nd','🥉 3rd'][k-1]}</h2><b>{html.escape(r.student_name)}</b><br>"
                  f"{html.escape(r.roll_no)}, {html.escape(r.branch)}<h3>{r.percentage:.2f}%</h3>{r.total_marks:g} marks<br>"
                  f"SGPA {r.sgpa:.2f}<br>Attendance {'not recorded' if pd.isna(r.attendance_percentage) else f'{r.attendance_percentage:g}%'}</div>")
    st.subheader("College top 3")
    if cards:
        st.markdown(f"<div class=podium>{cards}</div>", unsafe_allow_html=True)
        st.caption("Ranked by total marks among passed students. Ties share a position, and the next position is skipped.")
    else:
        st.info("No student has passed, so there is no ranking.")

def top10():
    t = ranked[ranked["rank"] <= 10].assign(label=lambda x: x.student_name + " (" + x.roll_no + ")")
    if t.empty: return st.info("No passed students to rank.")
    f = px.bar(t, x="percentage", y="label", orientation="h", title="Top 10 students (ties included)", text="rank")
    f.update_yaxes(autorange="reversed", title=""); show(f)

if page == "Dashboard":
    kpis = {"Total students": len(d), "Passed": passed, "Failed": failed,
            "Pass percentage": f"{passed/rated:.1%}", "Fail percentage": f"{failed/rated:.1%}",
            "Average percentage": f"{d.percentage.mean():.2f}%", "Average SGPA": f"{d.sgpa.mean():.2f}",
            "Average attendance": f"{d.attendance_percentage.mean():.1f}%"}
    st.markdown("<div class=grid>" + "".join(f"<div class=kpi>{k}<b>{v}</b></div>" for k, v in kpis.items()) + "</div>", unsafe_allow_html=True)
    podium()

elif page == "Rankings":
    podium(); top10(); table(ranked[ranked["rank"] <= 10][cols])
    st.subheader("Subject toppers"); table(top)
    pick = st.selectbox("Subject leaderboard", list(names.values()))
    c = next(k for k, v in names.items() if v == pick)
    n = st.slider("Positions to show", 3, 25, 10)
    lb = d.dropna(subset=[c]).assign(rank=lambda x: x[c].rank(method="min", ascending=False).astype(int), marks=lambda x: x[c])
    table(lb[lb["rank"] <= n].sort_values("rank")[["rank", "student_name", "roll_no", "branch", "marks"]])

elif page == "Charts":
    a, b = st.columns(2)
    colors = {"Pass": "#06B6D4", "Fail": "#E11D48", "Incomplete": "#94A3B8"}
    with a: show(px.pie(d, names="result", hole=.55, color="result", color_discrete_map=colors, title="Pass and fail"))
    with b: show(px.pie(d, names="grade", title="Grade distribution"))
    with a: show(px.bar(subject, x="subject", y="average", title="Average marks by subject", text_auto=".1f"))
    with b: show(px.bar(subject, x="subject", y=["Pass", "Fail"], title="Pass and fail by subject"))
    with a: show(px.bar(A.branches(d), x="branch", y=["average_percentage", "pass_percentage"], barmode="group", title="Branch performance"))
    with b: show(px.histogram(d, x="sgpa", nbins=20, title="SGPA distribution"))
    show(px.scatter(d, x="attendance_percentage", y="percentage", color="result", color_discrete_map=colors,
                    hover_data=["student_name", "roll_no"], title="Attendance and percentage"))
    top10()

elif page == "Students":
    q = st.text_input("Search by name or roll number").strip()
    m = d[d.student_name.str.contains(q, case=False, regex=False) | d.roll_no.str.contains(q, case=False, regex=False)]
    if m.empty: st.warning("No student matches. Check the spelling or clear the filters.")
    else:
        labels = dict(zip(m.roll_no, m.student_name + " (" + m.roll_no + ")"))
        roll = st.selectbox(f"{len(m)} matching students", list(labels), format_func=labels.get)
        r = d[d.roll_no == roll].iloc[0]
        for col, (k, v) in zip(st.columns(5), [("Percentage", r.percentage), ("SGPA", r.sgpa), ("Grade", r.grade),
                                              ("Attendance %", r.attendance_percentage), ("Result", r.result)]):
            col.metric(k, "NA" if pd.isna(v) else v)
        marks = pd.DataFrame({"subject": list(names.values()), "marks": [r[c] for c in names],
                              "class_average": [d[c].mean().round(2) for c in names]})
        show(px.bar(marks, x="subject", y=["marks", "class_average"], barmode="group", title="Marks against filtered average"))
        details = r.drop([c for c in r.index if c.startswith("subject_")]).rename_axis("field").reset_index(name="value").astype(str)
        table(details)
        tips = A.recommend(r, names, pass_mark)
        st.subheader("What to improve")
        for t in tips: st.write("• " + t)
        sheets = {"Details": details, "Marks": marks, "Advice": pd.DataFrame({"advice": tips})}
        one = pd.concat([details, marks.rename(columns={"subject": "field", "marks": "value"}),
                         pd.DataFrame({"field": "advice", "value": tips})])
        a, b = st.columns(2)
        a.download_button("Download report (Excel)", A.to_excel(sheets), f"report_{roll}.xlsx")
        b.download_button("Download report (CSV)", A.to_csv(one), f"report_{roll}.csv")

elif page == "Risk and advice":
    r = A.risks(d, min_att)
    level = st.multiselect("Risk level", ["High", "Medium"], ["High", "Medium"])
    r = r[r.risk.isin(level)].copy()
    lookup = d.set_index("roll_no")
    r["improve"] = [" | ".join(A.recommend(lookup.loc[x], names, pass_mark)) for x in r.roll_no]
    st.metric("Students flagged", len(r))
    st.caption("High: two or more failed subjects, or a failed subject with low attendance. Medium: any other fail, percentage below 50, or low attendance.")
    table(r); downloads("risk list", r, "risk")

elif page == "Branches":
    b = A.branches(d); table(b)
    st.caption("Score is the equal-weight mean of average percentage and pass percentage. Compare small branches with care.")
    show(px.bar(b, x="branch", y="score", text="rank", title="Branch ranking score"))
    downloads("branch comparison", b, "branches")

elif page == "What-if":
    labels = dict(zip(d.roll_no, d.student_name + " (" + d.roll_no + ")"))
    roll = st.selectbox("Start from a student", list(labels), format_func=labels.get)
    r = d[d.roll_no == roll].iloc[0]
    grid = st.columns(3)
    vals = [grid[i % 3].number_input(s, 0.0, 100.0, 0.0 if pd.isna(r[c]) else float(r[c]), key=f"w{roll}{c}")
            for i, (c, s) in enumerate(names.items())]
    p = float(np.mean(vals))
    for col, (k, v) in zip(st.columns(4), [("Percentage", f"{p:.2f}%"), ("SGPA", f"{p/10:.2f}"), ("Grade", A.grade(p)),
                                          ("Result", "Pass" if min(vals) >= pass_mark else "Fail")]):
        col.metric(k, v)

elif page == "Insights":
    st.subheader("Attendance correlation")
    p = d[["attendance_percentage", "percentage"]].dropna()
    if len(p) < 3 or (p.nunique() < 2).any():
        st.info("At least three students with varying attendance and marks are needed.")
    else:
        x, y = p.attendance_percentage, p.percentage
        r_val = x.corr(y)
        a, b = st.columns(2)
        a.metric("Pearson r", f"{r_val:.3f}"); b.metric("Spearman rank r", f"{x.rank().corr(y.rank()):.3f}")
        strength = "very weak" if abs(r_val) < .2 else "weak" if abs(r_val) < .4 else "moderate" if abs(r_val) < .6 else "strong"
        st.write(f"The linear relationship is {strength} and {'positive' if r_val >= 0 else 'negative'}. Correlation does not show cause.")
        f = px.scatter(p, x="attendance_percentage", y="percentage", title="Trend line")
        xs = np.array([x.min(), x.max()])
        f.add_trace(go.Scatter(x=xs, y=np.polyval(np.polyfit(x, y, 1), xs), mode="lines", name="Trend")); show(f)
    st.subheader("Performance estimation")
    hist = pd.DataFrame()
    if "exam_date" in raw.columns.str.strip().str.lower():
        h = raw.rename(columns=lambda c: str(c).strip().lower()).copy()
        h["roll_no"] = h.roll_no.astype(str).str.strip().str.upper()
        h["date"] = pd.to_datetime(h.exam_date, errors="coerce", format="mixed")
        m = h[list(names)].apply(pd.to_numeric, errors="coerce")
        h["pct"] = m.where((m >= 0) & (m <= 100)).mean(axis=1, skipna=False)
        h = h[h.roll_no.isin(d.roll_no)].dropna(subset=["date", "pct"]).drop_duplicates(["roll_no", "date"])
        hist = h[h.groupby("roll_no").date.transform("nunique") >= 3]
    if hist.empty:
        st.info("Not enough history. Estimates need at least 3 exam dates for the same roll number. Upload one row per student per exam.")
    else:
        roll = st.selectbox("Student with history", sorted(hist.roll_no.unique()))
        h = hist[hist.roll_no == roll].sort_values("date")
        t = (h.date - h.date.iloc[0]).dt.days
        nxt = t.iloc[-1] + max(t.diff().median(), 1)
        st.metric("Estimated next percentage", f"{np.clip(np.polyval(np.polyfit(t, h.pct, 1), nxt), 0, 100):.1f}%")
        st.caption("A straight-line trend from past exams. It is a rough guide, not a prediction of certainty.")
        show(px.line(h, x="date", y="pct", markers=True, title="Exam history"))
        st.caption("With repeated exams, the other pages use each student’s first row. Upload the latest exam alone to analyse it.")

elif page == "Data":
    for i in issues: st.warning(i)
    if not issues: st.success("All checks passed: no invalid values, repeated roll numbers or calculation mismatches.")
    a, b, c = st.columns(3)
    a.metric("Uploaded rows", len(raw)); b.metric("Identical duplicate rows", int(raw.duplicated().sum())); c.metric("Missing cells", int(raw.isna().sum().sum()))
    st.subheader("Missing values by column")
    table(pd.DataFrame({"column": raw.columns, "missing": raw.isna().sum().values}))
    st.subheader("Uploaded data"); st.dataframe(raw, width="stretch")
    st.subheader("Cleaned data"); table(data); downloads("cleaned data", data, "cleaned")

else:
    sheets = {"Students": d, "Top 3": ranked[ranked["rank"] <= 3][cols], "Subject toppers": top,
              "Top 10": ranked[ranked["rank"] <= 10][cols], "Branches": A.branches(d),
              "Subjects": subject, "Risk": A.risks(d, min_att)}
    st.write("Reports follow the current filters.")
    st.download_button("Download complete analytics (Excel)", A.to_excel(sheets), "edutrack_analytics.xlsx", type="primary")
    for name, df in sheets.items():
        downloads(name, df, name.lower().replace(" ", "_"))
