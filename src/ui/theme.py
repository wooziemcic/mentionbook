from __future__ import annotations

from textwrap import dedent

import streamlit as st


ACCENT = "#7EF3C5"
BG = "#05080D"
PANEL = "#0B1118"
PANEL_2 = "#101923"
BORDER = "#243242"
TEXT = "#F4F8FB"
MUTED = "#A9B7C6"
GREEN = "#54D987"
RED = "#FF5E6C"
AMBER = "#F2C14E"


def apply_theme() -> None:
    render_html(
        f"""
        <style>
        :root {{
          --mb-bg: {BG};
          --mb-panel: {PANEL};
          --mb-panel-2: {PANEL_2};
          --mb-border: {BORDER};
          --mb-text: {TEXT};
          --mb-muted: {MUTED};
          --mb-accent: {ACCENT};
          --mb-green: {GREEN};
          --mb-red: {RED};
          --mb-amber: {AMBER};
        }}

        #MainMenu, footer, header, [data-testid="stHeader"],
        [data-testid="stSidebar"], [data-testid="collapsedControl"] {{
          visibility: hidden;
          display: none;
        }}

        .stApp {{
          background: radial-gradient(circle at top left, #0B151C 0, var(--mb-bg) 360px);
          color: var(--mb-text);
        }}

        .block-container {{
          max-width: 1360px;
          padding-top: 1.4rem;
          padding-bottom: 3rem;
        }}

        h1, h2, h3, h4, p, label, span, div {{
          font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
          letter-spacing: 0;
        }}

        h1 {{
          color: var(--mb-text);
          font-size: clamp(2.4rem, 4.8vw, 5.6rem);
          line-height: 0.92;
          font-weight: 850;
          margin-bottom: 0.65rem;
        }}

        h2 {{
          color: var(--mb-text);
          font-size: 1.45rem;
          font-weight: 760;
          margin-top: 1.8rem;
        }}

        h3 {{
          color: var(--mb-text);
          font-size: 1.05rem;
          font-weight: 740;
          text-transform: uppercase;
        }}

        .stMarkdown, .stCaption, p {{
          color: var(--mb-text);
        }}

        .stCaption, caption, small {{
          color: var(--mb-muted) !important;
        }}

        div[data-testid="stToolbar"] {{ display: none; }}

        .stButton > button {{
          background: transparent;
          color: var(--mb-accent);
          border: 1px solid rgba(126, 243, 197, 0.52);
          border-radius: 999px;
          padding: 0.48rem 0.9rem;
          font-weight: 780;
          letter-spacing: 0.04em;
          text-transform: uppercase;
          font-size: 0.76rem;
          transition: 120ms ease;
        }}

        .stButton > button:hover {{
          border-color: var(--mb-accent);
          background: rgba(126, 243, 197, 0.12);
          color: var(--mb-text);
        }}

        .stButton > button:disabled {{
          color: #687584;
          border-color: #26313C;
          background: #0B1016;
        }}

        .stTextInput input, .stSelectbox [data-baseweb="select"] > div {{
          background: #090E14 !important;
          border: 1px solid var(--mb-border) !important;
          color: var(--mb-text) !important;
          border-radius: 6px !important;
        }}

        div[data-testid="stDataFrame"] {{
          border: 1px solid var(--mb-border);
          border-radius: 8px;
          overflow: hidden;
          background: var(--mb-panel);
        }}

        .stTabs [data-baseweb="tab-list"] {{
          gap: 0.4rem;
          border-bottom: 1px solid var(--mb-border);
        }}

        .stTabs [data-baseweb="tab"] {{
          color: var(--mb-muted);
          border-radius: 0;
          font-weight: 800;
          letter-spacing: 0.04em;
        }}

        .stTabs [aria-selected="true"] {{
          color: var(--mb-accent);
          border-bottom: 2px solid var(--mb-accent);
        }}

        .mb-shell {{
          border-bottom: 1px solid var(--mb-border);
          padding-bottom: 0.75rem;
          margin-bottom: 1.5rem;
          display: flex;
          align-items: end;
          justify-content: space-between;
          gap: 1rem;
        }}

        .mb-shell-rule {{
          border-bottom: 1px solid var(--mb-border);
          margin: 0.25rem 0 1.5rem;
        }}

        .mb-brand {{
          color: var(--mb-text);
          font-weight: 900;
          letter-spacing: 0.12em;
          font-size: 0.94rem;
        }}

        .mb-context {{
          color: var(--mb-muted);
          font-size: 0.78rem;
          text-transform: uppercase;
          letter-spacing: 0.08em;
        }}

        .mb-breadcrumb {{
          color: var(--mb-muted);
          font-size: 0.86rem;
          font-weight: 650;
          margin-bottom: 0.75rem;
        }}

        .mb-breadcrumb strong {{
          color: var(--mb-text);
        }}

        .mb-eyebrow {{
          color: var(--mb-accent);
          font-weight: 850;
          text-transform: uppercase;
          letter-spacing: 0.12em;
          font-size: 0.72rem;
          margin-bottom: 0.6rem;
        }}

        .mb-copy {{
          color: var(--mb-muted);
          font-size: 1.05rem;
          line-height: 1.58;
          max-width: 780px;
          margin-top: 0.35rem;
        }}

        .mb-strip {{
          display: grid;
          grid-template-columns: repeat(3, minmax(0, 1fr));
          gap: 1px;
          background: var(--mb-border);
          border: 1px solid var(--mb-border);
          border-radius: 8px;
          overflow: hidden;
          margin: 1.2rem 0 1.35rem;
        }}

        .mb-summary-strip {{
          display: grid;
          grid-template-columns: repeat(auto-fit, minmax(130px, 1fr));
          gap: 1px;
          background: var(--mb-border);
          border: 1px solid var(--mb-border);
          border-radius: 8px;
          overflow: hidden;
          margin: 1rem 0 1.35rem;
        }}

        .mb-strip-item {{
          background: #080D13;
          padding: 0.85rem 1rem;
        }}

        .mb-strip-value {{
          color: var(--mb-text);
          font-weight: 850;
          font-size: 1.1rem;
        }}

        .mb-strip-label {{
          color: var(--mb-muted);
          font-size: 0.72rem;
          font-weight: 800;
          text-transform: uppercase;
          letter-spacing: 0.08em;
        }}

        .mb-panel {{
          border: 1px solid var(--mb-border);
          background: linear-gradient(180deg, #0B121A 0, #070B10 100%);
          border-radius: 8px;
          padding: 0.9rem;
        }}

        .mb-section-title {{
          color: var(--mb-text);
          font-size: 1.15rem;
          font-weight: 850;
          letter-spacing: 0.05em;
          text-transform: uppercase;
          margin: 1.6rem 0 0.65rem;
        }}

        .mb-meta {{
          color: var(--mb-muted);
          font-size: 0.82rem;
          font-weight: 650;
        }}

        .mb-mono {{
          font-family: "SFMono-Regular", Consolas, "Liberation Mono", monospace;
        }}

        .mb-up {{ color: var(--mb-green); }}
        .mb-down {{ color: var(--mb-red); }}
        .mb-accent {{ color: var(--mb-accent); }}

        .mb-terminal-row {{
          display: grid;
          grid-template-columns: minmax(0, 1fr) 72px 72px;
          gap: 0.85rem;
          padding: 0.45rem 0;
          border-bottom: 1px solid rgba(36, 50, 66, 0.62);
          align-items: center;
        }}

        .mb-terminal-row:last-child {{ border-bottom: 0; }}

        .mb-terminal-name {{
          color: var(--mb-text);
          font-weight: 760;
          text-transform: uppercase;
          font-size: 0.86rem;
          overflow: hidden;
          text-overflow: ellipsis;
          white-space: nowrap;
        }}

        .mb-terminal-num {{
          text-align: right;
          font-family: "SFMono-Regular", Consolas, monospace;
          font-weight: 780;
        }}

        .mb-match-card {{
          border: 1px solid var(--mb-border);
          background: #080D13;
          border-radius: 8px;
          padding: 0.85rem;
          min-height: 218px;
          display: flex;
          flex-direction: column;
          justify-content: space-between;
        }}

        .mb-match-card.inactive {{
          opacity: 0.62;
          background: #070A0F;
        }}

        .mb-match-code {{
          color: var(--mb-accent);
          font-size: 0.72rem;
          font-weight: 850;
          letter-spacing: 0.1em;
        }}

        .mb-team-grid {{
          display: grid;
          grid-template-columns: 52px minmax(0, 1fr);
          row-gap: 0.35rem;
          column-gap: 0.8rem;
          margin: 0.75rem 0;
        }}

        .mb-team-code {{
          font-weight: 900;
          font-size: 1.2rem;
          color: var(--mb-text);
        }}

        .mb-team-name {{
          color: var(--mb-muted);
          font-weight: 650;
          overflow: hidden;
          text-overflow: ellipsis;
          white-space: nowrap;
        }}

        .mb-card-cta {{
          color: var(--mb-accent);
          font-weight: 850;
          text-transform: uppercase;
          letter-spacing: 0.06em;
          font-size: 0.78rem;
        }}

        .mb-hero-grid {{
          display: grid;
          grid-template-columns: minmax(0, 1.3fr) minmax(320px, 0.7fr);
          gap: 2rem;
          align-items: end;
          min-height: 56vh;
        }}

        .mb-flow {{
          color: var(--mb-muted);
          font-size: 0.92rem;
          text-transform: uppercase;
          letter-spacing: 0.08em;
          margin-top: 1.4rem;
        }}

        .mb-title-xl {{
          font-size: clamp(3.2rem, 7vw, 7.3rem);
          line-height: 0.98;
          letter-spacing: -0.025em;
          font-weight: 920;
          color: var(--mb-text);
          max-width: 900px;
          margin: 0 0 1.05rem;
          overflow-wrap: anywhere;
        }}

        .mb-mention-title {{
          text-transform: uppercase;
          line-height: 1;
          margin-bottom: 1.25rem;
        }}

        .mb-pitch-panel {{
          border: 1px solid var(--mb-border);
          background: #070C11;
          border-radius: 8px;
          padding: 0.9rem;
          margin: 0.75rem 0 1.3rem;
        }}

        .mb-pitch {{
          position: relative;
          height: 250px;
          border-radius: 8px;
          overflow: hidden;
          background:
            linear-gradient(90deg, rgba(126, 243, 197, 0.08), rgba(126, 243, 197, 0.02)),
            #0B1411;
          border: 1px solid rgba(126, 243, 197, 0.20);
        }}

        .mb-pitch-fill {{
          position: absolute;
          inset: 0 auto 0 0;
          background: linear-gradient(90deg, rgba(126, 243, 197, 0.20), rgba(84, 217, 135, 0.38));
          transition: width 120ms ease, opacity 120ms ease;
        }}

        .mb-pitch-lines {{
          position: absolute;
          inset: 0;
          width: 100%;
          height: 100%;
          fill: none;
          stroke: rgba(244, 248, 251, 0.48);
          stroke-width: 0.35;
          vector-effect: non-scaling-stroke;
        }}

        .mb-pitch-marker {{
          position: absolute;
          top: 0;
          bottom: 0;
          width: 2px;
          background: var(--mb-accent);
          box-shadow: 0 0 0 1px rgba(126, 243, 197, 0.2);
        }}

        .mb-pitch-time {{
          position: absolute;
          left: 1rem;
          bottom: 0.85rem;
          color: var(--mb-text);
          font-family: "SFMono-Regular", Consolas, monospace;
          font-size: clamp(2rem, 5vw, 4.4rem);
          line-height: 0.9;
          font-weight: 900;
          letter-spacing: 0;
        }}

        .mb-pitch-readout {{
          display: grid;
          grid-template-columns: minmax(0, 1.4fr) auto minmax(120px, 0.4fr) minmax(140px, 0.5fr);
          gap: 1rem;
          align-items: end;
          padding-top: 0.9rem;
        }}

        .mb-pitch-label {{
          color: var(--mb-text);
          font-weight: 850;
          text-transform: uppercase;
          font-size: 1.05rem;
          overflow-wrap: anywhere;
        }}

        .mb-pitch-prob {{
          color: var(--mb-text);
          font-size: clamp(2.4rem, 5vw, 4.8rem);
          line-height: 0.9;
          font-weight: 920;
          font-family: "SFMono-Regular", Consolas, monospace;
        }}

        @media (max-width: 860px) {{
          .mb-hero-grid, .mb-strip {{
            grid-template-columns: 1fr;
          }}
          .mb-shell {{
            align-items: start;
            flex-direction: column;
          }}
          .mb-pitch-readout {{
            grid-template-columns: 1fr;
          }}
        }}
        </style>
        """
    )


def render_html(html: str) -> None:
    st.html(dedent(html).strip())
