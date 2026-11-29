import io, zipfile
from datetime import date
import pandas as pd
import streamlit as st
from lib import auth, economy, qr, ui
from lib.db import table
from lib.ui import KIND_ICON

STATUS = {"owned": "comprado", "requested": "quiere usarlo", "redeemed": "hecho ✅", "cancelled": "reembolsado"}
PURCHASE_COLS = "id,kid_id,status,purchased_at,requested_at,redeemed_at,price_paid,kids(name),shop_items(name,kind)"

def confirm(pid: str) -> None:
    ui.flash(*(("success", "Marcado como hecho.") if economy.confirm_redeemed(pid) else ("warning", "Ya estaba cerrado.")))
    st.query_params.pop("redeem", None)

def refund(pid: str) -> None:
    ui.flash(*(("success", "Reembolsado.") if economy.cancel_purchase(pid)["ok"] else ("warning", "Ya estaba cerrado.")))
    st.query_params.pop("redeem", None)

def purchase_card(p: dict, done_label: str, key: str = "") -> None:
    """One open purchase with 'done' and 'refund'. Buttons are callbacks, so the list redraws without it."""
    item = p["shop_items"]
    when = (p["requested_at"] or p["purchased_at"])[:10]
    with st.container(border=True):
        st.markdown(f"{KIND_ICON[item['kind']]} **{item['name']}** · {p['kids']['name']}  \n:small[{when} · {p['price_paid']} 🪙]")
        with st.container(horizontal=True):
            st.button(done_label, key=f"ok{key}{p['id']}", type="primary", icon=":material/check:", on_click=confirm, args=(p["id"],))
            st.button("Reembolsar", key=f"rf{key}{p['id']}", icon=":material/undo:", on_click=refund, args=(p["id"],),
                      help="Cancela la compra y devuelve las monedas.")

with st.container(horizontal=True, vertical_alignment="center"):
    st.header("Admin", anchor=False, width="stretch")
    st.page_link("pages/story.py", label="Volver", icon=":material/arrow_back:")
if auth.admin_ok():
    ui.show_flash()
    kids = table("kids").select("id,name").order("name").execute().data

    # Link from the voucher email: show that one purchase first.
    if pid := st.query_params.get("redeem"):
        rows = table("purchases").select(PURCHASE_COLS).eq("id", pid).execute().data
        if rows and rows[0]["status"] in ("owned", "requested"):
            st.subheader("Voucher del email", anchor=False)
            purchase_card(rows[0], "Hecho", key="mail")
        else:
            st.caption("Ese voucher ya está cerrado.")
            st.query_params.pop("redeem", None)

    # on_change="rerun": only the open tab runs its queries.
    t_open, t_kids, t_days, t_qr, t_test, t_settings = st.tabs(["Pendiente", "Niños", "Días", "QR", "Pruebas", "Ajustes"],
                                                               on_change="rerun", key="admin_tab")

    if t_open.open:
        with t_open:
            rows = [p for p in table("purchases").select(PURCHASE_COLS).in_("status", ["owned", "requested"])
                    .order("purchased_at").execute().data if p["id"] != st.query_params.get("redeem")]   # shown above
            asked = [p for p in rows if p["status"] == "requested"]
            gifts = [p for p in rows if p["status"] == "owned" and p["shop_items"]["kind"] == "present"]
            unused = [p for p in rows if p["status"] == "owned" and p["shop_items"]["kind"] == "voucher"]
            st.subheader(f"Quieren usar ({len(asked)})", anchor=False)
            if not asked:
                st.caption("Nadie ha pedido usar un voucher.")
            for p in asked:
                purchase_card(p, "Hecho")
            st.subheader(f"Regalos por entregar ({len(gifts)})", anchor=False)
            if not gifts:
                st.caption("Ningún regalo pendiente.")
            for p in gifts:
                purchase_card(p, "Entregado")
            if unused:
                with st.expander(f"Vouchers sin usar ({len(unused)})"):
                    for p in unused:
                        purchase_card(p, "Hecho")

    if t_kids.open:
        with t_kids:
            name = st.segmented_control("Niño/a", [k["name"] for k in kids], default=kids[0]["name"] if kids else None,
                                        key="admin_kid", width="stretch")
            k = next((k for k in kids if k["name"] == name), None)
            if k:
                state = economy.state(k["id"])
                st.metric("Monedas", state["balance"], border=True)
                with st.form("adjust", clear_on_submit=True, border=True):
                    st.markdown("**Ajustar monedas**")
                    amount = st.number_input("Cantidad (negativa para quitar)", value=0, step=5)
                    note = st.text_input("Motivo", placeholder="p. ej. ayudó en casa")
                    if st.form_submit_button("Guardar", type="primary", width="stretch"):
                        res = economy.adjust_coins(k["id"], int(amount), note)
                        if res["ok"]:
                            ui.flash("success", f"Nuevo saldo de {k['name']}: {res['balance']} 🪙")
                            st.rerun()
                        st.error({"zero": "Pon una cantidad distinta de 0.",
                                  "negative": "El saldo no puede quedar por debajo de 0."}.get(res["reason"], res["reason"]))
                st.markdown("**Compras**")
                st.dataframe(pd.DataFrame([{"Artículo": f"{KIND_ICON[p['kind']]} {p['name']}", "Estado": STATUS[p["status"]],
                                            "Precio": p["price_paid"], "Comprado": p["purchased_at"][:10],
                                            "Hecho": (p["redeemed_at"] or "")[:10]} for p in state["purchases"]]),
                             hide_index=True, width="stretch")
                st.caption(f"{len(state['claimed'])} códigos encontrados.")

    if t_days.open:
        with t_days:
            found = {(c["kid_id"], c["day_id"]) for c in table("claims").select("kid_id,day_id").execute().data}
            days = (table("days").select("id,date,day_type,riddle_easy,riddle_hard,coop_half_a,coop_half_b,answer,base_coins")
                    .order("date").execute().data)
            st.dataframe([{"Fecha": d["date"][8:10] + "." + d["date"][5:7] + ".", "Tipo": d["day_type"],
                           **{k["name"]: "✅" if (k["id"], d["id"]) in found else "" for k in kids},
                           "Respuesta": d["answer"], "Monedas": d["base_coins"],
                           "Adivinanza fácil": d["riddle_easy"], "Adivinanza difícil": d["riddle_hard"],
                           "Mitad A (coop)": d["coop_half_a"], "Mitad B (coop)": d["coop_half_b"]} for d in days],
                         hide_index=True, width="stretch")

    if t_qr.open:
        with t_qr:
            base = st.secrets.get("APP_URL", "")
            if not qr.valid_base(base):
                st.warning("Pon la dirección pública de la app en `APP_URL` (secrets): va impresa en cada código.")
            else:
                codes = table("days").select("date,secret,answer").order("date").execute().data
                st.caption("Un código por día. Escóndelo donde dice; cada niño/a lo escanea con su móvil.")
                st.download_button("Descargar PDF para imprimir", qr.pdf(codes, base), "codigos_qr.pdf", "application/pdf",
                                   icon=":material/print:", type="primary", width="stretch")
                with st.grid("auto", min_column_width=140, gap="small"):
                    for d in codes:
                        st.image(qr.png(qr.claim_url(base, d["secret"])),
                                 caption=f"Día {int(d['date'][-2:])} · {d['answer'] or '-'}", width="stretch")

    if t_test.open:
        with t_test:
            st.caption("Prueba la app real con el niño de prueba «Prueba»: entra con su nombre y PIN (también desde un "
                       "código QR escaneado), y para él el calendario va en la fecha de prueba. Isabel y Sebastian siguen "
                       "con la fecha real, y lo que haga «Prueba» nunca les da monedas. Sus compras sí ocupan stock "
                       "hasta «Fin de prueba».")
            test = next(iter(table("kids").select("id,test_today").eq("is_test", True).execute().data), None)
            active = bool(test and test["test_today"])
            with st.form("test_mode", border=True):
                day = st.date_input("Fecha de prueba", format="DD.MM.YYYY",
                                    value=date.fromisoformat(test["test_today"]) if active else date(date.today().year, 12, 1))
                pin = st.text_input("PIN de «Prueba» (4 cifras)", type="password", max_chars=4,
                                    help="Obligatorio la primera vez; déjalo vacío para mantenerlo.")
                go = st.form_submit_button("Activar prueba" if not active else "Cambiar fecha", type="primary", width="stretch")
            if go:
                if (pin or not test) and not auth.valid_kid_pin(pin):
                    st.error("El PIN debe tener 4 cifras.")
                else:
                    if test:
                        table("kids").update({"test_today": day.isoformat()}).eq("id", test["id"]).execute()
                        if pin:
                            auth.set_kid_pin(test["id"], pin)
                    else:
                        table("kids").insert({"name": "Prueba", "pin_hash": auth.hash_pin(pin), "is_test": True,
                                              "test_today": day.isoformat()}).execute()
                    auth.list_kid_names.clear()   # «Prueba» shows in the login at once
                    ui.flash("success", f"Prueba activa con fecha {day:%d.%m.}. Si ya estabas dentro como «Prueba», sal y vuelve a entrar.")
                    st.rerun()
            if active:
                st.success(f"Prueba activa: «Prueba» vive el {test['test_today'][8:]}.{test['test_today'][5:7]}.",
                           icon=":material/science:")
                if st.button("Fin de prueba", icon=":material/restart_alt:", width="stretch",
                             help="Borra escaneos, compras y monedas de «Prueba» y lo oculta del inicio."):
                    economy.debug_reset_kid(test["id"])
                    table("kids").update({"test_today": None}).eq("id", test["id"]).execute()
                    auth.list_kid_names.clear()
                    ui.flash("success", "Prueba terminada: «Prueba» está oculto y sin datos.")
                    st.rerun()

    if t_settings.open:
        with t_settings:
            st.subheader("PIN de los niños", anchor=False)
            with st.form("reset_pin", clear_on_submit=True):
                kid = st.selectbox("Niño/a", kids, format_func=lambda k: k["name"])
                new_pin = st.text_input("PIN nuevo (4 cifras)", type="password", max_chars=4)
                reset = st.form_submit_button("Restablecer PIN", width="stretch")
            if reset:
                if auth.valid_kid_pin(new_pin):
                    auth.set_kid_pin(kid["id"], new_pin)
                    st.success(f"PIN de {kid['name']} restablecido y bloqueo quitado.")
                else:
                    st.error("El PIN debe tener 4 cifras.")

            st.subheader("PIN de administrador", anchor=False)
            auth.change_pin_form(lambda pin: "" if auth.check_admin_pin(pin) else "PIN incorrecto.",
                                 auth.set_admin_pin, four_digits=False)

            st.subheader("Copia de seguridad", anchor=False)
            if st.button("Preparar export CSV", icon=":material/download:"):
                buf = io.BytesIO()
                with zipfile.ZipFile(buf, "w") as z:
                    for t in ["kids", "days", "claims", "coop_solves", "shop_items", "purchases", "ledger"]:
                        z.writestr(f"{t}.csv", pd.DataFrame(table(t).select("*").execute().data).to_csv(index=False))
                st.download_button("Descargar ZIP", buf.getvalue(), "backup.zip", "application/zip")

            st.subheader("Resumen de compras", anchor=False)
            rows = table("purchases").select("status,kids(name),shop_items(name)").neq("status", "cancelled").execute().data
            if rows:
                df = pd.DataFrame([{"Artículo": r["shop_items"]["name"], "Niño/a": r["kids"]["name"]} for r in rows])
                st.dataframe(pd.crosstab(df["Artículo"], df["Niño/a"], margins=True, margins_name="Total"), width="stretch")
            else:
                st.caption("Todavía no hay compras.")
