
import os, re, glob
import pandas as pd
from pathlib import Path
from typing import Dict, List, Optional, Tuple

DATA_DIR = os.environ.get("DATA_DIR", "data")
COL_STUDENT, COL_SUBJECT, COL_ASSESSMENT, COL_SOLVED, COL_DUE = "student_name","subject","assessment_id","is_solved","due_date"
IGNORE_CODES = {"i","ab","x"}
AR_MONTHS = {"أكتوبر":"Oct","اكتوبر":"Oct","سبتمبر":"Sep","نوفمبر":"Nov","ديسمبر":"Dec","يناير":"Jan","فبراير":"Feb","مارس":"Mar","أبريل":"Apr","ابريل":"Apr","مايو":"May","يونيو":"Jun","يوليو":"Jul","أغسطس":"Aug","اغسطس":"Aug"}

def list_sheets(path:str):
    return pd.ExcelFile(path).sheet_names

def _read_sheet(path:str, sheet:str):
    from pathlib import Path
    engine = "xlrd" if Path(path).suffix.lower()==".xls" else None
    return pd.read_excel(path, sheet_name=sheet, engine=engine)

def _to_date_any(s):
    if pd.isna(s): return pd.NaT
    txt = str(s)
    for ar,en in AR_MONTHS.items():
        txt = txt.replace(ar, en)
    for dayfirst in (True, False):
        try:
            return pd.to_datetime(txt, dayfirst=dayfirst, errors="raise").date()
        except: pass
    return pd.NaT

def _detect_due(col: pd.Series):
    for v in col.head(10).tolist():
        d = _to_date_any(v)
        if pd.notna(d): return d
    return None

def analyze_wide_with_overall(df: pd.DataFrame, sheet_name:str, date_range=None):
    # identify columns
    student_col = next((c for c in df.columns if str(c).strip().lower() in ["student_name","اسم الطالب","student"]), None)
    if student_col is None: raise SystemExit("عمود اسم الطالب غير موجود")
    over_cols = [c for c in df.columns if str(c).strip().lower()=="overall"]
    if not over_cols: raise SystemExit("لا يوجد Overall")
    start = df.columns.get_loc(over_cols[0]) + 1
    assess_cols = list(df.columns[start:])
    due_map = {c:_detect_due(df[c]) for c in assess_cols}
    if date_range:
        s,e = date_range
        def ok(d): 
            if d is None or pd.isna(d): return False
            if s and d < s: return False
            if e and d > e: return False
            return True
        assess_cols = [c for c in assess_cols if ok(due_map.get(c))]
    rows=[]
    for _,row in df.iterrows():
        student = str(row[student_col]).strip()
        if not student: continue
        total=0; mcount=0
        for c in assess_cols:
            val = str(row.get(c,"")).strip().lower()
            if val in IGNORE_CODES: continue
            total += 1
            if val == "m": mcount += 1
        solved = max(total-mcount,0)
        pct = round((solved/total)*100,2) if total>0 else 0.0
        rows.append({"student_name":student,"subject":sheet_name,"total_assessments":total,"solved":solved,"solve_pct":pct})
    return pd.DataFrame(rows)

def analyze_long_df(df: pd.DataFrame):
    grp = df.groupby([COL_STUDENT, COL_SUBJECT], as_index=False).agg(
        total_assessments=(COL_ASSESSMENT, "nunique"), solved=(COL_SOLVED, "sum"))
    grp["solve_pct"] = (grp["solved"]/grp["total_assessments"]*100).round(2)
    return grp

def load_all_excels(folder:str, sheet_filter:Optional[Dict[str,List[str]]]=None, date_range=None):
    files = glob.glob(os.path.join(folder,"*.xlsx")) + glob.glob(os.path.join(folder,"*.xls"))
    frames=[]
    wide_frames=[]
    for f in files:
        xl = pd.ExcelFile(f)
        sheets = sheet_filter.get(os.path.basename(f)) if sheet_filter else xl.sheet_names
        for s in sheets:
            df = _read_sheet(f,s)
            # wide if has column 'Overall'
            if any(str(c).strip().lower()=="overall" for c in df.columns):
                wide_frames.append((f,s,df))
            else:
                if set([COL_STUDENT,COL_SUBJECT,COL_ASSESSMENT,COL_SOLVED]).issubset(df.columns):
                    if date_range and COL_DUE in df.columns:
                        dd = pd.to_datetime(df[COL_DUE], errors="coerce").dt.date
                        if date_range[0]: df = df[dd>=date_range[0]]
                        if date_range[1]: df = df[dd<=date_range[1]]
                    frames.append(df[[COL_STUDENT,COL_SUBJECT,COL_ASSESSMENT,COL_SOLVED]])
    return frames, wide_frames
