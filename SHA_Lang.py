# SHA_Connect.py
# Kisumu County Referral Hospital - SHA Awareness Platform
# Fully integrated: multilingual UI, FAQs & chatbot (OpenAI optional),
# SMS/Voice (Twilio optional), persistent local caching, outbox queue, analytics, partners, feedback, reminders, dashboard.
#
# Usage:
# 1. put this file in a folder
# 2. create a ./data folder (the app will create it automatically)
# 3. set credentials in Streamlit secrets or environment variables:
#    - For Twilio (optional): in Streamlit secrets
#        [twilio]
#        account_sid = "ACxxxxx"
#        auth_token = "xxxx"
#        from_number = "+1...."
#    - For OpenAI (optional): in Streamlit secrets
#        [openai]
#        api_key = "sk-..."
#
# Run: streamlit run SHA_Connect.py

import streamlit as st
import pandas as pd
import numpy as np
import datetime
import os
import json
import traceback

# Optional dependencies (import safely)
try:
    from twilio.rest import Client as TwilioClient
except Exception:
    TwilioClient = None

try:
    import openai
except Exception:
    openai = None

try:
    from googletrans import Translator as GTTranslator
except Exception:
    GTTranslator = None

# ---------------------------
# Configuration & data paths
# ---------------------------
DATA_DIR = "./data"
os.makedirs(DATA_DIR, exist_ok=True)

PARTNERS_FILE = os.path.join(DATA_DIR, "partners.json")
MESSAGES_FILE = os.path.join(DATA_DIR, "message_logs.json")
FEEDBACK_FILE = os.path.join(DATA_DIR, "feedback.json")
REMINDERS_FILE = os.path.join(DATA_DIR, "reminders.json")
OUTBOX_FILE = os.path.join(DATA_DIR, "outbox.json")

# ---------------------------
# Helpers: JSON persistence
# ---------------------------
def save_df_to_file(df: pd.DataFrame, path: str):
    try:
        # to_json with force_ascii=False preserves unicode (local languages)
        df.to_json(path, orient="records", force_ascii=False, date_format="iso")
    except Exception:
        # fallback using python json
        with open(path, "w", encoding="utf-8") as f:
            json.dump(df.to_dict(orient="records"), f, ensure_ascii=False, indent=2)

def load_df_from_file(path: str, columns=None):
    if not os.path.isfile(path):
        if columns:
            return pd.DataFrame(columns=columns)
        return pd.DataFrame()
    try:
        df = pd.read_json(path, orient="records")
        if columns:
            # ensure expected columns exist
            for c in columns:
                if c not in df.columns:
                    df[c] = ""
            return df[columns]
        return df
    except Exception:
        try:
            with open(path, "r", encoding="utf-8") as f:
                records = json.load(f)
            df = pd.DataFrame(records)
            if columns:
                for c in columns:
                    if c not in df.columns:
                        df[c] = ""
                return df[columns]
            return df
        except Exception:
            return pd.DataFrame()

# ---------------------------
# App UI / startup
# ---------------------------
st.set_page_config(page_title="SHA Connect — Kisumu County Referral Hospital", layout="wide")
st.title("SHA Connect — Kisumu County Referral Hospital")
st.markdown("An awareness & outreach platform (Swahili, Luo, Luhya, English).")

# Sidebar navigation
st.sidebar.title("Navigation")
PAGES = [
    "Home",
    "FAQs & Chatbot",
    "Multilingual Messages",
    "Outreach Partners",
    "Community Feedback",
    "Notifications & Reminders",
    "Campaign Dashboard",
    "Outbox",
    "Settings"
]
choice = st.sidebar.radio("Go to:", PAGES)

language_options = ["English", "Swahili", "Luo", "Luhya"]
selected_language = st.sidebar.selectbox("Choose Language:", language_options)

# ---------------------------
# Load persisted data into session state
# ---------------------------
if "partners_df" not in st.session_state:
    st.session_state.partners_df = load_df_from_file(PARTNERS_FILE, columns=["Name", "Role", "Language", "Contact", "Campaign Assigned"])

if "message_logs" not in st.session_state:
    st.session_state.message_logs = load_df_from_file(MESSAGES_FILE, columns=["Recipient", "Message", "Language", "Date Sent", "Type", "Status"])

if "feedback_df" not in st.session_state:
    st.session_state.feedback_df = load_df_from_file(FEEDBACK_FILE, columns=["Name", "Message", "Language", "Date Submitted"])

if "reminders_df" not in st.session_state:
    st.session_state.reminders_df = load_df_from_file(REMINDERS_FILE, columns=["Task", "Due Date", "Assigned To", "Status"])

if "outbox_df" not in st.session_state:
    st.session_state.outbox_df = load_df_from_file(OUTBOX_FILE, columns=["Recipient", "Message", "Language", "Date Created", "Type", "Attempts"])

# ---------------------------
# ---------------------------
# Translation utilities and custom translations
# ---------------------------

faq_translations = {
    "English": {
        "What is SHA?": "SHA stands for Social Health Authority, which provides health services and benefits.",
        "How can I register for SHA?": "You can register at your nearest health center or via the SHA portal.",
        "Which services are covered?": "SHA covers preventive care, maternal care, and essential treatments.",
        "Is SHA free or do I need to pay?": "Some services are free, but others may require a small contribution depending on the package.",
        "Who is eligible for SHA?": "All Kenyan citizens and residents are eligible to register for SHA.",
        "Can I use SHA in any hospital?": "Yes, SHA can be used in all public hospitals and selected private facilities.",
        "Does SHA cover emergencies?": "Yes, SHA covers emergency medical care.",
        "Can I register my children under SHA?": "Yes, dependents such as children and spouses can be included.",
        "How do I check if I am registered?": "You can check your registration status online or at a health center.",
        "What should I do if I lose my SHA card?": "Visit your nearest health center or SHA office to request a replacement.",
        "Thank you for your feedback!": "Thank you for your feedback!"
    },

    "Swahili": {
        "SHA ni nini?": "SHA inamaanisha Mamlaka ya Afya ya Jamii, ambayo inatoa huduma na manufaa ya afya.",
        "Ninawezaje kujisajili kwa SHA?": "Unaweza kujisajili katika kituo cha afya kilicho karibu nawe au kupitia tovuti ya SHA.",
        "Huduma zipi zinashughulikiwa?": "SHA inagharamia huduma za kinga, huduma za uzazi, na matibabu muhimu.",
        "Je, SHA ni bure au nahitaji kulipa?": "Baadhi ya huduma ni bure, lakini zingine zinahitaji mchango mdogo kulingana na kifurushi.",
        "Nani anastahiki kwa SHA?": "Raia wote wa Kenya na wakaazi wanastahiki kujisajili kwa SHA.",
        "Je, naweza kutumia SHA katika hospitali yoyote?": "Ndiyo, SHA inatumika katika hospitali zote za umma na vituo binafsi vilivyochaguliwa.",
        "Je, SHA inashughulikia dharura?": "Ndiyo, SHA inashughulikia huduma za dharura za matibabu.",
        "Naweza kusajili watoto wangu chini ya SHA?": "Ndiyo, wategemezi kama watoto na wenzi wanaweza kuingizwa.",
        "Ninawezaje kujua kama nimesajiliwa?": "Unaweza kuangalia hali ya usajili mtandaoni au katika kituo cha afya.",
        "Nifanye nini nikikosa kadi ya SHA?": "Tembelea kituo cha afya kilicho karibu nawe au ofisi ya SHA kuomba kadi mpya.",
        "Asante kwa maoni yako!": "Asante kwa maoni yako!"
    },

    "Luo": {
        "SHA en ang'o?": "SHA en Social Health Authority, ma orit gi dhok yi mondo giko gi bedo mag dhok.",
        "Nadi inyalo bedo e SHA?": "Inyalo registr kendo e health center maduong' gi e SHA portal.",
        "Nadi tiende ma SHA oyudo?": "SHA en giko mag preventive care, maternal care, kod treatments ma nyaka.",
        "SHA en nono kata inyalo chulogi?": "Kitiyo moko en nono, to moko nyalo kawo chul kata matin machielo.",
        "Ng'a ma inyalo bedo gi SHA?": "Jodak Kenya duto gi joma nigi res ngima inyalo bedo gi SHA.",
        "Inyalo tiyo gi SHA e hospital moro amora?": "Ee, inyalo tiyo gi SHA e hospitala duto ma ja-State gi moko ma obedo approved.",
        "SHA biro orito emergencies?": "Ee, SHA biro konyo e ndalo ma emergency.",
        "Nadi inyalo keto nyithindo e SHA?": "Ee, nyithindo gi mon ma inyalo keto e kaka dependents.",
        "Nadi inyalo ng'eyo ka abedo registered?": "Inyalo temo ka in registered online kata e health center.",
        "Nadi anyalo yudo kadi ma obiro ka aluwo?": "Dhi e health center maduong' kata SHA office mondo inyal goyo kadi manyien.",
        "Erokamano kuom paro ni!": "Awuoyo gi nyalo walo!"
    },

    "Luhya": {
        "SHA nindi?": "SHA ni Social Health Authority, ebuya amagara netaweire.",
        "Wekha okhulikhila ku SHA nindi?": "Olwikhilire kuhealth center oba e SHA portal.",
        "Nindi ebisese ebyo SHA ibuyire?": "SHA ibuyire preventive care, maternal care, ne essential treatments.",
        "SHA nibere bukhaya nende mbela?": "Ebisese bimu nibere bukhaya, naye ebirala bulikhilanga obusolo butiti.",
        "Niwenyefwa wosi bali nende SHA?": "Abandu bosi be Kenya nende abakhaya nibasungulwa khukhila ku SHA.",
        "Nisena khukozesa SHA mu hospital esio yosi?": "Ee, SHA nibakhozesa mu hospitala yosi yebukhaya nende bimu bia private bibakhulile.",
        "SHA ibachuranga emergency?": "Ee, SHA ibachuranga obulala obwa emergency.",
        "Nisena khusangila abana bange mu SHA?": "Ee, abana nende musakhulu nibasambwa khuli dependents.",
        "Nisena khwiyanza khukhwola obwikhilile bwanje?": "Wena khwiyanza khukhwola online oba mu health center.",
        "Nisena khwiyanza khwibula khadi ya SHA?": "Leka health center oba SHA office khukhwola khadi emupi.",
        "Webale muno okhu": "Webale muno okhu"
    }
}

def safe_translate(text: str, lang: str) -> str:
    """
    FAQ translation helper:
    - If text exists in chosen language: return it
    - Else, return the original text
    """
    if not text:
        return text
    return faq_translations.get(lang, {}).get(text, text)


# ---------------------------
# Outbox management (with Status column + UI tables + Process Button)
# ---------------------------
def add_to_outbox(recipient, message, language, msg_type="sms"):
    row = {
        "Recipient": recipient,
        "Message": message,
        "Language": language,
        "Date Created": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "Type": msg_type,
        "Attempts": 0,
        "Status": "Pending",
    }
    st.session_state.outbox_df = pd.concat(
        [st.session_state.outbox_df, pd.DataFrame([row])], ignore_index=True
    )
    save_df_to_file(st.session_state.outbox_df, OUTBOX_FILE)
    st.success("Message queued to outbox.")


def process_outbox(max_attempts=3):
    if st.session_state.outbox_df.empty:
        st.info("Outbox is empty.")
        return []

    results = []
    for idx, row in st.session_state.outbox_df.copy().iterrows():
        attempts = int(row.get("Attempts", 0))

        if attempts >= max_attempts:
            st.session_state.outbox_df.at[idx, "Status"] = "Failed"
            results.append((idx, False, "max attempts reached"))
            continue

        recipient = row["Recipient"]
        message = row["Message"]
        msg_type = row.get("Type", "sms")
        language = row.get("Language", "English")

        # Try to send
        if msg_type == "sms":
            ok, info = safe_send_sms(recipient, message)
        else:
            ok, info = safe_make_call(recipient, message)

        # Update attempts
        st.session_state.outbox_df.at[idx, "Attempts"] = attempts + 1

        if ok:
            # Success -> log + remove from outbox
            sent_row = {
                "Recipient": recipient,
                "Message": message,
                "Language": language,
                "Date Sent": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "Type": msg_type,
                "Status": "Sent",
            }
            st.session_state.message_logs = pd.concat(
                [st.session_state.message_logs, pd.DataFrame([sent_row])],
                ignore_index=True,
            )
            st.session_state.outbox_df = st.session_state.outbox_df.drop(idx)
            results.append((idx, True, info))
        else:
            # Still retrying or permanently failed
            if attempts + 1 < max_attempts:
                st.session_state.outbox_df.at[idx, "Status"] = "Retrying"
            else:
                st.session_state.outbox_df.at[idx, "Status"] = "Failed"
            results.append((idx, False, info))

    # Save state
    save_df_to_file(st.session_state.outbox_df, OUTBOX_FILE)
    save_df_to_file(st.session_state.message_logs, MESSAGES_FILE)
    return results


# ---------------------------
# Streamlit UI for Outbox & Logs
# ---------------------------
def show_outbox_and_logs():
    st.subheader("📤 Outbox")
    if st.session_state.outbox_df.empty:
        st.info("No messages in Outbox.")
    else:
        st.dataframe(st.session_state.outbox_df)

    # Process Outbox Button
    if st.button("📤 Process Outbox Now"):
        results = process_outbox()
        if results:
            for idx, success, info in results:
                if success:
                    st.success(f"Message {idx} sent successfully ✅ ({info})")
                else:
                    st.warning(f"Message {idx} failed ❌ ({info})")

    st.subheader("📑 Message Logs")
    if st.session_state.message_logs.empty:
        st.info("No messages sent yet.")
    else:
        st.dataframe(st.session_state.message_logs)

# ---------------------------
# Utility: persist all main tables
# ---------------------------
def persist_all():
    save_df_to_file(st.session_state.partners_df, PARTNERS_FILE)
    save_df_to_file(st.session_state.message_logs, MESSAGES_FILE)
    save_df_to_file(st.session_state.feedback_df, FEEDBACK_FILE)
    save_df_to_file(st.session_state.reminders_df, REMINDERS_FILE)
    save_df_to_file(st.session_state.outbox_df, OUTBOX_FILE)

# ---------------------------
# Pages / Functionality
# ---------------------------
if choice == "Home":
    st.subheader("Home")
    st.markdown("""
    - Learn about SHA services.
    - Access resources and community outreach events.
    - Use the sidebar to navigate: FAQs & Chatbot, Messaging, Partners, Feedback, Reminders, Dashboard.
    """)
    st.info("App caches data locally in ./data — this helps in areas with intermittent internet. Use the Outbox page to re-send queued messages when network is back.")

# ---------------------------
# FAQs & Chatbot
# ---------------------------
elif choice == "FAQs & Chatbot":
    st.subheader("FAQs")
    for q, a in faqs.items():
        with st.expander(safe_translate(q, selected_language)):
            st.write(safe_translate(a, selected_language))

    st.subheader("Ask the Chatbot")
    user_input = st.text_input("Type your question here:")
    if st.button("Get Answer"):
        if not user_input:
            st.warning("Please enter a question.")
        else:
            # Prefer OpenAI if configured and available
            if openai and configure_openai_api():
                try:
                    # Use ChatCompletion (gpt-3.5-turbo or gpt-4 depending on user)
                    response = openai.ChatCompletion.create(
                        model="gpt-3.5-turbo",
                        messages=[{"role": "system", "content": "You are a helpful assistant for SHA health services in Kisumu. Keep answers short and local-language friendly."},
                                  {"role": "user", "content": user_input}]
                    )
                    answer = response.choices[0].message.content.strip()
                    st.markdown(f"**Chatbot (AI) Response:** {safe_translate(answer, selected_language)}")
                except Exception as e:
                    st.error(f"OpenAI error: {e}")
                    # fallback to simple keyword-based reply
                    fallback = "Sorry, I couldn't fetch an AI response. Here is a simple answer attempt."
                    for q, a in faqs.items():
                        if user_input.lower() in q.lower() or user_input.lower() in a.lower():
                            fallback = a
                            break
                    st.markdown(f"**Chatbot (Fallback):** {safe_translate(fallback, selected_language)}")
            else:
                # simple keyword-based chatbot
                response = "Sorry, I don't have an answer for that yet."
                for q, a in faqs.items():
                    if user_input.lower() in q.lower() or user_input.lower() in a.lower():
                        response = a
                        break
                st.markdown(f"**Chatbot Response:** {safe_translate(response, selected_language)}")

from googletrans import Translator

# extend safe_translate
translator = Translator()

def safe_translate(text, target_lang):
    """
    Try FAQ dictionary translation first, else fallback to Google Translate.
    target_lang is one of ["English", "Swahili", "Luo", "Luhya"]
    """
    try:
        # 1. Try FAQ dictionary
        if "faq_dict" in st.session_state and target_lang in st.session_state["faq_dict"]:
            if text in st.session_state["faq_dict"][target_lang]:
                return st.session_state["faq_dict"][target_lang][text]

        # 2. Fallback: Google Translate
        lang_map = {
            "English": "en",
            "Swahili": "sw",
            "Luo": "ach",   # Luo is not officially supported; using code "ach"
            "Luhya": "luy" # same case, "luy" is recognized for Luhya
        }
        target_code = lang_map.get(target_lang, "en")
        result = translator.translate(text, dest=target_code)
        return result.text

    except Exception as e:
        return text  # if translation fails, just return original

# ---------------------------
# Multilingual Messages (SMS/Voice)
# ---------------------------
elif choice == "Multilingual Messages":
    st.subheader("Send Multilingual Messages")
    if not twilio_configured() or TwilioClient is None:
        st.warning("⚠️ Twilio not configured or library missing. Messages will be queued to Outbox if 'Send' is attempted. "
                   "To enable live SMS/Voice, set Twilio credentials in Streamlit secrets or environment variables and install twilio library.")

    # Recipient + message input
    recipient = st.text_input("Recipient phone number (with country code):")
    msg_text = st.text_area("Message text")

    # Language + message type
    language_options = ["English", "Swahili", "Luo", "Luhya"]
    col1, col2 = st.columns(2)
    with col1:
        msg_type = st.selectbox("Message Type", ["sms", "voice"])
    with col2:
        msg_lang = st.selectbox("Message Language", language_options, index=0)

    # Send button
    if st.button("Send Now"):
        if not recipient or not msg_text:
            st.warning("⚠️ Please enter recipient and message.")
        else:
            translated = safe_translate(msg_text, msg_lang)

            if msg_type == "sms":
                ok, info = safe_send_sms(recipient, translated) if twilio_configured() and TwilioClient else (False, "Twilio not configured")
                if ok:
                    st.success(f"✅ SMS sent: {info}")
                    log_row = {
                        "Recipient": recipient,
                        "Message": translated,
                        "Language": msg_lang,
                        "Date Sent": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "Type": "sms",
                        "Status": "Sent"
                    }
                    st.session_state.message_logs = pd.concat([st.session_state.message_logs, pd.DataFrame([log_row])], ignore_index=True)
                    save_df_to_file(st.session_state.message_logs, MESSAGES_FILE)
                else:
                    st.error(f"❌ Send failed: {info} — queued to Outbox.")
                    add_to_outbox(recipient, translated, msg_lang, msg_type="sms")

            else:  # voice call
                ok, info = safe_make_call(recipient, translated) if twilio_configured() and TwilioClient else (False, "Twilio not configured")
                if ok:
                    st.success(f"📞 Voice call initiated: {info}")
                    log_row = {
                        "Recipient": recipient,
                        "Message": translated,
                        "Language": msg_lang,
                        "Date Sent": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "Type": "voice",
                        "Status": "Sent"
                    }
                    st.session_state.message_logs = pd.concat([st.session_state.message_logs, pd.DataFrame([log_row])], ignore_index=True)
                    save_df_to_file(st.session_state.message_logs, MESSAGES_FILE)
                else:
                    st.error(f"❌ Voice send failed: {info} — queued to Outbox.")
                    add_to_outbox(recipient, translated, msg_lang, msg_type="voice")

    # Note about translations
    st.caption("ℹ️ Messages will use FAQ translations if available, otherwise Google Translate will be used for free text.")

    # Recent messages log
    st.markdown("#### Recent Messages")
    if not st.session_state.message_logs.empty:
        st.dataframe(st.session_state.message_logs.sort_values("Date Sent", ascending=False).head(15))
    else:
        st.info("No messages logged yet.")

# ---------------------------
# ---------------------------
# Outreach Partners
# ---------------------------
elif choice == "Outreach Partners":
    st.subheader("Community & Influencer Outreach")

    # Add Partner
    with st.expander("➕ Add New Partner"):
        name = st.text_input("Partner Name")
        role = st.selectbox("Role", ["Community Leader", "Influencer", "Volunteer"])
        langs = st.multiselect("Languages Spoken", language_options)
        contact = st.text_input("Contact Info (phone/email)")
        campaign = st.text_input("Campaign Assigned")
        if st.button("Add Partner"):
            if not name:
                st.warning("Partner name is required.")
            else:
                new_partner = {
                    "Name": name,
                    "Role": role,
                    "Language": ", ".join(langs),
                    "Contact": contact,
                    "Campaign Assigned": campaign
                }
                st.session_state.partners_df = pd.concat(
                    [st.session_state.partners_df, pd.DataFrame([new_partner])],
                    ignore_index=True
                )
                save_df_to_file(st.session_state.partners_df, PARTNERS_FILE)
                st.success(f"Partner {name} added.")

    # Show registered partners
    st.markdown("#### Registered Partners")
    if not st.session_state.partners_df.empty:
        st.dataframe(st.session_state.partners_df)
    else:
        st.info("No partners registered yet.")

    # Search
    search = st.text_input("🔍 Search partner by name")
    if search:
        filtered = st.session_state.partners_df[
            st.session_state.partners_df["Name"].str.contains(search, case=False, na=False)
        ]
        st.dataframe(filtered)

    # --- New: Send Message to Partner ---
    if not st.session_state.partners_df.empty:
        st.markdown("### 📩 Send Message to Partner")
        partner_names = st.session_state.partners_df["Name"].tolist()
        selected_partner = st.selectbox("Select Partner", partner_names)

        if selected_partner:
            partner_row = st.session_state.partners_df[
                st.session_state.partners_df["Name"] == selected_partner
            ].iloc[0]

            st.write(f"**Role:** {partner_row['Role']}")
            st.write(f"**Contact:** {partner_row['Contact']}")
            st.write(f"**Languages:** {partner_row['Language']}")

            msg_text = st.text_area("Message text")
            msg_type = st.radio("Message Type", ["sms", "voice"], horizontal=True)

            if st.button("Send Message"):
                if not msg_text:
                    st.warning("⚠️ Please enter a message.")
                else:
                    # Pick first language listed
                    preferred_lang = partner_row["Language"].split(",")[0].strip()
                    translated = safe_translate(msg_text, preferred_lang)

                    if msg_type == "sms":
                        ok, info = safe_send_sms(partner_row["Contact"], translated) if twilio_configured() and TwilioClient else (False, "Twilio not configured")
                        if ok:
                            st.success(f"✅ SMS sent to {partner_row['Name']}: {info}")
                        else:
                            st.error(f"❌ Send failed: {info} — queued to Outbox.")
                            add_to_outbox(partner_row["Contact"], translated, preferred_lang, msg_type="sms")
                    else:
                        ok, info = safe_make_call(partner_row["Contact"], translated) if twilio_configured() and TwilioClient else (False, "Twilio not configured")
                        if ok:
                            st.success(f"📞 Voice call initiated for {partner_row['Name']}: {info}")
                        else:
                            st.error(f"❌ Voice send failed: {info} — queued to Outbox.")
                            add_to_outbox(partner_row["Contact"], translated, preferred_lang, msg_type="voice")


# ---------------------------
# ---------------------------
# Community Feedback
# ---------------------------
elif choice == "Community Feedback":
    st.subheader("Community Feedback")

    # Submit feedback
    with st.expander("✍️ Submit Feedback"):
        fname = st.text_input("Your Name")
        fmsg = st.text_area("Your Feedback")
        flang = st.selectbox(
            "Language",
            language_options,
            index=language_options.index(selected_language)
            if selected_language in language_options else 0
        )

        if st.button("Submit Feedback"):
            if not fname or not fmsg:
                st.warning("⚠️ Please enter your name and feedback.")
            else:
                new_fb = {
                    "Name": fname,
                    "Message": fmsg,
                    "Language": flang,
                    "Date Submitted": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    # Auto-translate into English for review
                    "Message (EN)": safe_translate(fmsg, "english")
                }
                st.session_state.feedback_df = pd.concat(
                    [st.session_state.feedback_df, pd.DataFrame([new_fb])],
                    ignore_index=True
                )
                save_df_to_file(st.session_state.feedback_df, FEEDBACK_FILE)

                conf = safe_translate("Thank you for your feedback!", flang)
                st.success(conf)

    # View feedback
    st.markdown("#### Feedback Received")
    if not st.session_state.feedback_df.empty:
        st.dataframe(
            st.session_state.feedback_df.sort_values("Date Submitted", ascending=False)
        )

        st.markdown("#### Feedback Analytics (by language)")
        st.bar_chart(st.session_state.feedback_df["Language"].value_counts())

        # --- Respond to feedback ---
        st.markdown("### 📩 Respond to Feedback")
        fb_names = st.session_state.feedback_df["Name"].tolist()
        selected_fb = st.selectbox("Select Feedback to Respond To", fb_names)

        if selected_fb:
            fb_row = st.session_state.feedback_df[
                st.session_state.feedback_df["Name"] == selected_fb
            ].iloc[0]

            st.write(f"**Message:** {fb_row['Message']} ({fb_row['Language']})")
            st.write(f"**Translated (EN):** {fb_row['Message (EN)']}")

            reply_text = st.text_area("Your Reply")
            reply_type = st.radio("Reply Type", ["sms", "voice"], horizontal=True)

            if st.button("Send Reply"):
                if not reply_text:
                    st.warning("⚠️ Please enter a reply message.")
                else:
                    reply_translated = safe_translate(reply_text, fb_row["Language"])

                    if reply_type == "sms":
                        ok, info = (
                            safe_send_sms(fb_row["Contact"], reply_translated)
                            if twilio_configured() and TwilioClient else (False, "Twilio not configured")
                        )
                        if ok:
                            st.success(f"✅ SMS sent to {fb_row['Name']}: {info}")
                        else:
                            st.error(f"❌ Send failed: {info} — queued to Outbox.")
                            add_to_outbox(fb_row["Contact"], reply_translated, fb_row["Language"], msg_type="sms")
                    else:
                        ok, info = (
                            safe_make_call(fb_row["Contact"], reply_translated)
                            if twilio_configured() and TwilioClient else (False, "Twilio not configured")
                        )
                        if ok:
                            st.success(f"📞 Voice call initiated for {fb_row['Name']}: {info}")
                        else:
                            st.error(f"❌ Voice send failed: {info} — queued to Outbox.")
                            add_to_outbox(fb_row["Contact"], reply_translated, fb_row["Language"], msg_type="voice")
    else:
        st.info("No feedback yet.")
# ---------------------------
# Community Feedback
# ---------------------------
elif choice == "Community Feedback":
    st.subheader("Community Feedback")

    # Submit feedback
    with st.expander("✍️ Submit Feedback"):
        fname = st.text_input("Your Name")
        fmsg = st.text_area("Your Feedback")
        flang = st.selectbox(
            "Language",
            language_options,
            index=language_options.index(selected_language)
            if selected_language in language_options else 0
        )

        if st.button("Submit Feedback"):
            if not fname or not fmsg:
                st.warning("⚠️ Please enter your name and feedback.")
            else:
                new_fb = {
                    "Name": fname,
                    "Message": fmsg,
                    "Language": flang,
                    "Date Submitted": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    # Auto-translate into English for review
                    "Message (EN)": safe_translate(fmsg, "english")
                }
                st.session_state.feedback_df = pd.concat(
                    [st.session_state.feedback_df, pd.DataFrame([new_fb])],
                    ignore_index=True
                )
                save_df_to_file(st.session_state.feedback_df, FEEDBACK_FILE)

                conf = safe_translate("Thank you for your feedback!", flang)
                st.success(conf)

    # View feedback
    st.markdown("#### Feedback Received")
    if not st.session_state.feedback_df.empty:
        st.dataframe(
            st.session_state.feedback_df.sort_values("Date Submitted", ascending=False)
        )

        st.markdown("#### Feedback Analytics (by language)")
        st.bar_chart(st.session_state.feedback_df["Language"].value_counts())

        # --- Respond to feedback ---
        st.markdown("### 📩 Respond to Feedback")
        fb_names = st.session_state.feedback_df["Name"].tolist()
        selected_fb = st.selectbox("Select Feedback to Respond To", fb_names)

        if selected_fb:
            fb_row = st.session_state.feedback_df[
                st.session_state.feedback_df["Name"] == selected_fb
            ].iloc[0]

            st.write(f"**Message:** {fb_row['Message']} ({fb_row['Language']})")
            st.write(f"**Translated (EN):** {fb_row['Message (EN)']}")

            reply_text = st.text_area("Your Reply")
            reply_type = st.radio("Reply Type", ["sms", "voice"], horizontal=True)

            if st.button("Send Reply"):
                if not reply_text:
                    st.warning("⚠️ Please enter a reply message.")
                else:
                    reply_translated = safe_translate(reply_text, fb_row["Language"])

                    if reply_type == "sms":
                        ok, info = (
                            safe_send_sms(fb_row["Contact"], reply_translated)
                            if twilio_configured() and TwilioClient else (False, "Twilio not configured")
                        )
                        if ok:
                            st.success(f"✅ SMS sent to {fb_row['Name']}: {info}")
                        else:
                            st.error(f"❌ Send failed: {info} — queued to Outbox.")
                            add_to_outbox(fb_row["Contact"], reply_translated, fb_row["Language"], msg_type="sms")
                    else:
                        ok, info = (
                            safe_make_call(fb_row["Contact"], reply_translated)
                            if twilio_configured() and TwilioClient else (False, "Twilio not configured")
                        )
                        if ok:
                            st.success(f"📞 Voice call initiated for {fb_row['Name']}: {info}")
                        else:
                            st.error(f"❌ Voice send failed: {info} — queued to Outbox.")
                            add_to_outbox(fb_row["Contact"], reply_translated, fb_row["Language"], msg_type="voice")
    else:
        st.info("No feedback yet.")

# ---------------------------
# Notifications & Reminders
# ---------------------------
elif choice == "Notifications & Reminders":
    st.subheader("Staff Notifications & Reminders")
    with st.expander("Add New Reminder"):
        task = st.text_input("Task Description")
        due_date = st.date_input("Due Date", datetime.date.today())
        assigned_to = st.text_input("Assigned To")
        if st.button("Add Reminder"):
            if not task or not assigned_to:
                st.warning("Please enter task and assignee.")
            else:
                new_rem = {
                    "Task": task,
                    "Due Date": due_date.strftime("%Y-%m-%d"),
                    "Assigned To": assigned_to,
                    "Status": "Pending"
                }
                st.session_state.reminders_df = pd.concat([st.session_state.reminders_df, pd.DataFrame([new_rem])], ignore_index=True)
                save_df_to_file(st.session_state.reminders_df, REMINDERS_FILE)
                st.success(f"Reminder for '{task}' added.")
    st.markdown("#### Upcoming Reminders")
    if not st.session_state.reminders_df.empty:
        st.dataframe(st.session_state.reminders_df)
        pending_tasks = st.session_state.reminders_df[st.session_state.reminders_df["Status"] == "Pending"]["Task"].tolist()
        if pending_tasks:
            selected_task = st.selectbox("Mark completed", pending_tasks)
            if st.button("Mark Completed"):
                st.session_state.reminders_df.loc[st.session_state.reminders_df["Task"] == selected_task, "Status"] = "Completed"
                save_df_to_file(st.session_state.reminders_df, REMINDERS_FILE)
                st.success(f"Task '{selected_task}' marked completed.")
    else:
        st.info("No reminders yet.")

# ---------------------------
# Campaign Dashboard
# ---------------------------
elif choice == "Campaign Dashboard":
    st.subheader("📊 Campaign Dashboard")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("### Messages Sent")
        if not st.session_state.message_logs.empty:
            st.metric("Total Messages Sent", len(st.session_state.message_logs))
            st.bar_chart(st.session_state.message_logs["Language"].value_counts())
        else:
            st.info("No messages sent yet.")
    with col2:
        st.markdown("### Outreach Partners")
        if not st.session_state.partners_df.empty:
            st.metric("Total Partners", len(st.session_state.partners_df))
            st.bar_chart(st.session_state.partners_df["Role"].value_counts())
        else:
            st.info("No partners added yet.")
    st.markdown("### Community Feedback")
    if not st.session_state.feedback_df.empty:
        st.metric("Total Feedback Received", len(st.session_state.feedback_df))
        st.bar_chart(st.session_state.feedback_df["Language"].value_counts())
    else:
        st.info("No feedback yet.")
    st.markdown("### Reminders")
    if not st.session_state.reminders_df.empty:
        pending = len(st.session_state.reminders_df[st.session_state.reminders_df["Status"] == "Pending"])
        completed = len(st.session_state.reminders_df[st.session_state.reminders_df["Status"] == "Completed"])
        st.metric("Pending Reminders", pending)
        st.metric("Completed Reminders", completed)
        st.dataframe(st.session_state.reminders_df)
    else:
        st.info("No reminders yet.")

# ---------------------------
# Outbox (queued messages)
# ---------------------------
elif choice == "Outbox":
    st.subheader("📦 Outbox — queued or failed messages")
    st.markdown(
        "Messages that failed to send (Twilio errors or offline) appear here. "
        "You can resend all, retry failed, or resend individually."
    )

    if not st.session_state.outbox_df.empty:
        # --- Summary Metrics ---
        queued_count = (st.session_state.outbox_df["Status"] == "Queued").sum()
        failed_count = (st.session_state.outbox_df["Status"] == "Failed").sum()

        col1, col2 = st.columns(2)
        col1.metric("📨 Queued Messages", queued_count)
        col2.metric("❌ Failed Messages", failed_count)

        # Display full Outbox
        st.dataframe(st.session_state.outbox_df)

        # --- Individual Resend per Row ---
        st.markdown("### 🔄 Resend Individual Messages")
        for idx, row in st.session_state.outbox_df.iterrows():
            with st.expander(f"Message {idx+1} — {row['Recipient']} ({row['Status']})"):
                st.write(f"**Type:** {row['Type']}")
                st.write(f"**Language:** {row['Language']}")
                st.write(f"**Message:** {row['Message']}")
                if st.button(f"Resend Message {idx+1}", key=f"resend_{idx}"):
                    ok, info = (
                        safe_send_sms(row["Recipient"], row["Message"])
                        if row["Type"] == "sms"
                        else safe_make_call(row["Recipient"], row["Message"])
                    )

                    if ok:
                        st.success(f"✅ Message {idx+1} resent successfully.")

                        # Log success
                        log_row = {
                            "Recipient": row["Recipient"],
                            "Message": row["Message"],
                            "Language": row["Language"],
                            "Date Sent": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                            "Type": row["Type"],
                            "Status": "Sent"
                        }
                        st.session_state.message_logs = pd.concat(
                            [st.session_state.message_logs, pd.DataFrame([log_row])],
                            ignore_index=True
                        )

                        # Remove from Outbox
                        st.session_state.outbox_df.drop(idx, inplace=True)
                        st.session_state.outbox_df.reset_index(drop=True, inplace=True)

                        save_df_to_file(st.session_state.outbox_df, OUTBOX_FILE)
                        save_df_to_file(st.session_state.message_logs, MESSAGE_LOG_FILE)
                    else:
                        st.error(f"❌ Resend failed: {info}")
                        st.session_state.outbox_df.at[idx, "Status"] = "Failed"
                        save_df_to_file(st.session_state.outbox_df, OUTBOX_FILE)

    else:
        st.info("Outbox is empty.")

    # --- Process ALL Outbox ---
    if st.button("Process Outbox (attempt send)"):
        with st.spinner("Processing all queued messages..."):
            try:
                results = process_outbox()  # handles all items
                if not results:
                    st.info("No messages processed.")
                else:
                    sent_indices = []
                    for idx, ok, info in results:
                        if ok:
                            st.success(f"✅ Outbox item {idx} sent successfully.")
                            if isinstance(info, dict):
                                st.session_state.message_logs = pd.concat(
                                    [st.session_state.message_logs, pd.DataFrame([info])],
                                    ignore_index=True
                                )
                            sent_indices.append(idx)
                        else:
                            st.error(f"❌ Outbox item {idx} NOT sent: {info}")
                            st.session_state.outbox_df.at[idx, "Status"] = "Failed"

                    if sent_indices:
                        st.session_state.outbox_df.drop(sent_indices, inplace=True)
                        st.session_state.outbox_df.reset_index(drop=True, inplace=True)
                        st.info(f"Removed {len(sent_indices)} sent item(s) from Outbox.")

                    save_df_to_file(st.session_state.outbox_df, OUTBOX_FILE)
                    save_df_to_file(st.session_state.message_logs, MESSAGE_LOG_FILE)

            except Exception:
                st.error("⚠️ Error while processing outbox.")
                st.text(traceback.format_exc())

    # --- Retry ONLY Failed Messages ---
    if st.button("Retry Failed Only"):
        if failed_count == 0:
            st.info("No failed messages to retry.")
        else:
            with st.spinner("Retrying failed messages..."):
                try:
                    failed_items = st.session_state.outbox_df[
                        st.session_state.outbox_df["Status"] == "Failed"
                    ].copy()

                    sent_indices = []
                    for idx, row in failed_items.iterrows():
                        ok, info = safe_send_sms(row["Recipient"], row["Message"]) \
                            if row["Type"] == "sms" else safe_make_call(row["Recipient"], row["Message"])

                        if ok:
                            st.success(f"✅ Failed item {idx} resent successfully.")
                            log_row = {
                                "Recipient": row["Recipient"],
                                "Message": row["Message"],
                                "Language": row["Language"],
                                "Date Sent": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                                "Type": row["Type"],
                                "Status": "Sent"
                            }
                            st.session_state.message_logs = pd.concat(
                                [st.session_state.message_logs, pd.DataFrame([log_row])],
                                ignore_index=True
                            )
                            sent_indices.append(idx)
                        else:
                            st.error(f"❌ Retry for item {idx} failed again: {info}")

                    if sent_indices:
                        st.session_state.outbox_df.drop(sent_indices, inplace=True)
                        st.session_state.outbox_df.reset_index(drop=True, inplace=True)
                        st.info(f"Removed {len(sent_indices)} item(s) after successful retry.")

                    save_df_to_file(st.session_state.outbox_df, OUTBOX_FILE)
                    save_df_to_file(st.session_state.message_logs, MESSAGE_LOG_FILE)

                except Exception:
                    st.error("⚠️ Error while retrying failed messages.")
                    st.text(traceback.format_exc())

# ---------------------------
# Settings
# ---------------------------
elif choice == "Settings":
    st.subheader("Settings & Credentials")
    st.markdown("**Twilio:** optional — configure in Streamlit Secrets or environment variables.")
    tw_conf = twilio_configured()
    st.write(f"Twilio configured: {tw_conf}")
    st.markdown("**OpenAI:** optional — configure in Streamlit Secrets or environment variables.")
    st.write(f"OpenAI library installed: {openai is not None}, configured: {openai_configured()}")
    st.markdown("**Local cache path**: `./data`")
    if st.button("Save all data to disk now"):
        persist_all()
        st.success("All data saved.")

# Persist state on every run
persist_all()
