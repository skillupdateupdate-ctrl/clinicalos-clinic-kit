from pathlib import Path
from tempfile import TemporaryDirectory
import io, json, csv, zipfile
import streamlit as st
import pandas as pd
import plotly.express as px
from core import (
    tool_website_factory as factory,
    confidence_data_extractor as data,
    ugc_matchmaker_studio as ugc,
    voice_and_automation_architect as voice,
    funnel_unit_economics as economics,
)

st.set_page_config(page_title="Micro Tools · Studio", page_icon="◈", layout="wide")
st.sidebar.title("◈ Micro Tools")
st.sidebar.caption("STUDIO   /   01")
state = st.session_state


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, indent=2, default=str)


def download(name, content):
    st.download_button("Download " + name, content, file_name=name)


def amount(label, value, lo=0):
    return st.number_input(label, min_value=lo, value=value, max_value=10**10)


def factory_ui():
    build, market = st.tabs(["Site builder", "Market planner"])
    with build:
        base = st.text_input("Canonical HTTPS root", factory.BASE)
        langs = st.multiselect(
            "Languages", factory.LANG, list(factory.LANG), format_func=factory.LANG.get
        )
        chosen = st.multiselect(
            "Tools",
            factory.TOOLS,
            list(factory.TOOLS),
            format_func=lambda k: factory.LABELS["en"][factory.TOOLS[k][0]],
        )
        if chosen and langs:
            a, b = st.columns([1, 2])
            with a:
                st.metric("Localized utilities", len(langs) * len(chosen))
                key = st.selectbox("Preview tool", chosen)
                lang = st.selectbox(
                    "Preview language", langs, format_func=factory.LANG.get
                )
            with TemporaryDirectory() as tmp:
                root = Path(tmp) / "docs"
                factory.generate_static_tool_site(root, base, langs, chosen)
                buf = io.BytesIO()
                with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                    for file in root.rglob("*"):
                        if file.is_file():
                            z.write(file, file.relative_to(tmp))
                with a:
                    download("docs.zip", buf.getvalue())
                with b:
                    preview = (
                        root
                        / "tools"
                        / (key + ("" if lang == "en" else "-" + lang) + ".html")
                    ).read_text(encoding="utf8")
                    preview = (
                        preview.split("<header>")[0] + preview.split("</header>")[1]
                    )
                    st.iframe(preview, height=620)
        else:
            st.info("Choose a language and a tool.")
    with market:
        with st.form("keyword"):
            k = st.text_input("Keyword")
            target = st.text_input("Country", "India")
            vol = amount("Monthly search volume", 1000)
            diff = st.slider("Difficulty", 0, 100, 25)
            tier = st.selectbox("CPC tier", ["Low", "Medium", "High"])
            domain = st.text_input("Domain")
            repo = st.text_input("Repository")
            cross = st.checkbox("Planned PBN cross-link")
            redirect = st.checkbox("Planned domain forwarding / 301")
            add = st.form_submit_button("Audit and add")
        rows = state.setdefault("portfolio", [])
        st.caption(
            "Heuristic per country using supplied demand, difficulty and CPC tier. Each entry represents one independent site."
        )
        if add:
            row = dict(
                keyword=k,
                country=target,
                volume=vol,
                difficulty=diff,
                cpc=tier,
                score=factory.opportunity(vol, diff, tier, target),
                domain=domain,
                repo=repo,
                crosslink=cross,
                redirect=redirect,
            )
            issues = factory.audit(rows + [row])
            if issues or not k.strip():
                st.error(", ".join(issues) or "Enter keyword")
            else:
                rows.append(row)
        if rows:
            st.dataframe(sorted(rows, key=lambda r: -r["score"]))
            download("portfolio.csv", data.export_csv(rows))
            if st.button("Remove last site"):
                rows.pop()
                st.rerun()


def extractor():
    st.caption(
        "Use date (YYYY-MM-DD), name and amount. Accepts CSV, JSON, JSON lines, date name amount, or key=value lines. Only these three fields are exported with audit metadata."
    )
    f = st.file_uploader("UTF-8 records", type=["csv", "json", "txt", "jsonl"])
    raw = (
        st.text_area(
            "Paste records",
            "date,name,amount\n2026-12-01,Anu,450\n2026-12-02,Ravi,unknown",
        )
        if f is None
        else f.getvalue().decode("utf-8-sig")
    )
    a, b = st.columns(2)
    with a:
        low = amount("Minimum", -1000000, -(10**10))
    with b:
        high = amount("Maximum", 1000000, -(10**10))
    if len(raw) > 2000000:
        raise ValueError("Split records into batches under 2 million characters")
    clean, queue = data.process(raw, low, high)
    st.subheader(f"Re-verification queue · {len(queue)}")
    if queue:
        st.caption(
            "Edit the three fields. Only valid corrections explicitly approved below enter the export."
        )
        edits = st.data_editor(
            [dict(r, approve=False) for r in queue],
            disabled=["source", "confidence", "issues", "row"],
        )
        for r in edits:
            if r["approve"]:
                revised = data.assess(
                    {k: r[k] for k in ("date", "name", "amount")}, low, high
                )
                if revised["confidence"] >= 0.75:
                    clean.append(dict(revised, row=r["row"]))
                else:
                    st.warning(f"Row {r['row']} still fails validation.")
        download("audit.csv", data.export_csv(edits))
    st.subheader(f"Verified rows · {len(clean)}")
    if clean:
        clean.sort(key=lambda r: r["row"])
        st.dataframe(clean)
        download("clean.csv", data.export_csv(clean))
        download("clean.json", dump(clean))
    with st.expander("50% advance proposal"):
        proposal = data.proposal(
            st.text_input("Client", "Data operations team"),
            amount("Project fee ₹", 50000, 1),
        )
        st.text(proposal)
        download("proposal.txt", proposal)


def creator():
    a, b = st.columns(2)
    with a:
        brand = st.text_input("Brand", "Studio North")
        lead = st.text_input("Facebook Ads Library URL")
        handle = st.text_input("Instagram creator", "@creatorstudio")
        price = amount("Creator quote ₹", 10000, 1)
        pct = st.slider("Advance %", 30, 50, 40)
        row = ugc.deal(brand, handle, price, pct)
        st.metric("Client price incl. 20% markup", f"₹{row['total']:,}")
        st.text(f"Deposit ₹{row['advance']} · Balance ₹{row['balance']}")
        rows = state.setdefault("leads", [])
        if st.button("Track lead"):
            rows.append(dict(row, source=lead, status="New", notes=""))
    with b:
        product = st.text_input("Product", "Travel organiser")
        benefit = st.text_input("Benefit", "Keeping cables sorted")
        evidence = st.text_input("Approved proof and source")
        action = st.text_input("Call to action", "See the colour range")
        followers = amount("Brand followers", 25000)
        brief = ugc.campaign(brand, product, benefit, evidence, action, followers)
        st.text(brief)
        download("campaign.txt", brief)
    if rows:
        st.subheader("Lead tracker")
        edited = st.data_editor(
            pd.DataFrame(rows),
            disabled=list(row),
            column_config={
                "status": st.column_config.SelectboxColumn(
                    options=["New", "Contacted", "Negotiating", "Won", "Lost"]
                )
            },
        )
        if st.button("Save changes"):
            state.leads = edited.to_dict("records")
            st.rerun()
        download("leads.csv", data.export_csv(edited.to_dict("records")))


def agent():
    a, b = st.columns(2)
    with a:
        business = st.text_input("Business", "Front desk")
        sector = st.selectbox("Sector", voice.SECTORS)
        lang = st.radio("Language", ["te", "en"], horizontal=True)
        level = st.slider("Strictness", 1, 5, 3)
        facts = st.text_area("Approved facts", "Staff confirm all bookings.")
        rules = st.text_area("Rules", "Do not promise availability or prices.")
        capture = st.radio("Callback preference", ["Pick-One", "Free-Text"])
        disclosure = st.toggle("AI disclosure", True)
        if not disclosure:
            st.warning("Check disclosure requirements before deployment.")
        setup = st.slider("Setup ₹", 15000, 50000, 25000, 1000)
        monthly = amount("Monthly retainer ₹", 5000)
        config = voice.config(
            business,
            sector,
            lang,
            level,
            facts,
            rules,
            capture,
            disclosure,
            setup,
            monthly,
        )
    with b:
        st.text(config["script"])
        download("voice.json", dump(config))
        st.json(config)
    st.subheader("Local AI workspace")
    for item in voice.CHECKLIST:
        st.checkbox(item)


def funnel():
    a, b = st.columns([1, 2])
    with a:
        price = amount("Product price ₹", 1000, 1)
        budget = amount("Daily ad budget ₹", 300)
        cpp = amount("Cost per purchase ₹", 300, 1)
        cost = amount("Variable cost per order ₹", 0)
        mode = st.radio("GST basis", ["Ad spend", "Inclusive sales"])
        gst = st.slider("GST %", 0, 100, 18)
        fee = st.slider("Gateway %", 0, 100, 5)
    with b:
        daily = [
            dict(
                day=i,
                **economics.funnel(price, budget, cpp, gst, fee, cost, mode, days=i),
            )
            for i in range(1, 8)
        ]
        end = daily[-1]
        st.metric("Expected 7-day net profit", f"₹{end['profit']:,}")
        st.metric(
            "Break-even ROAS",
            (
                end["break_even_roas"]
                if end["break_even_roas"] is not None
                else "Unreachable"
            ),
        )
        st.plotly_chart(
            px.line(
                pd.DataFrame(daily).astype(float),
                x="day",
                y=["sales", "profit", "ads"],
                markers=True,
                labels={"value": "Cumulative ₹"},
            )
        )
        st.dataframe(daily)
        download("funnel.csv", data.export_csv(daily))
    st.caption(
        "Expected orders can be fractional. Gateway charged on gross receipts. GST applies to the selected basis only. Excludes credits and fixed overhead."
    )
    st.subheader("B2B screening")
    answers = [st.checkbox(q) for q in economics.QUESTIONS]
    st.json(
        economics.screen(
            answers,
            amount("Available cash ₹", 50000),
            amount("Monthly obligations ₹", 30000),
            st.slider("Buffer months", 1, 12, 3),
        )
    )


pages = {
    "Site factory": factory_ui,
    "Data verification": extractor,
    "Creator campaigns": creator,
    "Voice workflows": agent,
    "Funnel economics": funnel,
}
page = st.sidebar.radio("Workspace", list(pages))
st.sidebar.caption(
    "Session-only storage. Export before closing. Use synthetic or de-identified records."
)
st.title(page)
try:
    pages[page]()
except (ValueError, csv.Error, OverflowError) as exc:
    st.text(str(exc))
