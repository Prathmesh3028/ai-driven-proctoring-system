from __future__ import annotations

import streamlit as st

from src.services.auth_service import AuthService
from src.ui.bootstrap import bootstrap
from src.ui.session import login


bootstrap(page_title="Student Auth • Proctoring System")

st.title("Student Authentication")
st.caption("Register using PRN (unique) and login using PRN + password.")

tab_login, tab_register = st.tabs(["Login", "Register"])

with tab_login:
    prn = st.text_input("PRN Number", placeholder="e.g., PRN2026XXXX", key="student_login_prn")
    pwd = st.text_input("Password", type="password", key="student_login_password")
    if st.button("Login as Student", type="primary", key="student_login_btn"):
        res = AuthService.authenticate_student(prn_number=prn, password=pwd)
        if res.ok and res.user_id:
            login(role="student", user_id=res.user_id)
            st.success(res.message)
            st.switch_page("pages/3_Student_Dashboard.py")
        else:
            st.error(res.message)

with tab_register:
    full_name = st.text_input("Full Name", key="student_register_full_name")
    dept = st.text_input("Class / Department", key="student_register_department")
    roll = st.text_input("Roll Number", key="student_register_roll")
    prn_r = st.text_input("PRN Number (Unique Login ID)", key="student_register_prn")
    gmail = st.text_input("Gmail ID", placeholder="name@gmail.com", key="student_register_gmail")
    pwd_r = st.text_input("Password (min 8 chars)", type="password", key="student_register_password")
    if st.button("Register Student", type="primary", key="student_register_btn"):
        res = AuthService.register_student(
            full_name=full_name,
            department=dept,
            roll_number=roll,
            prn_number=prn_r,
            gmail_id=gmail,
            password=pwd_r,
        )
        if res.ok:
            st.success(res.message)
            st.info("Now login from the Login tab.")
        else:
            st.error(res.message)

