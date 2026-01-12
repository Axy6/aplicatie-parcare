import streamlit as st
import sqlite3
import re
import pandas as pd
from datetime import datetime
from math import ceil

# --- CONFIGURARE PAGINĂ ---
st.set_page_config(page_title="Sistem Parcare Enterprise", layout="wide")

# --- CSS GLOBAL (Caps Lock, Design Butoane, PayPal) ---
st.markdown("""
    <style>
        input { text-transform: uppercase; }
        .stButton>button { width: 100%; border-radius: 5px; height: 3em; font-weight: bold; }
        .payment-box { padding: 30px; border-radius: 15px; border: 2px solid #003087; background-color: #f6f8fe; text-align: center; }
        .paypal-text { color: #003087; font-weight: bold; font-size: 24px; }
    </style>
""", unsafe_allow_html=True)

# --- DATABASE SETUP ---
def get_db_connection():
    conn = sqlite3.connect("parcare.db", check_same_thread=False)
    return conn

conn = get_db_connection()
c = conn.cursor()

c.execute("CREATE TABLE IF NOT EXISTS intrari (nr_inmatriculare TEXT, tip TEXT, loc INTEGER, ora_intrare TEXT, ora_iesire TEXT, durata_minute INTEGER, cost_total REAL)")
c.execute("CREATE TABLE IF NOT EXISTS blocari (nr_inmatriculare TEXT PRIMARY KEY)")
c.execute("CREATE TABLE IF NOT EXISTS utilizatori (username TEXT PRIMARY KEY, password TEXT, rol TEXT, data_creare TEXT)")

c.execute("INSERT OR IGNORE INTO utilizatori VALUES ('admin', 'admin123', 'admin', ?)", 
          (datetime.now().strftime("%Y-%m-%d %H:%M:%S"),))
conn.commit()

# --- STATE MANAGEMENT ---
if 'autentificat' not in st.session_state: st.session_state.autentificat = False
if 'view' not in st.session_state: st.session_state.view = 'home'
if 'plata_curenta' not in st.session_state: st.session_state.plata_curenta = None

# --- LOGICĂ VALIDARE ---
def validare_ro(nr):
    nr = nr.upper().replace(" ", "")
    coduri = ["AB","AR","AG","BC","BH","BN","BR","BT","BV","BZ","CS","CL","CJ","CT","CV","DB","DJ","GL","GR","GJ","HR","HD","IL","IS","IF","MM","MH","MS","NT","OT","PH","SM","SJ","SB","SV","TR","TM","TL","VS","VL","B"]
    if len(nr) < 6 or len(nr) > 7: return False
    cod = "B" if (len(nr) >= 2 and nr[0] == "B" and nr[1].isdigit()) else nr[:2]
    if cod not in coduri: return False
    pattern = r"B[0-9]{1,3}[A-Z]{3}" if cod == "B" else r"[A-Z]{2}[0-9]{1,2}[A-Z]{3}"
    return re.fullmatch(pattern, nr) is not None

# --- ECRAN AUTENTIFICARE ---
if not st.session_state.autentificat:
    st.title("🛡️ Management Acces Parcare")
    col_l, col_c, col_r = st.columns([1, 1.5, 1])
    with col_c:
        tab_login, tab_register = st.tabs(["🔐 Conectare", "📝 Înregistrare"])
        with tab_login:
            u_log = st.text_input("Utilizator", key="l_user")
            p_log = st.text_input("Parolă", type="password", key="l_pass")
            if st.button("Autentificare"):
                c.execute("SELECT rol FROM utilizatori WHERE username=? AND password=?", (u_log, p_log))
                res = c.fetchone()
                if res:
                    st.session_state.autentificat, st.session_state.rol_utilizator, st.session_state.nume_utilizator = True, res[0], u_log
                    st.rerun()
                else: st.error("Date incorecte!")
        with tab_register:
            u_reg = st.text_input("Nume nou", key="r_user")
            p_reg = st.text_input("Parolă nouă", type="password", key="r_pass")
            if st.button("Creează Cont"):
                c.execute("SELECT 1 FROM utilizatori WHERE username = ?", (u_reg,))
                if c.fetchone(): st.error("Nume ocupat!")
                else:
                    c.execute("INSERT INTO utilizatori VALUES (?, ?, 'user', ?)", (u_reg, p_reg, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
                    conn.commit()
                    st.success("Cont creat!")
    st.stop()

# --- SIDEBAR ---
st.sidebar.title(f"👤 {st.session_state.nume_utilizator.upper()}")
if st.sidebar.button("Deconectare"):
    st.session_state.autentificat = False
    st.rerun()

# --- NAVIGARE ---

if st.session_state.view == 'home':
    st.title("🏙️ Operare Sistem")
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("🚗 Intrare")
        nr_in = st.text_input("Nr. Inmatriculare").upper().strip()
        tip_v = st.selectbox("Tip vehicul", ["normal", "handicap", "electric"])
        if st.button("Verifică Acces"):
            c.execute("SELECT 1 FROM blocari WHERE nr_inmatriculare=?", (nr_in,))
            if nr_in and not c.fetchone() and validare_ro(nr_in):
                st.session_state.nr_inmatriculare, st.session_state.tip_vehicul, st.session_state.view = nr_in, tip_v, 'select_loc'
                st.rerun()
            else: st.error("Acces interzis sau număr invalid!")
            
    with c2:
        st.subheader("💳 Ieșire")
        nr_out = st.text_input("Nr. Ieșire").upper().strip()
        if st.button("Mergi la Plată"):
            c.execute("SELECT rowid, ora_intrare, loc FROM intrari WHERE nr_inmatriculare=? AND ora_iesire IS NULL", (nr_out,))
            row = c.fetchone()
            if row:
                t1 = datetime.strptime(row[1], "%Y-%m-%d %H:%M:%S")
                ore = ceil(max(1, (datetime.now() - t1).total_seconds() / 3600))
                st.session_state.plata_curenta = {"rowid": row[0], "nr": nr_out, "cost": ore * 3.0, "loc": row[2]}
                st.session_state.view = 'payment'
                st.rerun()
            else: st.error("Vehicul negăsit!")

    if st.session_state.rol_utilizator == 'admin':
        if st.sidebar.button("🛠️ PANOU ADMIN"):
            st.session_state.view = 'admin'; st.rerun()

elif st.session_state.view == 'select_loc':
    # --- CSS HACK PENTRU CULORI BUTOANE ---
    # Aceasta este partea nouă care aplică culorile
    st.markdown("""
        <style>
        /* Butoane Handicap (H) - Albastru deschis */
        div[data-testid="stButton"] button:has(p:contains("H")) {
            background-color: #AEDFF7 !important; color: black !important; border: none !important;
        }
        /* Butoane Electric (E) - Galben */
        div[data-testid="stButton"] button:has(p:contains("E")) {
            background-color: #FFF59D !important; color: black !important; border: none !important;
        }
        /* Butoane Normal (L) - Verde */
        div[data-testid="stButton"] button:has(p:contains("L")) {
            background-color: #8BC34A !important; color: white !important; border: none !important;
        }
        /* Butoane Dezactivate (Ocupate/Restricționate) - Gri */
        div[data-testid="stButton"] button:disabled {
            background-color: #9E9E9E !important; color: #d3d3d3 !important; opacity: 1 !important;
        }
        </style>
    """, unsafe_allow_html=True)
    
    st.subheader(f"📍 Alege loc pentru {st.session_state.nr_inmatriculare} ({st.session_state.tip_vehicul.upper()})")
    c.execute("SELECT loc FROM intrari WHERE ora_iesire IS NULL"); busy = [r[0] for r in c.fetchall()]
    
    # Legendă
    st.markdown("""
    <div style="display: flex; gap: 15px; margin-bottom: 15px; font-weight: bold; font-size: 0.9em;">
        <div style="background: #AEDFF7; padding: 5px 10px; border-radius: 5px; color: black;">♿ Handicap (H1-H15)</div>
        <div style="background: #FFF59D; padding: 5px 10px; border-radius: 5px; color: black;">⚡ Electric (E16-E25)</div>
        <div style="background: #8BC34A; padding: 5px 10px; border-radius: 5px; color: white;">🚗 Normal (L26-150)</div>
        <div style="background: #9E9E9E; padding: 5px 10px; border-radius: 5px; color: white;">🔒 Ocupat / Restricționat</div>
    </div>
    """, unsafe_allow_html=True)

    tip_vehicul = st.session_state.tip_vehicul
    cols = st.columns(10)
    for i in range(1, 151):
        # Determinare etichetă
        label = f"H{i}" if i <= 15 else (f"E{i}" if i <= 25 else f"L{i}")
        
        # Logica de dezactivare (restricții + locuri ocupate)
        is_disabled = False
        reason = ""
        if i in busy:
            is_disabled = True; reason = "Loc Ocupat"
        elif tip_vehicul == "normal" and i <= 25:
            is_disabled = True; reason = "Rezervat vehicule speciale"
        elif tip_vehicul == "electric" and i <= 15:
            is_disabled = True; reason = "Rezervat handicap"
        
        with cols[(i-1) % 10]:
            # Butonul standard Streamlit - CSS-ul de mai sus îl va colora automat
            if st.button(label, key=f"loc_{i}", disabled=is_disabled, help=reason):
                c.execute("INSERT INTO intrari (nr_inmatriculare, tip, loc, ora_intrare) VALUES (?, ?, ?, ?)",
                          (st.session_state.nr_inmatriculare, st.session_state.tip_vehicul, i, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
                conn.commit(); st.session_state.view = 'home'; st.rerun()
    
    st.markdown("---")
    st.button("⬅️ Anulează și Revino la Meniu", on_click=lambda: st.session_state.update({"view": "home"}))

elif st.session_state.view == 'payment':
    p = st.session_state.plata_curenta
    st.title("💳 Simulator Plată PayPal")
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.markdown(f"""
            <div class="payment-box">
                <h2 style="color: #003087;">PayPal Checkout</h2>
                <p style="color: black; font-size: 1.1em;">Vehicul: <b>{p['nr']}</b> | Loc: <b>{p['loc']}</b></p>
                <hr style="border-top: 1px solid #ccc;">
                <div class="paypal-text">Total de plată: {p['cost']:.2f} RON</div>
                <p style="color: #666; font-size: 0.9em; margin-top: 15px;">Tranzacție securizată SSL.</p>
            </div>
        """, unsafe_allow_html=True)
        st.write("")
        if st.button("✅ CONFIRMĂ PLATA (PayPal)"):
            c.execute("UPDATE intrari SET ora_iesire=?, cost_total=? WHERE rowid=?", 
                      (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), p['cost'], p['rowid']))
            conn.commit(); st.success("✅ Plată reușită! Locul a fost eliberat."); st.session_state.view = 'home'; st.rerun()
        if st.button("❌ ANULEAZĂ TRANZACȚIA"): st.session_state.view = 'home'; st.rerun()

elif st.session_state.view == 'admin':
    st.title("🛠️ Panou Administrator")
    if st.button("⬅️ Înapoi"): st.session_state.view = 'home'; st.rerun()
    t_bloc, t_hist, t_users = st.tabs(["🚫 Blocări", "📊 Istoric", "👥 Utilizatori"])
    with t_bloc:
        col1, col2 = st.columns(2)
        with col1:
            n_b = st.text_input("Blochează număr").upper().strip()
            if st.button("Blochează"):
                try: c.execute("INSERT INTO blocari VALUES (?)", (n_b,)); conn.commit(); st.rerun()
                except: pass
        with col2:
            df_b = pd.read_sql_query("SELECT * FROM blocari", conn)
            if not df_b.empty:
                s = st.selectbox("Deblochează", df_b['nr_inmatriculare'])
                if st.button("Șterge"): c.execute("DELETE FROM blocari WHERE nr_inmatriculare=?", (s,)); conn.commit(); st.rerun()
            st.table(df_b)
    with t_hist: st.dataframe(pd.read_sql_query("SELECT * FROM intrari", conn))
    with t_users:
        df_u = pd.read_sql_query("SELECT username, rol, data_creare FROM utilizatori", conn)
        st.dataframe(df_u, use_container_width=True)
        
        useri_altii = df_u[df_u['username'] != st.session_state.nume_utilizator]['username']
        if not useri_altii.empty:
            u_sel = st.selectbox("Selectează utilizator pentru modificare rol", useri_altii)
            c1_u, c2_u = st.columns(2)
            with c1_u:
                if st.button(f"Promovează {u_sel} la ADMIN"):
                    c.execute("UPDATE utilizatori SET rol='admin' WHERE username=?", (u_sel,)); conn.commit(); st.rerun()
            with c2_u:
                if st.button(f"Retrogradează {u_sel} la USER"):
                    c.execute("UPDATE utilizatori SET rol='user' WHERE username=?", (u_sel,)); conn.commit(); st.rerun()
        else: st.info("Nu există alți utilizatori de gestionat.")