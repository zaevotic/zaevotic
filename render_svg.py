#!/usr/bin/env python3
"""Renders pure-vector dark.svg / light.svg, clickable portfolio banners, and 2x2
clickable project HUD cards in the black-metal-* suite aesthetic."""

from __future__ import annotations

import datetime
import html
import math
import textwrap
from pathlib import Path
from typing import Any

W, H = 860, 614
VAL_X = 290
SYS_VAL_X = 186

# ── Static profile configuration (edit freely) ───────────────────────────────
PROFILE_CONFIG = {
    "user": "zaevo",
    "host": "OMEN-erde",
    "path": "~",
    "cmd": "fastfetch",
    "header_tag": "GITHUB PROFILE",
    "about": [
        ("Role", "hobbyist · nvim_enthusiast"),
        ("Interests", "linux_ricing · digital_tomfoolery · culinary_war_crimes"),
        ("Location", "127.0.0.1 // building black-metal-* stack"),
    ],
    "system": [
        ("OS", "Arch Linux [Erde]"),
        ("Kernel", "Linux 7.3.6-zen1-2-zen"),
        ("Shell", "zsh 5.9.2"),
        ("WM", "niri 26.04 (Wayland)"),
        ("Terminal", "ghostty 1.4.0"),
        ("Editor", "neovim 0.12.6"),
    ],
    "layers": [
        ("L01", "refind", "boot menu"),
        ("L02", "plymouth", "boot splash"),
        ("L03", "sddm", "login manager"),
        ("L04", "shell", "quickshell + niri"),
    ],
    "theme_name": "black-metal-*",
    # Explicit list of up to 4 repos for the clickable 2x2 Project HUD cards.
    # Leave empty ([]) to auto-pick pinned repos + most recently pushed.
    # Entries can be:
    #   "repo-name"                                 -> live desc, stars, language from GitHub
    #   "owner/repo-name"                           -> live repo under another owner/org
    #   {"name": "repo-name", "description": "..."} -> custom desc, live stars & language
    "featured_projects": [
        "black-metal-plymouth",
        "virtual-waynitor",
        "kyvyrn",
        "vigild",
    ],
}

THEMES = {
    "dark": {
        "bg": "#08090A",
        "glow": "#341920",
        "glow_op": "0.52",
        "border": "#22252C",
        "rule": "#1F2229",
        "dot": "#343944",
        "fg": "#DADBDC",
        "fg_muted": "#B8BEC8",
        "fg_key": "#88909D",
        "fg_dim": "#5F6673",
        "fg_faint": "#474D58",
        "rose": "#BE5A66",
        "rose_hi": "#D47A86",
        "rose_soft": "#9A4C57",
        "ok": "#8FA89B",
        "urgent": "#E06C75",
        "scan_color": "#000000",
        "scan_op": "0.20",
        "reticle_op": "0.30",
        "btn_bg": "#1D1317",
        "btn_border": "#BE5A66",
        "lang_palette": ["#D47A86", "#BE5A66", "#8E4550", "#68707E", "#4A505D", "#323640"],
    },
    "light": {
        "bg": "#F4F5F7",
        "glow": "#E8CFD4",
        "glow_op": "0.42",
        "border": "#D2D6DF",
        "rule": "#DCE0E8",
        "dot": "#BEC4D0",
        "fg": "#181A1F",
        "fg_muted": "#373C47",
        "fg_key": "#5C6472",
        "fg_dim": "#7B8392",
        "fg_faint": "#9AA1AE",
        "rose": "#A64552",
        "rose_hi": "#933644",
        "rose_soft": "#B65B68",
        "ok": "#3E6F5E",
        "urgent": "#B8424D",
        "scan_color": "#000000",
        "scan_op": "0.025",
        "reticle_op": "0.18",
        "btn_bg": "#F6E9EC",
        "btn_border": "#A64552",
        "lang_palette": ["#933644", "#B24C5A", "#C97581", "#6D7584", "#98A0AE", "#C5CBD5"],
    },
}


def esc(s: Any) -> str:
    return html.escape(str(s), quote=True)


def truncate(s: str, max_len: int) -> str:
    s = " ".join(s.split())
    if len(s) <= max_len:
        return s
    return s[: max_len - 1].rstrip() + "…"


def wrap_two_lines(s: str, width: int = 56) -> list[str]:
    clean = " ".join(s.split())
    lines = textwrap.wrap(clean, width=width)
    if not lines:
        return ["no description"]
    if len(lines) <= 2:
        return lines
    second = lines[1]
    if len(second) >= width - 1:
        second = second[: width - 2].rstrip() + "…"
    else:
        second = second.rstrip() + "…"
    return [lines[0], second]


def arc_path(cx: float, cy: float, r: float, deg_start: float, deg_end: float) -> str:
    a1 = math.radians(deg_start)
    a2 = math.radians(deg_end)
    x1, y1 = cx + r * math.cos(a1), cy + r * math.sin(a1)
    x2, y2 = cx + r * math.cos(a2), cy + r * math.sin(a2)
    large = 1 if (deg_end - deg_start) % 360 > 180 else 0
    return f"M {x1:.2f} {y1:.2f} A {r:.2f} {r:.2f} 0 {large} 1 {x2:.2f} {y2:.2f}"


def build_watermark_reticle(cx: float, cy: float, c: dict) -> str:
    """Watermarked black-metal-plymouth 3-ring kinetic reticle (no distro emblem)."""
    r_out = 96.0
    r_mid = 74.0
    r_in = 54.0

    ticks = []
    for deg in range(0, 360, 6):
        rad = math.radians(deg)
        major = deg % 30 == 0
        cardinal = deg % 90 == 0
        r1 = r_out - (8.0 if cardinal else (4.5 if major else 2.2))
        r2 = r_out + (3.0 if cardinal else 0.0)
        x1, y1 = cx + r1 * math.cos(rad), cy + r1 * math.sin(rad)
        x2, y2 = cx + r2 * math.cos(rad), cy + r2 * math.sin(rad)
        col = c["rose"] if cardinal else (c["fg_key"] if major else c["dot"])
        sw = 1.6 if cardinal else (1.0 if major else 0.7)
        ticks.append(
            f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
            f'stroke="{col}" stroke-width="{sw}"/>'
        )

    outer_arcs = [
        arc_path(cx, cy, r_out, 12, 78),
        arc_path(cx, cy, r_out, 102, 168),
        arc_path(cx, cy, r_out, 192, 258),
        arc_path(cx, cy, r_out, 282, 348),
    ]
    mid_silver = [
        arc_path(cx, cy, r_mid, -55, 55),
        arc_path(cx, cy, r_mid, 125, 235),
    ]
    mid_rose = [
        arc_path(cx, cy, r_mid - 4.5, 72, 108),
        arc_path(cx, cy, r_mid - 4.5, 252, 288),
    ]
    inner_arcs = [
        arc_path(cx, cy, r_in, 25, 65),
        arc_path(cx, cy, r_in, 115, 155),
        arc_path(cx, cy, r_in, 205, 245),
        arc_path(cx, cy, r_in, 295, 335),
    ]

    return f"""
  <!-- Watermarked black-metal-plymouth orbital reticle -->
  <g clip-path="url(#cardClip)" opacity="{c['reticle_op']}">
    <g class="spin-cw-slow" style="transform-origin: {cx}px {cy}px;">
      <circle cx="{cx}" cy="{cy}" r="{r_out - 10:.1f}" fill="none" stroke="{c['border']}" stroke-width="1" stroke-dasharray="2 6"/>
      {"".join(f'<path d="{p}" fill="none" stroke="{c["fg_dim"]}" stroke-width="1.2"/>' for p in outer_arcs)}
      {"".join(ticks)}
    </g>
    <g class="spin-ccw-mid" style="transform-origin: {cx}px {cy}px;">
      <circle cx="{cx}" cy="{cy}" r="{r_mid:.1f}" fill="none" stroke="{c['border']}" stroke-width="0.9"/>
      {"".join(f'<path d="{p}" fill="none" stroke="{c["fg_key"]}" stroke-width="1.8"/>' for p in mid_silver)}
      {"".join(f'<path d="{p}" fill="none" stroke="{c["rose"]}" stroke-width="2.0"/>' for p in mid_rose)}
      <circle cx="{cx + r_mid:.2f}" cy="{cy:.2f}" r="2.4" fill="{c['rose_hi']}"/>
      <circle cx="{cx - r_mid:.2f}" cy="{cy:.2f}" r="2.4" fill="{c['rose_hi']}"/>
    </g>
    <g class="spin-cw-fast" style="transform-origin: {cx}px {cy}px;">
      <circle cx="{cx}" cy="{cy}" r="{r_in:.1f}" fill="none" stroke="{c['fg_dim']}" stroke-width="0.8" stroke-dasharray="1 6"/>
      {"".join(f'<path d="{p}" fill="none" stroke="{c["rose_hi"]}" stroke-width="2.3"/>' for p in inner_arcs)}
    </g>
    <!-- Minimal geometric center crosshair -->
    <circle cx="{cx}" cy="{cy}" r="14" fill="none" stroke="{c['border']}" stroke-width="0.8"/>
    <line x1="{cx - 9:.1f}" y1="{cy:.1f}" x2="{cx - 4:.1f}" y2="{cy:.1f}" stroke="{c['rose']}" stroke-width="1.1"/>
    <line x1="{cx + 4:.1f}" y1="{cy:.1f}" x2="{cx + 9:.1f}" y2="{cy:.1f}" stroke="{c['rose']}" stroke-width="1.1"/>
    <line x1="{cx:.1f}" y1="{cy - 9:.1f}" x2="{cx:.1f}" y2="{cy - 4:.1f}" stroke="{c['rose']}" stroke-width="1.1"/>
    <line x1="{cx:.1f}" y1="{cy + 4:.1f}" x2="{cx:.1f}" y2="{cy + 9:.1f}" stroke="{c['rose']}" stroke-width="1.1"/>
    <circle cx="{cx}" cy="{cy}" r="1.8" fill="{c['rose_hi']}"/>
  </g>
"""


def dot_line(x1: float, x2: float, y: float, color: str) -> str:
    if x2 - x1 < 8:
        return ""
    return (
        f'<line x1="{x1:.1f}" y1="{y - 3.0:.1f}" x2="{x2:.1f}" y2="{y - 3.0:.1f}" '
        f'stroke="{color}" stroke-width="1.15" stroke-dasharray="1.2 5.4" stroke-linecap="round"/>'
    )


def key_x_end(start_x: float, label: str, char_w: float = 7.4) -> float:
    return start_x + (len(label) + 3) * char_w + 8.0


def render_languages(languages: list[dict[str, Any]], c: dict, y_bar: float, y_leg: float) -> str:
    if not languages:
        languages = [{"name": "N/A", "pct": 100.0}]

    bar_x = float(VAL_X)
    bar_w = 832.0 - bar_x  # 542px
    gap = 2.5
    n = len(languages)
    usable_w = bar_w - gap * max(0, n - 1)
    palette = c["lang_palette"]

    total_pct = sum(max(0.0, float(lang["pct"])) for lang in languages) or 100.0
    parts = []
    cur_x = bar_x
    for i, lang in enumerate(languages):
        pct = max(0.0, float(lang["pct"]))
        seg_w = max(4.0, usable_w * (pct / total_pct))
        if i == n - 1:
            seg_w = max(4.0, (bar_x + bar_w) - cur_x)
        col = palette[i % len(palette)]
        parts.append(
            f'    <rect x="{cur_x:.1f}" y="{y_bar:.1f}" width="{seg_w:.1f}" height="7.5" rx="2" fill="{col}"/>'
        )
        cur_x += seg_w + gap

    leg_x = bar_x
    for i, lang in enumerate(languages):
        col = palette[i % len(palette)]
        name = str(lang["name"])
        pct_int = int(round(float(lang["pct"])))
        label_txt = f"{name} {pct_int}%"
        item_w = 10 + len(label_txt) * 6.2 + 10
        if leg_x + item_w > 836:
            break
        parts.append(
            f'    <rect x="{leg_x:.1f}" y="{y_leg - 7.2:.1f}" width="6.2" height="6.2" rx="1.2" fill="{col}"/>'
        )
        parts.append(
            f'    <text x="{leg_x + 9.5:.1f}" y="{y_leg:.1f}" xml:space="preserve">'
            f'<tspan class="leg-name">{esc(name)}</tspan><tspan class="leg-pct"> {pct_int}%</tspan></text>'
        )
        leg_x += item_w

    return "\n".join(parts)


def render_profile_svg(stats: dict[str, Any], mode: str = "dark") -> str:
    c = THEMES[mode]
    cfg = PROFILE_CONFIG

    repos = f"{int(stats['repos']):,}"
    contributed = f"{int(stats['contributed']):,}"
    stars = f"{int(stats['stars']):,}"
    commits = f"{int(stats['commits']):,}"
    followers = f"{int(stats['followers']):,}"
    loc_net = f"{int(stats['loc_net']):,}"
    loc_add = f"{int(stats['loc_add']):,}"
    loc_del = f"{int(stats['loc_del']):,}"
    sync_utc = str(stats.get("sync_utc") or datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"))

    # About rows
    about_lines = []
    for idx, (k, v) in enumerate(cfg["about"]):
        y = 110 + idx * 20
        x1 = key_x_end(28, k)
        about_lines.append(
            f'  <g class="row d{idx + 2}">\n'
            f'    <text x="28" y="{y}" xml:space="preserve"><tspan class="dot-bullet">. </tspan><tspan class="key">{esc(k)}:</tspan></text>\n'
            f'    {dot_line(x1, VAL_X - 10, y, c["dot"])}\n'
            f'    <text x="{VAL_X}" y="{y}" class="val">{esc(v)}</text>\n'
            f'  </g>'
        )

    # System rows (left half, starts at y=342)
    sys_lines = []
    for idx, (k, v) in enumerate(cfg["system"]):
        y = 342 + idx * 20
        x1 = key_x_end(28, k)
        sys_lines.append(
            f'  <g class="row d{idx + 8}">\n'
            f'    <text x="28" y="{y}" xml:space="preserve"><tspan class="dot-bullet">. </tspan><tspan class="key">{esc(k)}:</tspan></text>\n'
            f'    {dot_line(x1, SYS_VAL_X - 10, y, c["dot"])}\n'
            f'    <text x="{SYS_VAL_X}" y="{y}" class="val">{esc(v)}</text>\n'
            f'  </g>'
        )

    # Layers rows (right half, starts at y=342)
    layer_lines = []
    for idx, (code, name, desc) in enumerate(cfg["layers"]):
        y = 342 + idx * 20
        layer_lines.append(
            f'  <g class="row d{idx + 8}">\n'
            f'    <text x="468" y="{y}" xml:space="preserve"><tspan class="rose-hi">{esc(code)} </tspan><tspan class="val">{esc(name)}</tspan></text>\n'
            f'    <text x="832" y="{y}" text-anchor="end" class="dim">{esc(desc)}</text>\n'
            f'  </g>'
        )
    y_theme = 342 + len(cfg["layers"]) * 20
    layer_lines.append(
        f'  <g class="row d12">\n'
        f'    <text x="468" y="{y_theme}" xml:space="preserve"><tspan class="dot-bullet">. </tspan><tspan class="key">Theme:</tspan></text>\n'
        f'    <text x="832" y="{y_theme}" text-anchor="end" class="val">{esc(cfg["theme_name"])}</text>\n'
        f'  </g>'
    )

    # Recent activity rows (top 4, starts at y=498)
    recent_lines = []
    recent = stats.get("recent", [])[:4]
    for idx, ev in enumerate(recent):
        y = 498 + idx * 20
        when = truncate(str(ev["when"]), 14)
        action = truncate(str(ev["action"]), 34)
        target = truncate(str(ev["target"]), 26)
        x1 = key_x_end(28, when)
        recent_lines.append(
            f'  <g class="row d{idx + 10}">\n'
            f'    <text x="28" y="{y}" xml:space="preserve"><tspan class="dot-bullet">. </tspan><tspan class="key">{esc(when)}:</tspan></text>\n'
            f'    {dot_line(x1, VAL_X - 10, y, c["dot"])}\n'
            f'    <text x="{VAL_X}" y="{y}" xml:space="preserve">'
            f'<tspan class="val-muted">{esc(action)}</tspan>'
            f'<tspan class="rose"> → </tspan>'
            f'<tspan class="val">{esc(target)}</tspan></text>\n'
            f'  </g>'
        )

    delays = "\n".join(
        f"      .d{i} {{ animation-delay: {i * 0.032:.3f}s; }}"
        for i in range(1, 16)
    )

    return f"""<?xml version='1.0' encoding='UTF-8'?>
<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
  <defs>
    <clipPath id="cardClip">
      <rect width="{W}" height="{H}" rx="10"/>
    </clipPath>

    <radialGradient id="bgGlow" cx="84%" cy="28%" r="48%">
      <stop offset="0%" stop-color="{c['glow']}" stop-opacity="{c['glow_op']}"/>
      <stop offset="100%" stop-color="{c['bg']}" stop-opacity="0"/>
    </radialGradient>

    <pattern id="scanlines" width="4" height="4" patternUnits="userSpaceOnUse">
      <rect width="4" height="1" fill="{c['scan_color']}" fill-opacity="{c['scan_op']}"/>
    </pattern>

    <style>
      text {{
        font-family: 'JetBrainsMono Nerd Font', 'JetBrains Mono', 'Fira Code', 'Cascadia Code', Consolas, monospace;
      }}
      .prompt-box  {{ font-size: 13px; fill: {c['fg_faint']}; }}
      .prompt-sym  {{ font-size: 13px; fill: {c['rose']}; }}
      .prompt-user {{ font-size: 13px; font-weight: 700; fill: {c['rose_hi']}; }}
      .prompt-dim  {{ font-size: 13px; fill: {c['fg_dim']}; }}
      .prompt-host {{ font-size: 13px; font-weight: 700; fill: {c['fg']}; }}
      .prompt-cmd  {{ font-size: 13px; fill: {c['fg_muted']}; }}
      .header-tag  {{ font-size: 10px; letter-spacing: 1.4px; fill: {c['fg_faint']}; }}

      .sec-hdr     {{ font-size: 12px; font-weight: 700; fill: {c['rose']}; letter-spacing: 0.4px; }}
      .dot-bullet  {{ font-size: 12px; font-weight: 700; fill: {c['rose_soft']}; }}
      .key         {{ font-size: 12px; fill: {c['fg_key']}; }}
      .val         {{ font-size: 12px; fill: {c['fg']}; }}
      .val-muted   {{ font-size: 12px; fill: {c['fg_muted']}; }}
      .dim         {{ font-size: 12px; fill: {c['fg_dim']}; }}
      .rose        {{ font-size: 12px; fill: {c['rose']}; }}
      .rose-hi     {{ font-size: 12px; fill: {c['rose_hi']}; }}
      .add         {{ font-size: 12px; fill: {c['ok']}; }}
      .del         {{ font-size: 12px; fill: {c['urgent']}; }}

      .leg-name    {{ font-size: 10.5px; fill: {c['fg_muted']}; }}
      .leg-pct     {{ font-size: 10.5px; fill: {c['fg_dim']}; }}
      .sig-lbl     {{ font-size: 10px; letter-spacing: 1.2px; }}
      .foot-sync   {{ font-size: 9.5px; letter-spacing: 1px; fill: {c['fg_faint']}; }}

      @keyframes blink {{
        0%, 49% {{ opacity: 1; }}
        50%, 100% {{ opacity: 0; }}
      }}
      @keyframes recPulse {{
        0%, 100% {{ opacity: 1; }}
        50% {{ opacity: 0.35; }}
      }}
      @keyframes reveal {{
        from {{ opacity: 0; transform: translateY(2px); }}
        to {{ opacity: 1; transform: translateY(0); }}
      }}
      @keyframes spinCW {{
        from {{ transform: rotate(0deg); }}
        to {{ transform: rotate(360deg); }}
      }}
      @keyframes spinCCW {{
        from {{ transform: rotate(360deg); }}
        to {{ transform: rotate(0deg); }}
      }}

      .row {{ animation: reveal 0.25s cubic-bezier(0.22, 1, 0.36, 1) both; }}
{delays}
      .cursor {{ animation: blink 1.05s step-end infinite; }}
      .rec-pulse {{ animation: recPulse 2.2s ease-in-out infinite; }}
      .spin-cw-slow {{ animation: spinCW 72s linear infinite; }}
      .spin-ccw-mid {{ animation: spinCCW 44s linear infinite; }}
      .spin-cw-fast {{ animation: spinCW 28s linear infinite; }}

      @media (prefers-reduced-motion: reduce) {{
        .row, .cursor, .rec-pulse, .spin-cw-slow, .spin-ccw-mid, .spin-cw-fast {{ animation: none; }}
      }}
    </style>
  </defs>

  <!-- 1. Pitch Obsidian Canvas + Ambient Rose Glow -->
  <rect width="{W}" height="{H}" rx="10" fill="{c['bg']}"/>
  <rect width="{W}" height="{H}" rx="10" fill="url(#bgGlow)"/>
  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="9.5" fill="none" stroke="{c['border']}" stroke-width="1"/>

  {build_watermark_reticle(742.0, 178.0, c)}

  <!-- 2. Shell Prompt Header -->
  <g class="row d1">
    <text x="28" y="38" xml:space="preserve"><tspan class="prompt-box">┌─</tspan><tspan class="prompt-sym">◆</tspan><tspan class="prompt-box">─  </tspan><tspan class="prompt-user">{esc(cfg['user'])}</tspan><tspan class="prompt-dim">@</tspan><tspan class="prompt-host">{esc(cfg['host'])}</tspan><tspan class="prompt-box"> ╱  </tspan><tspan class="prompt-cmd">{esc(cfg['path'])}</tspan></text>
    <text x="28" y="57" xml:space="preserve"><tspan class="prompt-box">└─</tspan><tspan class="prompt-sym">❯</tspan><tspan class="prompt-cmd"> {esc(cfg['cmd'])}</tspan><tspan class="rose-hi cursor"> _</tspan></text>
    <text x="832" y="38" text-anchor="end" class="header-tag">{esc(cfg['header_tag'])}</text>
  </g>

  <!-- 3. Section: About -->
  <g class="row d2">
    <text x="28" y="88" class="sec-hdr">- About</text>
    <line x1="94" y1="84" x2="832" y2="84" stroke="{c['rule']}" stroke-width="1"/>
  </g>
{chr(10).join(about_lines)}

  <!-- 4. Section: GitHub -->
  <g class="row d5">
    <text x="28" y="184" class="sec-hdr">- GitHub</text>
    <line x1="102" y1="180" x2="832" y2="180" stroke="{c['rule']}" stroke-width="1"/>
  </g>

  <g class="row d5">
    <text x="28" y="206" xml:space="preserve"><tspan class="dot-bullet">. </tspan><tspan class="key">Repos:</tspan></text>
    {dot_line(key_x_end(28, 'Repos'), VAL_X - 10, 206, c['dot'])}
    <text x="{VAL_X}" y="206" xml:space="preserve"><tspan class="val">{repos}</tspan><tspan class="dim"> (Contributed: </tspan><tspan class="val">{contributed}</tspan><tspan class="dim">)  |  Stars: </tspan><tspan class="val">{stars}</tspan></text>
  </g>

  <g class="row d6">
    <text x="28" y="226" xml:space="preserve"><tspan class="dot-bullet">. </tspan><tspan class="key">Commits:</tspan></text>
    {dot_line(key_x_end(28, 'Commits'), VAL_X - 10, 226, c['dot'])}
    <text x="{VAL_X}" y="226" xml:space="preserve"><tspan class="val">{commits}</tspan><tspan class="dim">  |  Followers: </tspan><tspan class="val">{followers}</tspan></text>
  </g>

  <g class="row d6">
    <text x="28" y="246" xml:space="preserve"><tspan class="dot-bullet">. </tspan><tspan class="key">Lines of Code:</tspan></text>
    {dot_line(key_x_end(28, 'Lines of Code'), VAL_X - 10, 246, c['dot'])}
    <text x="{VAL_X}" y="246" xml:space="preserve"><tspan class="val">{loc_net}</tspan><tspan class="dim">  (</tspan><tspan class="add">+{loc_add}</tspan><tspan class="dim">, </tspan><tspan class="del">-{loc_del}</tspan><tspan class="dim">)</tspan></text>
  </g>

  <g class="row d7">
    <text x="28" y="267" xml:space="preserve"><tspan class="dot-bullet">. </tspan><tspan class="key">Languages:</tspan></text>
    {dot_line(key_x_end(28, 'Languages'), VAL_X - 10, 267, c['dot'])}
{render_languages(stats.get('languages', []), c, 259.5, 286.0)}
  </g>

  <!-- 5. Section: System & Layers (2-column split) -->
  <g class="row d8">
    <text x="28" y="320" class="sec-hdr">- System</text>
    <line x1="102" y1="316" x2="434" y2="316" stroke="{c['rule']}" stroke-width="1"/>
    <text x="468" y="320" class="sec-hdr">- Layers</text>
    <line x1="542" y1="316" x2="832" y2="316" stroke="{c['rule']}" stroke-width="1"/>
  </g>
{chr(10).join(sys_lines)}
{chr(10).join(layer_lines)}

  <!-- 6. Section: Recent -->
  <g class="row d10">
    <text x="28" y="476" class="sec-hdr">- Recent</text>
    <line x1="102" y1="472" x2="832" y2="472" stroke="{c['rule']}" stroke-width="1"/>
  </g>
{chr(10).join(recent_lines)}

  <!-- 7. Footer Metadata Strip -->
  <line x1="28" y1="578" x2="832" y2="578" stroke="{c['rule']}" stroke-width="1"/>
  <text x="28" y="597" class="foot-sync">SYNC {esc(sync_utc)}</text>

  <!-- 8. Subtle CRT Scanlines Overlay -->
  <rect width="{W}" height="{H}" rx="10" fill="url(#scanlines)" pointer-events="none"/>
</svg>
"""


def render_portfolio_svg(mode: str = "dark") -> str:
    """Render clickable top HUD banner linking to https://zaevo.dev."""
    c = THEMES[mode]
    pw, ph = W, 64
    bx, by, bw, bh, bl = 10, 10, pw - 20, ph - 20, 10
    bx2, by2 = bx + bw, by + bh

    return f"""<?xml version='1.0' encoding='UTF-8'?>
<svg xmlns="http://www.w3.org/2000/svg" width="{pw}" height="{ph}" viewBox="0 0 {pw} {ph}">
  <defs>
    <radialGradient id="pGlow" cx="18%" cy="55%" r="48%">
      <stop offset="0%" stop-color="{c['glow']}" stop-opacity="{c['glow_op']}"/>
      <stop offset="100%" stop-color="{c['bg']}" stop-opacity="0"/>
    </radialGradient>

    <linearGradient id="pSheen" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{c['rose_hi']}" stop-opacity="0.06"/>
      <stop offset="50%" stop-color="{c['rose_hi']}" stop-opacity="0"/>
      <stop offset="100%" stop-color="{c['rose_hi']}" stop-opacity="0.02"/>
    </linearGradient>

    <pattern id="pScan" width="4" height="4" patternUnits="userSpaceOnUse">
      <rect width="4" height="1" fill="{c['scan_color']}" fill-opacity="{c['scan_op']}"/>
    </pattern>

    <style>
      text {{
        font-family: 'JetBrainsMono Nerd Font', 'JetBrains Mono', 'Fira Code', 'Cascadia Code', Consolas, monospace;
      }}
      .meta-gt  {{ font-size: 9.5px; font-weight: 700; fill: {c['rose']}; }}
      .meta-lbl {{ font-size: 9.5px; letter-spacing: 1.4px; fill: {c['fg_faint']}; }}
      .gem      {{ font-size: 13px; fill: {c['rose']}; }}
      .dom-main {{ font-size: 16px; font-weight: 700; fill: {c['fg']}; letter-spacing: 0.4px; }}
      .dom-tld  {{ font-size: 16px; font-weight: 700; fill: {c['rose_hi']}; letter-spacing: 0.4px; }}
      .dom-sep  {{ font-size: 12px; fill: {c['fg_faint']}; }}
      .dom-sub  {{ font-size: 11.5px; fill: {c['fg_key']}; }}
      .btn-hi   {{ font-size: 10.5px; font-weight: 700; letter-spacing: 1.1px; fill: {c['rose_hi']}; }}
      .btn-sep  {{ font-size: 10.5px; fill: {c['fg_faint']}; }}
      .btn-txt  {{ font-size: 10.5px; font-weight: 700; letter-spacing: 1.1px; fill: {c['fg']}; }}

      @keyframes gemPulse {{
        0%, 100% {{ opacity: 1; }}
        50% {{ opacity: 0.4; }}
      }}
      .gem-pulse {{ animation: gemPulse 2.6s ease-in-out infinite; }}
      @media (prefers-reduced-motion: reduce) {{
        .gem-pulse {{ animation: none; }}
      }}
    </style>
  </defs>

  <rect width="{pw}" height="{ph}" rx="10" fill="{c['bg']}"/>
  <rect width="{pw}" height="{ph}" rx="10" fill="url(#pGlow)"/>
  <rect x="1" y="1" width="{pw - 2}" height="{ph - 2}" rx="9" fill="url(#pSheen)"/>
  <rect x="0.5" y="0.5" width="{pw - 1}" height="{ph - 1}" rx="9.5" fill="none" stroke="{c['border']}" stroke-width="1"/>

  <rect x="{(pw - 64) / 2:.1f}" y="0.5" width="64" height="2" rx="1" fill="{c['rose_hi']}" opacity="0.88"/>

  <path fill="none" stroke="{c['rose']}" stroke-width="1.3" opacity="0.85" d="
    M {bx} {by + bl} L {bx} {by} L {bx + bl} {by}
    M {bx2 - bl} {by} L {bx2} {by} L {bx2} {by + bl}
    M {bx} {by2 - bl} L {bx} {by2} L {bx + bl} {by2}
    M {bx2 - bl} {by2} L {bx2} {by2} L {bx2} {by2 - bl}"/>

  <text x="28" y="23" xml:space="preserve"><tspan class="meta-gt">&gt; </tspan><tspan class="meta-lbl">SECTOR 00 // WEB PORTFOLIO</tspan></text>
  <text x="28" y="45" xml:space="preserve"><tspan class="gem gem-pulse">◆</tspan><tspan class="dom-sep">  </tspan><tspan class="dom-main">zaevo</tspan><tspan class="dom-tld">.dev</tspan><tspan class="dom-sep">  //  </tspan><tspan class="dom-sub">projects · experiments · notes</tspan></text>

  <rect x="668" y="16" width="164" height="32" rx="4" fill="{c['btn_bg']}" stroke="{c['btn_border']}" stroke-width="1"/>
  <text x="750" y="35.5" text-anchor="middle" xml:space="preserve"><tspan class="btn-hi">ENTER</tspan><tspan class="btn-sep"> // </tspan><tspan class="btn-txt">VISIT ↗</tspan></text>

  <rect width="{pw}" height="{ph}" rx="10" fill="url(#pScan)" pointer-events="none"/>
</svg>
"""


def render_project_card_svg(proj: dict[str, Any], index: int, mode: str = "dark") -> str:
    """Render an individual clickable 424x88 black-metal HUD project card."""
    c = THEMES[mode]
    cw, ch = 424, 88
    bx, by, bw, bh, bl = 8, 8, cw - 16, ch - 16, 8
    bx2, by2 = bx + bw, by + bh

    pname = truncate(str(proj.get("name") or "project"), 24)
    pstars = int(proj.get("stars", 0))
    plang = str(proj.get("language") or "")
    lines = wrap_two_lines(str(proj.get("description") or "no description"), width=54)

    lang_part = f'<tspan class="sep"> · </tspan><tspan class="lang">{esc(plang)}</tspan>' if plang else ""
    desc_els = []
    for li, line in enumerate(lines):
        dy = 56 + li * 16
        desc_els.append(f'  <text x="18" y="{dy}" class="desc">{esc(line)}</text>')

    return f"""<?xml version='1.0' encoding='UTF-8'?>
<svg xmlns="http://www.w3.org/2000/svg" width="{cw}" height="{ch}" viewBox="0 0 {cw} {ch}">
  <defs>
    <radialGradient id="cGlow" cx="12%" cy="20%" r="70%">
      <stop offset="0%" stop-color="{c['glow']}" stop-opacity="0.34"/>
      <stop offset="100%" stop-color="{c['bg']}" stop-opacity="0"/>
    </radialGradient>

    <linearGradient id="cSheen" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{c['rose_hi']}" stop-opacity="0.05"/>
      <stop offset="45%" stop-color="{c['rose_hi']}" stop-opacity="0"/>
      <stop offset="100%" stop-color="{c['rose_hi']}" stop-opacity="0.02"/>
    </linearGradient>

    <pattern id="cScan" width="4" height="4" patternUnits="userSpaceOnUse">
      <rect width="4" height="1" fill="{c['scan_color']}" fill-opacity="{c['scan_op']}"/>
    </pattern>

    <style>
      text {{
        font-family: 'JetBrainsMono Nerd Font', 'JetBrains Mono', 'Fira Code', 'Cascadia Code', Consolas, monospace;
      }}
      .gt    {{ font-size: 12px; font-weight: 700; fill: {c['rose']}; }}
      .name  {{ font-size: 12.5px; font-weight: 700; fill: {c['fg']}; }}
      .star  {{ font-size: 10.5px; fill: {c['fg_dim']}; }}
      .sep   {{ font-size: 10.5px; fill: {c['fg_faint']}; }}
      .lang  {{ font-size: 10.5px; font-weight: 600; fill: {c['rose_hi']}; }}
      .arrow {{ font-size: 11px; fill: {c['fg_faint']}; }}
      .desc  {{ font-size: 11px; fill: {c['fg_muted']}; }}
    </style>
  </defs>

  <rect width="{cw}" height="{ch}" rx="8" fill="{c['bg']}"/>
  <rect width="{cw}" height="{ch}" rx="8" fill="url(#cGlow)"/>
  <rect x="1" y="1" width="{cw - 2}" height="{ch - 2}" rx="7" fill="url(#cSheen)"/>
  <rect x="0.5" y="0.5" width="{cw - 1}" height="{ch - 1}" rx="7.5" fill="none" stroke="{c['border']}" stroke-width="1"/>

  <!-- Centered top HudCard hairline crest -->
  <rect x="{(cw - 40) / 2:.1f}" y="0.5" width="40" height="1.5" rx="0.75" fill="{c['rose_hi']}" opacity="0.75"/>

  <!-- Subtle corner registration brackets -->
  <path fill="none" stroke="{c['rose']}" stroke-width="1.2" opacity="0.72" d="
    M {bx} {by + bl} L {bx} {by} L {bx + bl} {by}
    M {bx2 - bl} {by} L {bx2} {by} L {bx2} {by + bl}
    M {bx} {by2 - bl} L {bx} {by2} L {bx + bl} {by2}
    M {bx2 - bl} {by2} L {bx2} {by2} L {bx2} {by2 - bl}"/>

  <!-- Header row: repo name + stars/lang/arrow -->
  <text x="18" y="28" xml:space="preserve"><tspan class="gt">&gt; </tspan><tspan class="name">{esc(pname)}</tspan></text>
  <text x="{cw - 18}" y="28" text-anchor="end" xml:space="preserve"><tspan class="star">★ {pstars}</tspan>{lang_part}<tspan class="arrow">  ↗</tspan></text>

  <line x1="18" y1="38" x2="{cw - 18}" y2="38" stroke="{c['rule']}" stroke-width="1"/>

{chr(10).join(desc_els)}

  <rect width="{cw}" height="{ch}" rx="8" fill="url(#cScan)" pointer-events="none"/>
</svg>
"""


def write_portfolio_svgs(out_dir: Path | str = ".") -> None:
    out_path = Path(out_dir)
    for mode in ("dark", "light"):
        (out_path / f"portfolio_{mode}.svg").write_text(render_portfolio_svg(mode), encoding="utf-8")


def write_project_svgs(projects: list[dict[str, Any]], out_dir: Path | str = ".") -> None:
    proj_dir = Path(out_dir) / "assets" / "projects"
    proj_dir.mkdir(parents=True, exist_ok=True)
    for idx, proj in enumerate(projects[:4]):
        for mode in ("dark", "light"):
            svg = render_project_card_svg(proj, idx, mode=mode)
            (proj_dir / f"p{idx}_{mode}.svg").write_text(svg, encoding="utf-8")


def write_svgs(stats: dict[str, Any], out_dir: Path | str = ".") -> None:
    out_path = Path(out_dir)
    for mode in ("dark", "light"):
        svg = render_profile_svg(stats, mode=mode)
        (out_path / f"{mode}.svg").write_text(svg, encoding="utf-8")
    write_portfolio_svgs(out_path)
    write_project_svgs(stats.get("projects", []), out_path)


def demo_stats() -> dict[str, Any]:
    """Deterministic seed stats used until update.py pulls live GitHub API data."""
    return {
        "repos": 19,
        "contributed": 25,
        "stars": 2,
        "commits": 139,
        "followers": 9,
        "loc_net": 71317,
        "loc_add": 390423,
        "loc_del": 319106,
        "languages": [
            {"name": "Python", "pct": 38},
            {"name": "QML", "pct": 24},
            {"name": "TypeScript", "pct": 14},
            {"name": "Shell", "pct": 12},
            {"name": "Lua", "pct": 7},
            {"name": "Other", "pct": 5},
        ],
        "projects": [
            {"name": "black-metal-plymouth", "url": "https://github.com/zaevotic/black-metal-plymouth", "description": "Obsidian and dusty-rose kinetic-reticle Plymouth boot splash", "stars": 0, "language": "Python"},
            {"name": "virtual-waynitor", "url": "https://github.com/zaevotic/virtual-waynitor", "description": "This thing will let you set-up and utilize a headless monitor on Wayland", "stars": 1, "language": "HTML"},
            {"name": "kyvyrn", "url": "https://github.com/zaevotic/kyvyrn", "description": "This will try and create native like apps for every website", "stars": 0, "language": "TypeScript"},
            {"name": "vigild", "url": "https://github.com/zaevotic/vigild", "description": "Almost as if my old phone is still useful", "stars": 0, "language": "JavaScript"},
        ],
        "recent": [
            {"when": "2h ago", "action": "pushed 3 commits", "target": "black-metal-shell"},
            {"when": "1d ago", "action": "pushed 2 commits", "target": "black-metal-sddm"},
            {"when": "2d ago", "action": "created repo", "target": "black-metal-plymouth"},
            {"when": "3d ago", "action": "pushed 4 commits", "target": "black-metal-refind"},
        ],
        "sync_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    }


if __name__ == "__main__":
    write_svgs(demo_stats(), Path(__file__).resolve().parent)
    print("Generated dark.svg, light.svg, portfolio_*.svg, and assets/projects/p*_{dark,light}.svg")
