from __future__ import annotations

import streamlit as st

from src.services.auth_service import AuthService
from src.ui.bootstrap import bootstrap
from src.ui.session import login


bootstrap(page_title="Admin Auth • Proctoring System")

st.title("Admin / Teacher Authentication")
st.caption("Register using institutional email and login as Admin.")

tab_login, tab_register = st.tabs(["Login", "Register"])

with tab_login:
    email = st.text_input("Institutional Email", placeholder="teacher@institute.edu", key="admin_login_email")
    pwd = st.text_input("Password", type="password", key="admin_login_password")
    if st.button("Login as Admin", type="primary", key="admin_login_btn"):
        res = AuthService.authenticate_admin(institutional_email=email, password=pwd)
        if res.ok and res.user_id:
            login(role="admin", user_id=res.user_id)
            st.success(res.message)
            st.switch_page("pages/4_Admin_Dashboard.py")
        else:
            st.error(res.message)

with tab_register:
    full_name = st.text_input("Full Name", key="admin_register_full_name")
    subject = st.text_input("Subject Name", key="admin_register_subject")
    email_r = st.text_input("Institutional Email", placeholder="teacher@institute.edu", key="admin_register_email")
    pwd_r = st.text_input("Password (min 8 chars)", type="password", key="admin_register_password")
    if st.button("Register Admin", type="primary", key="admin_register_btn"):
        res = AuthService.register_admin(full_name=full_name, subject_name=subject, institutional_email=email_r, password=pwd_r)
        if res.ok:
            st.success(res.message)
            st.info("Now login from the Login tab.")
        else:
            st.error(res.message)

