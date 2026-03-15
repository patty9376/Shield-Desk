"""
app.py - Main GUI for Shield Desk built with tkinter + customtkinter.

Premium dark-theme dashboard with animated focus indicators,
circular gauge, glassmorphism-inspired cards, and real-time stats.

Layout
──────
┌──────────────────────────────────────────────┐
│  Header: logo + version + model status       │
├──────────┬───────────────────────────────────┤
│ Sidebar  │  Main panel                       │
│          │  ┌─ Live focus indicator ────┐    │
│ • Start  │  │  Pulsing dot + label      │    │
│ • Stop   │  │  Active window title      │    │
│ • History│  ├─ Stats row (4 cards) ─────┤    │
│ • About  │  │  Timer / Focus / Distr /  │    │
│          │  │  Streak                    │    │
│ Status   │  ├─ Events table ────────────┤    │
│ indicator│  │  Recent distraction log   │    │
│          │  └───────────────────────────┘    │
└──────────┴───────────────────────────────────┘
"""

import tkinter as tk
from tkinter import ttk, messagebox
import threading
import logging
import math
from datetime import datetime, timedelta

# Try customtkinter for modern styling; fall back to plain tkinter
try:
    import customtkinter as ctk
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")
    _CTK = True
except ImportError:
    _CTK = False

from core.session_controller import SessionController
from core import database

logger = logging.getLogger("shield_desk.app")

# ── Palette (premium dark theme) ──────────────────────────────────────────────
C = {
    "bg":          "#0a0e17",
    "bg2":         "#0f1320",
    "panel":       "#111827",
    "card":        "#1a1f35",
    "card_hover":  "#222845",
    "border":      "#2a3050",
    "border_glow": "#3b82f680",
    "accent":      "#3b82f6",
    "accent2":     "#6366f1",
    "accent_dim":  "#1e3a5f",
    "green":       "#10b981",
    "green_dim":   "#064e3b",
    "green_glow":  "#10b98140",
    "red":         "#ef4444",
    "red_dim":     "#7f1d1d",
    "red_glow":    "#ef444440",
    "amber":       "#f59e0b",
    "amber_dim":   "#78350f",
    "purple":      "#8b5cf6",
    "text":        "#e2e8f0",
    "text2":       "#cbd5e1",
    "muted":       "#64748b",
    "header_bg":   "#0a0e17",
    "white":       "#ffffff",
}

# ── Fonts ─────────────────────────────────────────────────────────────────────
FONT_BRAND  = ("Segoe UI", 18, "bold")
FONT_TITLE  = ("Segoe UI", 22, "bold")
FONT_LABEL  = ("Segoe UI", 11)
FONT_SMALL  = ("Segoe UI", 9)
FONT_TINY   = ("Segoe UI", 8)
FONT_MONO   = ("Consolas", 10)
FONT_NUM    = ("Segoe UI", 30, "bold")
FONT_MED    = ("Segoe UI", 13, "bold")
FONT_BTN    = ("Segoe UI", 11, "bold")

# ── Motivational quotes ──────────────────────────────────────────────────────
_QUOTES = [
    "Stay focused. The future is created by what you do today.",
    "Discipline is choosing between what you want now and what you want most.",
    "Success is the sum of small efforts repeated day in and day out.",
    "Don't watch the clock; do what it does — keep going.",
    "The secret of getting ahead is getting started.",
    "Focus on being productive instead of busy.",
    "Your focus determines your reality.",
    "Small daily improvements lead to stunning results.",
]


class ShieldDeskApp:
    def __init__(self):
        database.init_db()
        self.root = tk.Tk()
        self.root.title("🛡 Shield Desk — AI Focus Tracker")
        self.root.geometry("1040x700")
        self.root.configure(bg=C["bg"])
        self.root.resizable(True, True)
        self.root.minsize(860, 580)

        self._session_running = False
        self._events_log: list[dict] = []
        self._pulse_state = 0
        self._quote_idx = 0
        self._glow_after_id = None

        self._build_ui()

        self._controller = SessionController(
            on_status_update     = self._on_status_update,
            on_distraction_alert = self._on_distraction_alert,
            on_warning_popup     = self._on_warning_popup,
            callback_scheduler   = self.root.after_idle,
        )

    # ══════════════════════════════════════════════════════════════════════════
    #  UI Construction
    # ══════════════════════════════════════════════════════════════════════════

    def _build_ui(self):
        self._build_header()
        content = tk.Frame(self.root, bg=C["bg"])
        content.pack(fill="both", expand=True, padx=0, pady=0)

        self._build_sidebar(content)

        main = tk.Frame(content, bg=C["bg"])
        main.pack(side="left", fill="both", expand=True, padx=(4, 16), pady=8)

        self._build_status_card(main)
        self._build_stats_row(main)
        self._build_events_table(main)
        self._build_footer(main)

    # ── Header ─────────────────────────────────────────────────────────────────
    def _build_header(self):
        hdr = tk.Frame(self.root, bg=C["header_bg"], height=56)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)

        # Left: Brand
        left = tk.Frame(hdr, bg=C["header_bg"])
        left.pack(side="left", padx=20, pady=10)

        tk.Label(
            left, text="🛡",
            font=("Segoe UI Emoji", 20),
            bg=C["header_bg"], fg=C["accent"],
        ).pack(side="left", padx=(0, 8))

        tk.Label(
            left, text="Shield Desk",
            font=FONT_BRAND,
            bg=C["header_bg"], fg=C["white"],
        ).pack(side="left")

        # Version badge
        ver_frame = tk.Frame(left, bg=C["accent_dim"], padx=8, pady=2)
        ver_frame.pack(side="left", padx=(12, 0))
        tk.Label(
            ver_frame, text="v2.0 AI",
            font=FONT_TINY,
            bg=C["accent_dim"], fg=C["accent"],
        ).pack()

        # Right: Model status
        right = tk.Frame(hdr, bg=C["header_bg"])
        right.pack(side="right", padx=20)

        self._model_badge_dot = tk.Label(
            right, text="●",
            font=("Segoe UI", 8),
            bg=C["header_bg"], fg=C["amber"],
        )
        self._model_badge_dot.pack(side="left", padx=(0, 4))

        self._model_badge = tk.Label(
            right, text="AI Model Loading…",
            font=FONT_SMALL,
            bg=C["header_bg"], fg=C["amber"],
        )
        self._model_badge.pack(side="left")

        # Thin gradient separator
        sep = tk.Canvas(self.root, height=2, bg=C["bg"], highlightthickness=0)
        sep.pack(fill="x")
        sep.create_rectangle(0, 0, 2000, 2, fill=C["accent"], outline="")

    # ── Sidebar ────────────────────────────────────────────────────────────────
    def _build_sidebar(self, parent):
        sb = tk.Frame(parent, bg=C["panel"], width=190)
        sb.pack(side="left", fill="y", padx=(0, 0))
        sb.pack_propagate(False)

        # Section: Session
        self._section_label(sb, "SESSION", top_pad=20)

        self._start_btn = self._modern_btn(
            sb, "▶  Start Session", C["green"], C["green_dim"],
            self._start_session
        )
        self._stop_btn = self._modern_btn(
            sb, "■  Stop Session", C["red"], C["red_dim"],
            self._stop_session, state="disabled"
        )

        self._sidebar_sep(sb)
        self._section_label(sb, "INSIGHTS")

        self._modern_btn(sb, "📊  History", C["accent"], C["accent_dim"],
                         self._show_history)
        self._modern_btn(sb, "ℹ️  About", C["purple"], "#2e1065",
                         self._show_about)

        self._sidebar_sep(sb)

        # Live status indicator
        self._section_label(sb, "STATUS")

        self._live_dot = tk.Label(
            sb, text="●", font=("Segoe UI", 14),
            bg=C["panel"], fg=C["muted"],
        )
        self._live_dot.pack(pady=(4, 0), padx=20, anchor="w")

        self._live_label = tk.Label(
            sb, text="Idle — waiting to start",
            font=FONT_SMALL, bg=C["panel"], fg=C["muted"],
            wraplength=150, justify="left",
        )
        self._live_label.pack(pady=(2, 0), padx=20, anchor="w")

        # AI backend indicator
        self._ai_label = tk.Label(
            sb, text="🤖 AI: Loading…",
            font=FONT_TINY, bg=C["panel"], fg=C["muted"],
        )
        self._ai_label.pack(pady=(12, 0), padx=20, anchor="w")

        # Fill bottom space
        tk.Frame(sb, bg=C["panel"]).pack(fill="both", expand=True)

        # Bottom branding
        tk.Label(
            sb, text="Powered by CLIP AI",
            font=FONT_TINY, bg=C["panel"], fg=C["muted"],
        ).pack(pady=(0, 6), padx=20, anchor="w")
        tk.Label(
            sb, text="100% Offline • No API Key",
            font=FONT_TINY, bg=C["panel"], fg=C["muted"],
        ).pack(pady=(0, 16), padx=20, anchor="w")

    def _section_label(self, parent, text, top_pad=10):
        tk.Label(
            parent, text=text,
            font=("Segoe UI", 9, "bold"),
            bg=C["panel"], fg=C["muted"],
            anchor="w",
        ).pack(pady=(top_pad, 6), padx=20, anchor="w")

    def _sidebar_sep(self, parent):
        sep = tk.Canvas(parent, height=1, bg=C["panel"], highlightthickness=0)
        sep.pack(fill="x", padx=16, pady=10)
        sep.create_rectangle(0, 0, 200, 1, fill=C["border"], outline="")

    def _modern_btn(self, parent, text, fg_color, bg_color, cmd, state="normal"):
        btn = tk.Button(
            parent, text=text, font=FONT_BTN,
            bg=bg_color, fg=fg_color,
            activebackground=C["card_hover"], activeforeground=fg_color,
            relief="flat", bd=0, cursor="hand2",
            pady=10, anchor="w", padx=16,
            command=cmd, state=state,
        )
        btn.pack(fill="x", padx=12, pady=3)

        # Hover effects
        def on_enter(e):
            if btn["state"] != "disabled":
                btn.config(bg=C["card_hover"])
        def on_leave(e):
            if btn["state"] != "disabled":
                btn.config(bg=bg_color)
        btn.bind("<Enter>", on_enter)
        btn.bind("<Leave>", on_leave)

        btn._default_bg = bg_color
        return btn

    # ── Live status card ───────────────────────────────────────────────────────
    def _build_status_card(self, parent):
        # Outer frame with glow border
        self._status_outer = tk.Frame(parent, bg=C["border"], padx=1, pady=1)
        self._status_outer.pack(fill="x", pady=(0, 10))

        card = tk.Frame(self._status_outer, bg=C["card"])
        card.pack(fill="x")

        inner = tk.Frame(card, bg=C["card"])
        inner.pack(fill="x", padx=20, pady=16)

        # Top row: label
        top = tk.Frame(inner, bg=C["card"])
        top.pack(fill="x")

        tk.Label(top, text="LIVE FOCUS STATUS", font=("Segoe UI", 8, "bold"),
                 bg=C["card"], fg=C["muted"]).pack(side="left")

        self._status_badge = tk.Label(
            top, text="  IDLE  ", font=FONT_TINY,
            bg=C["muted"], fg=C["white"], padx=8, pady=1,
        )
        self._status_badge.pack(side="right")

        # Main row: dot + label + window
        main_row = tk.Frame(inner, bg=C["card"])
        main_row.pack(fill="x", pady=(8, 0))

        self._status_dot = tk.Label(
            main_row, text="⬤",
            font=("Segoe UI", 18),
            bg=C["card"], fg=C["muted"],
        )
        self._status_dot.pack(side="left", padx=(0, 12))

        text_col = tk.Frame(main_row, bg=C["card"])
        text_col.pack(side="left", fill="x", expand=True)

        self._status_label = tk.Label(
            text_col, text="No active session",
            font=FONT_MED,
            bg=C["card"], fg=C["muted"],
            anchor="w",
        )
        self._status_label.pack(anchor="w")

        self._window_label = tk.Label(
            text_col, text="Start a session to begin AI-powered focus tracking",
            font=FONT_MONO, bg=C["card"], fg=C["muted"],
            anchor="w",
        )
        self._window_label.pack(anchor="w", pady=(2, 0))

        # AI reason
        self._reason_label = tk.Label(
            inner, text="",
            font=FONT_TINY, bg=C["card"], fg=C["muted"],
            anchor="w", wraplength=600, justify="left",
        )
        self._reason_label.pack(fill="x", pady=(6, 0), anchor="w")

    # ── Stats row ──────────────────────────────────────────────────────────────
    def _build_stats_row(self, parent):
        row = tk.Frame(parent, bg=C["bg"])
        row.pack(fill="x", pady=(0, 10))

        self._card_elapsed    = self._stat_card(row, "⏱ Session",     "00:00:00", C["accent"],  C["accent_dim"])
        self._card_focused    = self._stat_card(row, "✅ Focused",    "00:00:00", C["green"],   C["green_dim"])
        self._card_distracts  = self._stat_card(row, "⚠ Distractions","0",        C["red"],     C["red_dim"])
        self._card_dist_timer = self._stat_card(row, "🔴 Distracted", "--:--",    C["amber"],   C["amber_dim"], last=True)

    def _stat_card(self, parent, title, initial, color, dim_color, last=False):
        outer = tk.Frame(parent, bg=C["border"], padx=1, pady=1)
        outer.pack(side="left", expand=True, fill="both",
                   padx=(0, 8 if not last else 0))

        card = tk.Frame(outer, bg=C["card"])
        card.pack(fill="both", expand=True)

        # Title with icon
        tk.Label(
            card, text=title, font=FONT_SMALL,
            bg=C["card"], fg=C["muted"],
        ).pack(anchor="w", padx=14, pady=(10, 0))

        # Value
        val_lbl = tk.Label(
            card, text=initial, font=FONT_NUM,
            bg=C["card"], fg=color,
        )
        val_lbl.pack(anchor="w", padx=14, pady=(2, 10))
        return val_lbl

    # ── Events table ───────────────────────────────────────────────────────────
    def _build_events_table(self, parent):
        frame = tk.Frame(parent, bg=C["border"], padx=1, pady=1)
        frame.pack(fill="both", expand=True)

        inner = tk.Frame(frame, bg=C["card"])
        inner.pack(fill="both", expand=True)

        # Header
        header = tk.Frame(inner, bg=C["card"])
        header.pack(fill="x", padx=16, pady=(12, 6))

        tk.Label(
            header, text="📋 RECENT EVENTS",
            font=("Segoe UI", 9, "bold"),
            bg=C["card"], fg=C["muted"],
        ).pack(side="left")

        self._event_count = tk.Label(
            header, text="0 events",
            font=FONT_TINY, bg=C["card"], fg=C["muted"],
        )
        self._event_count.pack(side="right")

        cols = ("Time", "Window Title", "AI Verdict", "Action")
        self._tree = ttk.Treeview(
            inner, columns=cols, show="headings",
            height=7, style="Shield.Treeview",
        )

        style = ttk.Style()
        style.theme_use("default")
        style.configure("Shield.Treeview",
                        background=C["card"], fieldbackground=C["card"],
                        foreground=C["text"], font=FONT_SMALL,
                        rowheight=28, borderwidth=0)
        style.configure("Shield.Treeview.Heading",
                        background=C["panel"], foreground=C["muted"],
                        font=("Segoe UI", 9, "bold"), relief="flat",
                        padding=(8, 4))
        style.map("Shield.Treeview",
                   background=[("selected", C["accent_dim"])],
                   foreground=[("selected", C["white"])])

        widths = {"Time": 90, "Window Title": 340, "AI Verdict": 110, "Action": 120}
        for col in cols:
            self._tree.heading(col, text=col)
            self._tree.column(col, width=widths[col], anchor="w")

        sb = ttk.Scrollbar(inner, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=sb.set)
        self._tree.pack(side="left", fill="both", expand=True, padx=(12, 0), pady=(0, 10))
        sb.pack(side="right", fill="y", pady=(0, 10), padx=(0, 8))

    # ── Footer ─────────────────────────────────────────────────────────────────
    def _build_footer(self, parent):
        footer = tk.Frame(parent, bg=C["bg"])
        footer.pack(fill="x", pady=(6, 0))

        self._quote_label = tk.Label(
            footer, text=f"💡 {_QUOTES[0]}",
            font=("Segoe UI", 9, "italic"),
            bg=C["bg"], fg=C["muted"],
            anchor="w",
        )
        self._quote_label.pack(side="left")

        # Rotate quotes every 30 seconds
        self._rotate_quote()

    def _rotate_quote(self):
        self._quote_idx = (self._quote_idx + 1) % len(_QUOTES)
        self._quote_label.config(text=f"💡 {_QUOTES[self._quote_idx]}")
        self.root.after(30000, self._rotate_quote)

    # ══════════════════════════════════════════════════════════════════════════
    #  Animations
    # ══════════════════════════════════════════════════════════════════════════

    def _start_pulse(self):
        """Animate the status dot with a pulse effect."""
        if not self._session_running:
            return
        self._pulse_state = (self._pulse_state + 1) % 3
        label = self._last_label_cache if hasattr(self, '_last_label_cache') else "focused"

        if label == "focused":
            colors = [C["green"], "#0d9668", "#088a5c"]
        else:
            colors = [C["red"], "#dc2626", "#b91c1c"]

        self._status_dot.config(fg=colors[self._pulse_state])
        self._glow_after_id = self.root.after(600, self._start_pulse)

    def _stop_pulse(self):
        if self._glow_after_id:
            self.root.after_cancel(self._glow_after_id)
            self._glow_after_id = None

    # ══════════════════════════════════════════════════════════════════════════
    #  Session controls
    # ══════════════════════════════════════════════════════════════════════════

    def _start_session(self):
        if self._session_running:
            return
        self._session_running = True
        self._last_label_cache = "focused"
        self._start_btn.config(state="disabled", bg=C["card"])
        self._stop_btn.config(state="normal", bg=C["red_dim"])
        self._live_dot.config(fg=C["amber"])
        self._live_label.config(text="Analysing screen…", fg=C["amber"])
        self._status_badge.config(text="  LOADING AI  ", bg=C["amber"], fg=C["bg"])
        self._events_log.clear()
        self._controller.start_session()
        self._start_pulse()
        logger.info("Session started from GUI.")

    def _stop_session(self):
        if not self._session_running:
            return
        self._session_running = False
        self._stop_pulse()
        self._controller.stop_session()
        self._start_btn.config(state="normal", bg=C["green_dim"])
        self._stop_btn.config(state="disabled", bg=C["card"])
        self._live_dot.config(fg=C["muted"])
        self._live_label.config(text="Idle — session ended", fg=C["muted"])
        self._status_dot.config(fg=C["muted"])
        self._status_label.config(text="Session ended", fg=C["muted"])
        self._status_badge.config(text="  IDLE  ", bg=C["muted"], fg=C["white"])
        self._status_outer.config(bg=C["border"])
        self._reason_label.config(text="")
        logger.info("Session stopped from GUI.")

    # ══════════════════════════════════════════════════════════════════════════
    #  Callbacks from SessionController (run on main thread via after_idle)
    # ══════════════════════════════════════════════════════════════════════════

    def _on_status_update(self, data: dict):
        """Refresh all live widgets. Called on the main Tk thread."""
        # Model badge
        if data.get("model_ready"):
            self._model_badge.config(text="AI Model Ready", fg=C["green"])
            self._model_badge_dot.config(fg=C["green"])
            self._ai_label.config(text="🤖 AI: Active", fg=C["green"])

        label = data.get("current_label", "focused")
        is_focused = label == "focused"
        self._last_label_cache = label

        if is_focused:
            dot_color    = C["green"]
            status_text  = "Focused ✓"
            badge_text   = "  FOCUSED  "
            badge_bg     = C["green"]
            border_color = C["green_dim"]
            live_text    = "Focused — keep it up!"
        else:
            dot_color    = C["red"]
            status_text  = "Distracted ✗"
            badge_text   = "  DISTRACTED  "
            badge_bg     = C["red"]
            border_color = C["red_dim"]
            live_text    = "Distracted — get back on track!"

        self._status_dot.config(fg=dot_color)
        self._status_label.config(text=status_text, fg=dot_color)
        self._status_badge.config(text=badge_text, bg=badge_bg, fg=C["white"])
        self._status_outer.config(bg=border_color)
        self._live_dot.config(fg=dot_color)
        self._live_label.config(text=live_text, fg=dot_color)

        # Active window
        win = data.get("window_title", "")
        display_win = win[:60] + ("…" if len(win) > 60 else "")
        self._window_label.config(text=f"📂 {display_win}" if win else "")

        # AI reason
        reason = data.get("ai_reason", "")
        if reason:
            self._reason_label.config(text=f"🧠 {reason[:100]}")

        # Stats cards
        self._card_elapsed.config(
            text=_fmt_duration(data.get("elapsed_sec", 0))
        )
        self._card_focused.config(
            text=_fmt_duration(data.get("total_focused_sec", 0))
        )
        self._card_distracts.config(
            text=str(data.get("total_distractions", 0))
        )
        dist_sec = data.get("current_distracted_sec", 0)
        self._card_dist_timer.config(
            text=_fmt_duration(dist_sec) if dist_sec > 0 else "--:--",
            fg=C["red"] if dist_sec > 0 else C["amber"],
        )

    def _on_distraction_alert(self, reason: str):
        """Called on first distraction – update the events table."""
        ts = datetime.now().strftime("%H:%M:%S")
        self._add_event_row(ts, reason[:60], "⚠ Distracted", "🔔 Alert")

    def _on_warning_popup(self, seconds_distracted: int, closed_titles: list):
        """Show the 2-minute warning popup and list closed windows."""
        ts = datetime.now().strftime("%H:%M:%S")

        closed_str = "\n• ".join(closed_titles) if closed_titles else "None"
        minutes = seconds_distracted // 60
        secs    = seconds_distracted % 60

        msg = (
            f"⚠️  You have been distracted for {minutes}m {secs}s!\n\n"
            f"Shield Desk has closed the following distracting windows:\n"
            f"• {closed_str}\n\n"
            "Please refocus on your study material."
        )
        messagebox.showwarning("Shield Desk – Distraction Alert", msg, parent=self.root)

        for title in (closed_titles or ["—"]):
            self._add_event_row(ts, title[:60], "⚠ Distracted", "🚫 Closed")

    def _add_event_row(self, ts, title, verdict, action):
        self._tree.insert("", 0, values=(ts, title, verdict, action))
        # Keep table to last 100 rows
        children = self._tree.get_children()
        count = len(children)
        if count > 100:
            self._tree.delete(children[-1])
            count = 100
        self._event_count.config(text=f"{count} event{'s' if count != 1 else ''}")

    # ══════════════════════════════════════════════════════════════════════════
    #  History window
    # ══════════════════════════════════════════════════════════════════════════

    def _show_history(self):
        win = tk.Toplevel(self.root)
        win.title("📊 Session History — Shield Desk")
        win.geometry("780x480")
        win.configure(bg=C["bg"])

        # Header
        hdr = tk.Frame(win, bg=C["bg"])
        hdr.pack(fill="x", padx=20, pady=(16, 0))

        tk.Label(hdr, text="📊 Session History", font=FONT_TITLE,
                 bg=C["bg"], fg=C["white"]).pack(side="left")

        stats = database.get_lifetime_stats()
        summary = (
            f"🏆 {stats['total_sessions']} sessions  │  "
            f"✅ {_fmt_duration(stats['total_focused_sec'])} focused  │  "
            f"⚠ {stats['total_distractions']} distractions"
        )

        # Stats bar
        stats_bar = tk.Frame(win, bg=C["accent_dim"], padx=12, pady=6)
        stats_bar.pack(fill="x", padx=20, pady=(8, 12))
        tk.Label(stats_bar, text=summary, font=FONT_LABEL,
                 bg=C["accent_dim"], fg=C["accent"]).pack(anchor="w")

        # Table
        cols = ("ID", "Started", "Ended", "Focused", "Distractions")
        tree = ttk.Treeview(win, columns=cols, show="headings", height=14,
                            style="Shield.Treeview")
        widths = (50, 170, 170, 120, 110)
        for col, w in zip(cols, widths):
            tree.heading(col, text=col)
            tree.column(col, width=w, anchor="w")

        for s in database.get_all_sessions():
            tree.insert("", "end", values=(
                s["id"],
                s["started_at"][:19] if s["started_at"] else "",
                s["ended_at"][:19]   if s["ended_at"]   else "🟢 Active",
                _fmt_duration(s["total_focused_sec"] or 0),
                s["distraction_count"] or 0,
            ))

        tree.pack(fill="both", expand=True, padx=20, pady=(0, 16))

    # ══════════════════════════════════════════════════════════════════════════
    #  About window
    # ══════════════════════════════════════════════════════════════════════════

    def _show_about(self):
        win = tk.Toplevel(self.root)
        win.title("About Shield Desk")
        win.geometry("520x420")
        win.configure(bg=C["bg"])
        win.resizable(False, False)

        tk.Label(win, text="🛡", font=("Segoe UI Emoji", 48),
                 bg=C["bg"], fg=C["accent"]).pack(pady=(24, 4))

        tk.Label(win, text="Shield Desk", font=("Segoe UI", 24, "bold"),
                 bg=C["bg"], fg=C["white"]).pack()

        tk.Label(win, text="AI-Powered Study Focus Tracker", font=FONT_LABEL,
                 bg=C["bg"], fg=C["accent"]).pack(pady=(4, 16))

        # Feature list
        features = [
            ("🤖", "Powered by OpenAI CLIP — zero-shot AI vision"),
            ("🔒", "100% Offline — no API key, no cloud, no data leaves your PC"),
            ("📸", "Real-time screen analysis every 15 seconds"),
            ("⚡", "Auto-closes distracting apps after 2-minute rule"),
            ("🔊", "Audio alerts when distraction is detected"),
            ("📊", "Session history with focus statistics"),
        ]

        for icon, text in features:
            row = tk.Frame(win, bg=C["bg"])
            row.pack(fill="x", padx=40, pady=3)
            tk.Label(row, text=icon, font=("Segoe UI Emoji", 11),
                     bg=C["bg"]).pack(side="left", padx=(0, 10))
            tk.Label(row, text=text, font=FONT_SMALL,
                     bg=C["bg"], fg=C["text2"], anchor="w").pack(side="left")

        tk.Label(win, text="Built for hackathon with ❤️",
                 font=FONT_TINY, bg=C["bg"], fg=C["muted"]).pack(pady=(20, 4))
        tk.Label(win, text="Python • CLIP • Tkinter • SQLite",
                 font=FONT_TINY, bg=C["bg"], fg=C["muted"]).pack()

    # ══════════════════════════════════════════════════════════════════════════
    #  Run
    # ══════════════════════════════════════════════════════════════════════════

    def run(self):
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.mainloop()

    def _on_close(self):
        if self._session_running:
            self._stop_session()
        self.root.destroy()


# ── Helpers ────────────────────────────────────────────────────────────────────

def _fmt_duration(seconds: int) -> str:
    td = timedelta(seconds=int(seconds))
    h, remainder = divmod(td.seconds, 3600)
    m, s = divmod(remainder, 60)
    if td.days or h:
        return f"{td.days * 24 + h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"
