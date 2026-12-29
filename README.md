# EduTrack AI: Smart Student Performance Analysis Dashboard

## Run locally (Python 3.10+)
    pip install -r requirements.txt
    streamlit run app.py
Open http://localhost:8501. The app loads `final_cleaned_student_performance_dataset.csv` if present, otherwise `student_data.xlsx`. You can also upload CSV or Excel (first sheet, 10 MB maximum).

## Data format
Required: `roll_no`, `student_name`, `subject_1_marks` … (out of 100).
Optional: `subject_N_name`, `branch`, `class`, `attendance_percentage`, `exam_date`.

## Rules
- Pass: every subject at or above the pass mark (default 35).
- Percentage: total divided by the number of subjects. SGPA: percentage / 10. Use your college's official formula if it differs.
- Grades: O 90+, A+ 80+, A 70+, B+ 60+, B 50+, C 40+, F below 40. Grade and result are separate, so a student can fail one subject yet have a passing grade.
- College ranking: passed students only, by total marks; ties share a position.
- "AI" features are transparent rules and statistics, not a trained model.
- Estimation needs 3+ exam dates per student.

## Test
    python test_app.py

## Deploy on Streamlit Community Cloud
1. Push this folder to a **private** GitHub repository.
2. At share.streamlit.io choose Create app, pick the repository, set the main file to `app.py`, and deploy.
3. In the app's sharing settings, limit viewers to invited people.

**Privacy:** the data holds names, dates of birth and marks. The app has no login of its own, so do not deploy it publicly with real records. To ship without data, delete `student_data.xlsx` and `test_app.py`; users then upload a file.

## Other servers
    streamlit run app.py --server.address 0.0.0.0 --server.port 8501
Put it behind HTTPS and authentication.
