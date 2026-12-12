"""Small, offline presentation helpers. Render text as data, never as markup."""

from base64 import b64encode
from html import escape

import streamlit as st


def clean(value):
    return escape(str(value))


def header(lab=False, status="Demo"):
    title = "HemoScan" if lab else "Clinical"
    suffix = "Quantum" if lab else "OS"
    sub = (
        "Peripheral blood smear  /  Morphometry" if lab else "Clinic Kit  /  Front desk"
    )
    art = (
        """<defs><radialGradient id="red" r="60%"><stop stop-color="#701d4b"/><stop offset=".4" stop-color="#df456a"/><stop offset=".7" stop-color="#ffa7aa"/><stop offset="1" stop-color="#922e64"/></radialGradient></defs>
    <g fill="url(#red)"><ellipse cx="222" cy="78" rx="64" ry="48" transform="rotate(-26 222 78)"/><ellipse cx="100" cy="34" rx="32" ry="20" transform="rotate(34 100 34)"/><ellipse cx="324" cy="118" rx="36" ry="27" transform="rotate(25 324 118)"/></g>"""
        if lab
        else """
    <path d="M0 83H78L91 60L108 103L127 14L149 136L167 69L178 83H220L236 55L248 83H350" fill="none" stroke="#6cf2d1" stroke-width="3.5" stroke-linejoin="round"/>
    <circle cx="248" cy="83" r="15" fill="#59e7d3" opacity=".2"/><circle cx="248" cy="83" r="6" fill="#b0ffed"/>"""
    )
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 350 152">'
        + art
        + "</svg>"
    )
    uri = b64encode(svg.encode()).decode()
    st.html(
        """<style>
    .block-container{max-width:1110px!important;padding:3.3rem 1.2rem 5rem!important}
    header[data-testid=stHeader]{background:transparent;height:2.6rem}
    .mast{display:flex;align-items:center;justify-content:space-between;color:white;background:
    url(data:image/svg+xml;base64,ART) right center/auto 100% no-repeat,
    radial-gradient(ellipse at 86% 110%,#245478,transparent 53%),linear-gradient(110deg,#0e203b,#183454);
    padding:25px 30px;border-radius:20px;box-shadow:0 6px 18px #142e4a12}
    .mast b{font:700 34px/1.35 system-ui;letter-spacing:-1.6px}.mast b span{color:#7ce8d6}
    .mast small{font:500 14px/1.6 system-ui;color:#cedeed}.mode{display:block;font:700 11px system-ui;letter-spacing:1.4px;color:#8ff0dd;text-transform:uppercase}
    .stTabs [role=tablist]{gap:5px;padding:5px;background:#e5ecf4;border-radius:14px;height:auto}
    .stTabs [role=tab]{flex:1;min-height:44px;border-radius:10px;justify-content:center;color:#445976;padding:0 8px}
    .stTabs [role=tab] p{font-size:16px;font-weight:600}
    .stTabs [role=tab][aria-selected=true]{background:white;color:#075b62;box-shadow:0 2px 5px #10346718}
    .stTabs [data-baseweb=tab-highlight],.stTabs [data-baseweb=tab-border]{display:none}
    .stTabs [role=tabpanel]{padding-top:1.1rem}
    [data-testid=stForm],div[data-testid=stVerticalBlockBorderWrapper][style*="border: 1px"],[data-testid=stExpander] details{background:white;border-color:#dce5ee!important;border-radius:16px!important}
    [data-testid=stWidgetLabel] p{font-weight:600;color:#243e5c}
    [data-testid=stCaptionContainer] p{font-size:14px;color:#50637b}
    .stButton button,.stDownloadButton button,.stFormSubmitButton button{min-height:46px;border-radius:11px;font-weight:600}
    .stButton button p,.stDownloadButton button p,.stFormSubmitButton button p{font-weight:600}
    div[data-baseweb=input],div[data-baseweb=select]>div{border:1px solid #d3dfeb;background:#f6f9fc;min-height:44px;border-radius:10px}
    .st-key-urgent button,.st-key-urgent_te button{color:#aa303e;background:#fff4f3;border-color:#f1c9ca}
    .tiles{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}
    .tile,.plate{border:1px solid #dae4ef;border-radius:16px;padding:18px;background:white;box-shadow:0 3px 8px #182f5205}
    .tile{position:relative;overflow:hidden}
    .tile span{display:block;min-height:42px}.tile span,.subtle{font:500 14px/1.5 system-ui;color:#526982}
    .tile strong{display:block;font:700 26px/1.5 system-ui;letter-spacing:-.8px;color:#112d4a}
    .tile i{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:7px}
    .plate h3{font:700 18px system-ui;letter-spacing:-.5px;padding:0 0 8px}
    .labelrow{display:flex;align-items:center;justify-content:space-between;gap:8px;font:600 15px/1.5 system-ui;color:#1c3554}
    .track{height:9px;background:#e7edf5;border-radius:10px;margin:8px 0 16px;overflow:hidden}
    .track:last-child{margin-bottom:2px}.track div{height:100%;border-radius:9px}
    .notice{padding:13px 16px;background:#e2f3f1;color:#135952;border-radius:12px;font-size:15px;line-height:1.55}
    .caution{background:#fff0e9;color:#90391d}
    .eyebrow{font:700 12px/1.6 system-ui;letter-spacing:1.3px;text-transform:uppercase;color:#08736b}
    .headline{font:700 26px/1.3 system-ui;letter-spacing:-.9px;margin:3px 0 4px;color:#132e4c}
    .st-key-results{container-type:inline-size}@container(max-width:625px){.tiles{grid-template-columns:repeat(2,minmax(0,1fr))}}
    @media(max-width:700px){.tiles{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}.tile{padding:12px}.tile span{min-height:21px}
    .tile strong{font-size:22px}.tile span{font-size:13px}.block-container{padding:3rem .85rem 4rem!important}
    .mast{padding:18px;background-size:30% auto,cover,cover}.mast b{font-size:24px;letter-spacing:-1px}.mast small{font-size:12px}
    .stTabs [role=tab] p{font-size:14px}.stTabs [role=tab]{padding:0 3px}.headline{font-size:23px}}
    @media(max-width:390px){.mast{background-position:103% center,center,center;background-size:27% auto,cover,cover}.mast small{font-size:11px}}
    .st-key-contact,.st-key-shortcuts,.st-key-controls,.st-key-results{border:1px solid #d9e4ef!important;background:#fff!important;border-radius:17px!important;padding:20px!important;box-shadow:0 4px 14px #19344a05}
    .st-key-contact h4,.st-key-shortcuts h4,.st-key-results h4{padding:0!important}
    .st-key-contact [data-testid=stForm]{padding:0!important}
    .st-key-shortcuts [data-testid=stHorizontalBlock]{flex-wrap:nowrap!important;gap:8px}
    .st-key-shortcuts [data-testid=stColumn]{min-width:0!important;width:48%!important}
    .st-key-shortcuts button{padding:6px!important}
    .plate h3{padding:0 0 14px!important}
    [data-testid=stCaptionContainer] p{color:#47607b!important}
    .tile strong{overflow-wrap:anywhere}
    @media(max-width:550px){.st-key-contact,.st-key-shortcuts,.st-key-controls,.st-key-results{padding:14px!important}.st-key-shortcuts button p{font-size:14px}.st-key-shortcuts button{font-size:14px}.mast{background-size:26% auto,cover,cover}}
    @media(max-width:340px){.mast{background-size:0,cover,cover}}
    @media(pointer:coarse){input,textarea{font-size:17px!important}.stTabs [role=tab]{min-width:0!important;padding:5px!important}.stTabs [role=tab] p{white-space:normal!important}}
    @media(max-width:550px){.stTabs [role=tab] p{font-size:13px!important}.stTabs [role=tablist]{gap:2px!important}}
    @media(pointer:coarse) and (min-width:800px){.stTabs [role=tab] p,[data-testid=stWidgetLabel] p,button p,.subtle,.notice,.tile span{font-size:19px!important}.stButton button{min-height:58px}}
    .stTabs [role=tablist]{overflow-x:auto;scrollbar-width:thin}
    .stTabs [role=tab]{flex:1 0 auto;white-space:nowrap}
    @media(max-width:760px){.stTabs [role=tablist]{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));height:auto!important}.stTabs [role=tab]{width:100%;height:auto;min-height:46px}.stTabs [role=tab] p{white-space:normal!important}}
    </style>""".replace("ART", uri)
    )
    st.html(
        f'<div class="mast"><div><div class="mode">● &nbsp;{clean(status)} &nbsp; / &nbsp; v3.0</div><b>{title}<span>{suffix}</span></b><br><small>{sub}</small></div></div>'
    )


def heading(kicker, title, sub=""):
    st.html(
        f'<div><div class="eyebrow">{clean(kicker)}</div><div class="headline">{clean(title)}</div><div class="subtle">{clean(sub)}</div></div>'
    )


def tiles(*pairs):
    colors = ("#127872", "#426cce", "#ba5a13", "#8056b3")
    st.html(
        '<div class="tiles">'
        + "".join(
            f'<div class="tile"><span><i style="background:{color}"></i>{clean(name)}</span><strong>{clean(value)}</strong></div>'
            for (name, value), color in zip(pairs, colors)
        )
        + "</div>"
    )


def bars(title, rows):
    html = f'<div class="plate"><h3>{clean(title)}</h3>'
    for label, value, ratio, color in rows:
        html += f'<div class="labelrow"><span>{clean(label)}</span><span>{clean(value)}</span></div><div class="track"><div style="width:{max(0, min(1, ratio)) * 100:.2f}%;background:{color}"></div></div>'
    st.html(html + "</div>")


def notice(msg, caution=False):
    st.html(f'<div class="notice {"caution" if caution else ""}">{clean(msg)}</div>')
