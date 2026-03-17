import streamlit as st
import pandas as pd
import sqlite3
import datetime
from reportlab.pdfgen import canvas
from reportlab.graphics.barcode import code128
from reportlab.lib.units import mm
from io import BytesIO

# ---------------- CONFIG ----------------
st.set_page_config(page_title="MENOLOGY TRIMS TRACKING SYSTEM", layout="wide")

# ---------------- HEADER ----------------
col1, col2 = st.columns([8,1])
with col1:
    st.title("MENOLOGY TRIMS TRACKING SYSTEM")
with col2:
    st.image("logo.webp", width=120)

# ---------------- DB ----------------
def get_conn():
    return sqlite3.connect("trims.db", check_same_thread=False)

def create_table():
    conn = get_conn()
    c = conn.cursor()
    c.execute("""
    CREATE TABLE IF NOT EXISTS trims (
        trim_id TEXT PRIMARY KEY,
        trim_name TEXT,
        supplier TEXT,
        lot TEXT,
        factory_unit TEXT,
        total_qty INTEGER,
        balance INTEGER,
        date_added TEXT
    )
    """)
    conn.commit()
    conn.close()

create_table()

# ---------------- LOAD ----------------
def load_data():
    conn = get_conn()
    df = pd.read_sql("SELECT * FROM trims", conn)
    conn.close()
    return df

# ---------------- GENERATE ID ----------------
def generate_trim_id():
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT trim_id FROM trims ORDER BY trim_id DESC LIMIT 1")
    res = c.fetchone()
    conn.close()

    if not res:
        return "TRM0001"

    num = int(res[0].replace("TRM", "")) + 1
    return f"TRM{num:04d}"

# ---------------- BARCODE ----------------
def create_pdf(data):
    buffer = BytesIO()
    c = canvas.Canvas(buffer, pagesize=(60*mm, 40*mm))

    for _, row in data.iterrows():
        c.drawCentredString(30*mm, 32*mm, row["trim_id"])
        c.drawCentredString(30*mm, 27*mm, f"Lot: {row['lot']}")
        c.drawCentredString(30*mm, 23*mm, f"Qty: {row['total_qty']}")

        barcode = code128.Code128(row["trim_id"], barHeight=12*mm)
        barcode.drawOn(c, 5*mm, 8*mm)

        c.showPage()

    c.save()
    pdf = buffer.getvalue()
    buffer.close()
    return pdf

# ---------------- MAIN ----------------
df = load_data()

page = st.sidebar.selectbox("Menu",
    ["Dashboard","Add Trim","Issue Trim","View Data","Print Barcode","Delete"]
)

# ---------------- DASHBOARD ----------------
if page == "Dashboard":

    st.subheader("Dashboard")

    st.metric("Total Trims", len(df))
    st.metric("Total Stock", int(df["balance"].sum()) if not df.empty else 0)

    # Today
    st.subheader("Today Entries")
    today = str(datetime.date.today())
    today_df = df[df["date_added"] == today]

    st.dataframe(today_df)

    # Supplier graph
    st.subheader("Supplier Contribution")
    if not df.empty:
        st.bar_chart(df.groupby("supplier")["balance"].sum())

# ---------------- ADD ----------------
elif page == "Add Trim":

    st.subheader("Add Trim")

    name = st.text_input("Trim Name")
    supplier = st.text_input("Supplier")
    lot = st.text_input("Lot")
    unit = st.selectbox("Unit", ["Unit 10","Unit 16"])
    qty = st.number_input("Qty", min_value=0)

    if st.button("Add"):

        trim_id = generate_trim_id()

        conn = get_conn()
        c = conn.cursor()

        c.execute("INSERT INTO trims VALUES (?,?,?,?,?,?,?,?)", (
            trim_id, name, supplier, lot, unit, qty, qty, str(datetime.date.today())
        ))

        conn.commit()
        conn.close()

        st.success(f"Added {trim_id}")
        st.rerun()

# ---------------- ISSUE ----------------
elif page == "Issue Trim":

    code = st.text_input("Scan Trim ID")

    if code in df["trim_id"].values:

        row = df[df["trim_id"] == code].iloc[0]

        st.write(row)

        issue = st.number_input("Issue Qty", min_value=0)

        if st.button("Issue"):

            if issue <= row["balance"]:

                new_bal = row["balance"] - issue

                conn = get_conn()
                c = conn.cursor()

                c.execute("UPDATE trims SET balance=? WHERE trim_id=?",
                          (new_bal, code))

                conn.commit()
                conn.close()

                st.success("Issued")
                st.rerun()
            else:
                st.error("Not enough")

# ---------------- VIEW ----------------
elif page == "View Data":
    st.dataframe(df)

# ---------------- PRINT ----------------
elif page == "Print Barcode":

    lot = st.selectbox("Select Lot", df["lot"].unique())

    lot_df = df[df["lot"] == lot]

    if st.button("Generate"):

        pdf = create_pdf(lot_df)

        st.download_button("Download", pdf, "labels.pdf")

# ---------------- DELETE ----------------
elif page == "Delete":

    tid = st.selectbox("Select ID", df["trim_id"])

    if st.button("Delete"):

        conn = get_conn()
        c = conn.cursor()

        c.execute("DELETE FROM trims WHERE trim_id=?", (tid,))
        conn.commit()
        conn.close()

        st.success("Deleted")
        st.rerun()