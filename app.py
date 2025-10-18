
import os, sys, tempfile
from pathlib import Path
from datetime import date
import pandas as pd
import streamlit as st

ROOT = Path(__file__).parent.resolve()
if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))

from src.analyzer import list_sheets, load_all_excels, analyze_long_df, analyze_wide_with_overall  # noqa

st.set_page_config(page_title="Weekly Assessments Analyzer", layout="wide")
st.title("📅 Weekly Assessments Analyzer — فلترة حسب تاريخ الاستحقاق")

with st.sidebar:
    mode = st.radio("المصدر:", ["مجلد data/ في المستودع", "رفع ملفات من جهازك"])
    st.subheader("فلترة التاريخ")
    use_date = st.checkbox("تفعيل الفلترة")
    s, e = (None, None)
    if use_date:
        rng = st.date_input("النطاق", value=(date(2025,1,1), date(2025,12,31)))
        if isinstance(rng, tuple) and len(rng)==2:
            s, e = rng

btn = st.button("تشغيل التحليل الآن")

sheet_filter = {}
uploaded = None
tmp_dir = None
if mode == "رفع ملفات من جهازك":
    uploaded = st.file_uploader("ارفعي .xlsx/.xls", type=["xlsx","xls"], accept_multiple_files=True)
    if uploaded:
        tmp_dir = tempfile.mkdtemp(prefix="uploads_")
        st.subheader("تحديد الشيتات")
        for uf in uploaded:
            p = os.path.join(tmp_dir, uf.name)
            with open(p, "wb") as out: out.write(uf.getbuffer())
            try:
                sheets = list_sheets(p)
                chosen = st.multiselect(f"الشيتات من {uf.name}", sheets, default=sheets)
                sheet_filter[uf.name] = chosen
            except Exception as ex:
                st.error(f"فشل قراءة {uf.name}: {ex}")

def show_tables(grp: pd.DataFrame, title="الملخص"):
    st.subheader(title)
    st.dataframe(grp, use_container_width=True)
    st.download_button("تنزيل CSV", grp.to_csv(index=False).encode("utf-8"), "summary.csv", "text/csv")

if btn:
    try:
        folder = "data" if mode=="مجلد data/ في المستودع" else (tmp_dir or "data")
        frames, wide_frames = load_all_excels(folder, sheet_filter=sheet_filter if uploaded else None, date_range=(s,e) if use_date else None)
        if frames:
            long_df = pd.concat(frames, ignore_index=True)
            grp = analyze_long_df(long_df)
            show_tables(grp, "ملخص (Long)")
        if wide_frames:
            parts = []
            for f,s,df in wide_frames:
                parts.append(analyze_wide_with_overall(df, sheet_name=s, date_range=(s,e) if use_date else None))
            grp_wide = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
            if not grp_wide.empty:
                show_tables(grp_wide, "ملخص (Wide + Overall)")
        if not frames and not wide_frames:
            st.warning("لا توجد بيانات صالحة.")
    except Exception as ex:
        st.exception(ex)
else:
    st.info("اختاري الملفات والشيتات ثم اضغطي تشغيل. يمكنك تفعيل فلترة التاريخ.")
