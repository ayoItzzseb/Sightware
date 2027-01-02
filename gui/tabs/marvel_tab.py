"""Marvel Rivals reference and team-builder tab.

This initial integration is offline-first: it uses the bundled hero roster and
local saved teams. It does not read game memory, connect to player accounts, or
make external API requests.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

import marvel_rivals as marvel
from ..theme import (BG, BG_RAISED, CARD, LINE, PURPLE, RED,
                     TEAL, TEXT, TEXT_DIM, TEXT_FAINT)
from ..widgets import ScrollFrame, StatCard, section_title


_ROLE_COLORS = {
    "Vanguard": PURPLE,
    "Duelist": RED,
    "Strategist": TEAL,
}
_ROLE_HINTS = {
    "Vanguard": "Frontline and space-control role",
    "Duelist": "Damage-focused role",
    "Strategist": "Healing and team-utility role",
}


class MarvelRivalsTab(tk.Frame):
    """Offline Marvel Rivals hero reference and six-player team builder."""

    def __init__(self, master, app):
        super().__init__(master, bg=BG)
        self.app = app
        self.heroes = marvel.list_heroes()
        self._hero_by_id = {hero["id"]: hero for hero in self.heroes}
        self._active_page = "overview"
        self._team_ids: list[str] = []
        self._editing_team_id: str | None = None
        self._saved_team_rows: list[dict] = []
        self._team_source_ids: list[str] = []

        self._build_header()
        self._build_page_switcher()
        self._page_host = tk.Frame(self, bg=BG)
        self._page_host.pack(fill="both", expand=True)

        self._pages: dict[str, tk.Frame] = {}
        self._build_overview()
        self._build_heroes()
        self._build_team_ups()
        self._build_team_builder()
        self.show_page("overview")

    def _build_header(self) -> None:
        top = tk.Frame(self, bg=BG)
        top.pack(fill="x", padx=18, pady=(14, 8))
        mark = tk.Frame(top, bg=PURPLE, width=4)
        mark.pack(side="left", fill="y", padx=(0, 10))
        text = tk.Frame(top, bg=BG)
        text.pack(side="left", fill="x", expand=True)
        tk.Label(text, text="MARVEL RIVALS", bg=BG, fg=TEXT,
                 font=("Segoe UI", 16, "bold")).pack(anchor="w")
        tk.Label(text, text="HERO REFERENCE  ·  TEAM WORKSPACE",
                 bg=BG, fg=PURPLE, font=("Segoe UI", 8, "bold")).pack(anchor="w")
        tk.Label(top, text="OFFLINE", bg="#202034", fg="#B7A7FF",
                 padx=10, pady=5, font=("Segoe UI", 8, "bold")).pack(side="right")

    def _build_page_switcher(self) -> None:
        bar = tk.Frame(self, bg=BG_RAISED, highlightbackground=LINE,
                       highlightthickness=1)
        bar.pack(fill="x", padx=18, pady=(0, 8))
        self._page_buttons: dict[str, ttk.Button] = {}
        for key, label in (
            ("overview", "Overview"),
            ("heroes", "Heroes"),
            ("team_ups", "Team-Ups"),
            ("team_builder", "Team Builder"),
        ):
            button = ttk.Button(
                bar, text=label, style="Ghost.TButton",
                command=lambda page=key: self.show_page(page))
            button.pack(side="left", padx=4, pady=4)
            self._page_buttons[key] = button

    def show_page(self, key: str) -> None:
        if key not in self._pages:
            return
        self._active_page = key
        for page_key, frame in self._pages.items():
            if page_key == key:
                frame.pack(fill="both", expand=True)
            else:
                frame.pack_forget()
        for page_key, button in self._page_buttons.items():
            button.configure(
                style="Accent.TButton" if page_key == key else "Ghost.TButton")
        if key == "team_builder":
            self._refresh_saved_teams()

    def _register_page(self, key: str) -> tk.Frame:
        page = tk.Frame(self._page_host, bg=BG)
        self._pages[key] = page
        return page

    @staticmethod
    def _panel(parent, *, padx: int = 12, pady: int = 10) -> tk.Frame:
        return tk.Frame(parent, bg=CARD, highlightbackground=LINE,
                        highlightthickness=1, padx=padx, pady=pady)

    @staticmethod
    def _role_text(hero: dict) -> str:
        roles = hero.get("roles") or []
        return " / ".join(roles) if roles else "Role not listed"

    @staticmethod
    def _role_color(hero: dict) -> str:
        roles = hero.get("roles") or []
        if len(roles) > 1:
            return PURPLE
        return _ROLE_COLORS.get(roles[0], TEXT_DIM) if roles else TEXT_DIM

    def _build_overview(self) -> None:
        page = self._register_page("overview")
        scroll = ScrollFrame(page, bg=BG)
        scroll.pack(fill="both", expand=True)
        body = scroll.inner

        intro = self._panel(body, padx=18, pady=16)
        intro.pack(fill="x", padx=18, pady=(8, 10))
        tk.Label(intro, text="Your Marvel Rivals workspace",
                 bg=CARD, fg=TEXT, font=("Segoe UI", 15, "bold")).pack(anchor="w")
        tk.Label(
            intro,
            text=("Browse the current hero roster, inspect role information, "
                  "and build or save six-hero team compositions. This first "
                  "release works locally and does not require an account or API key."),
            bg=CARD, fg=TEXT_DIM, font=("Segoe UI", 9),
            justify="left", wraplength=940
        ).pack(anchor="w", pady=(5, 0))

        summary = marvel.catalog_info()
        stats = tk.Frame(body, bg=BG)
        stats.pack(fill="x", padx=18, pady=(0, 10))
        for title, value, sub in (
            ("Heroes", str(summary["hero_count"]), summary["snapshot"]),
            ("Team-Ups", str(summary["team_up_count"]), "Season 11.5 pairings"),
            ("Team size", "6", "Saved locally on this PC"),
        ):
            item = StatCard(stats, title, value, sub, bg=CARD)
            item.pack(side="left", fill="x", expand=True, padx=(0, 8))

        section_title(body, "Available now", bg=BG).pack(
            anchor="w", padx=20, pady=(8, 5))
        features = tk.Frame(body, bg=BG)
        features.pack(fill="x", padx=18)
        for column, (title, description, page_key, button_label) in enumerate((
            ("Hero reference",
             "Search all bundled heroes and filter by their in-game role.",
             "heroes", "Browse heroes"),
            ("Team builder",
             "Build a six-hero composition, then save and reload your teams.",
             "team_builder", "Build a team"),
            ("Team-Up planner",
             "Browse all pairings and see which ones your six-hero lineup makes available.",
             "team_ups", "Browse Team-Ups"),
        )):
            tile = self._panel(features, padx=14, pady=12)
            tile.grid(row=0, column=column, sticky="nsew",
                      padx=(0, 8 if column < 2 else 0))
            tk.Label(tile, text=title, bg=CARD, fg=TEXT,
                     font=("Segoe UI", 11, "bold")).pack(anchor="w")
            tk.Label(tile, text=description, bg=CARD, fg=TEXT_DIM,
                     font=("Segoe UI", 9), justify="left",
                     wraplength=360).pack(anchor="w", pady=(4, 10))
            ttk.Button(tile, text=button_label, style="Accent.TButton",
                       command=lambda target=page_key: self.show_page(target)
                       ).pack(anchor="w")
        for column in range(3):
            features.grid_columnconfigure(column, weight=1)

        section_title(body, "Not connected in this phase", bg=BG).pack(
            anchor="w", padx=20, pady=(18, 5))
        future = self._panel(body, padx=14, pady=12)
        future.pack(fill="x", padx=18, pady=(0, 14))
        tk.Label(
            future,
            text=("Player profiles, competitive statistics, match history and "
                  "live match events are not enabled yet. They will only be "
                  "added after a supported data source, its terms, and secure "
                  "credential handling have been verified."),
            bg=CARD, fg=TEXT_DIM, font=("Segoe UI", 9),
            justify="left", wraplength=940
        ).pack(anchor="w")

        note = tk.Label(
            body,
            text=("Roster snapshot: Season 11.5 · verified 2 January 2027. "
                  "The catalog is a community reference, not an official game service."),
            bg=BG, fg=TEXT_FAINT, font=("Segoe UI", 8))
        note.pack(anchor="w", padx=20, pady=(0, 14))

    def _build_heroes(self) -> None:
        page = self._register_page("heroes")
        controls = tk.Frame(page, bg=BG)
        controls.pack(fill="x", padx=18, pady=(8, 6))

        tk.Label(controls, text="Search", bg=BG, fg=TEXT_FAINT,
                 font=("Segoe UI", 8, "bold")).pack(side="left")
        self._hero_search = tk.StringVar()
        search = ttk.Entry(controls, textvariable=self._hero_search, width=32)
        search.pack(side="left", padx=(8, 14))
        tk.Label(controls, text="ROLE", bg=BG, fg=TEXT_FAINT,
                 font=("Segoe UI", 8, "bold")).pack(side="left")
        self._hero_role = tk.StringVar(value="All")
        role_filter = ttk.Combobox(
            controls, textvariable=self._hero_role, state="readonly",
            width=16, values=("All", "Vanguard", "Duelist", "Strategist"))
        role_filter.pack(side="left", padx=8)

        self._hero_count = tk.Label(controls, text="", bg=BG, fg=TEXT_DIM,
                                    font=("Segoe UI", 8))
        self._hero_count.pack(side="right")

        self._hero_detail = self._panel(page, padx=14, pady=9)
        self._hero_detail.pack(fill="x", padx=18, pady=(0, 8))
        detail_body = tk.Frame(self._hero_detail, bg=CARD)
        detail_body.pack(fill="x")
        detail_text = tk.Frame(detail_body, bg=CARD)
        detail_text.pack(side="left", fill="both", expand=True)
        self._hero_detail_title = tk.Label(
            detail_text, text="Select a hero",
            bg=CARD, fg=TEXT, font=("Segoe UI", 11, "bold"))
        self._hero_detail_title.pack(anchor="w")
        self._hero_detail_roles = tk.Label(
            detail_text, text="Choose a card below to view its role information.",
            bg=CARD, fg=TEXT_DIM, font=("Segoe UI", 9))
        self._hero_detail_roles.pack(anchor="w", pady=(3, 0))
        self._hero_detail_summary = tk.Label(
            detail_text, text="Hero overview will appear here.",
            bg=CARD, fg=TEXT, font=("Segoe UI", 9),
            justify="left", anchor="w", wraplength=560)
        self._hero_detail_summary.pack(anchor="w", pady=(7, 4))
        self._hero_detail_focus = tk.Label(
            detail_text, text="Kit focus: —",
            bg=CARD, fg=PURPLE, font=("Segoe UI", 8, "bold"),
            justify="left", anchor="w", wraplength=560)
        self._hero_detail_focus.pack(anchor="w")

        teamup_side = tk.Frame(detail_body, bg=CARD)
        teamup_side.pack(side="right", fill="y", padx=(18, 0))
        section_title(teamup_side, "Team-Up options", bg=CARD).pack(anchor="w")
        self._hero_detail_teamups = tk.Listbox(
            teamup_side, height=4, width=39, bg=BG_RAISED, fg=TEXT,
            selectbackground=PURPLE, selectforeground="#FFFFFF",
            highlightthickness=1, highlightbackground=LINE,
            relief="flat", exportselection=False,
            font=("Segoe UI", 8))
        self._hero_detail_teamups.pack(fill="x", pady=(4, 5))
        self._hero_detail_teamups.bind(
            "<Double-Button-1>", lambda _event: self._browse_hero_teamup())
        ttk.Button(
            teamup_side, text="Open selected pairing",
            style="Ghost.TButton", command=self._browse_hero_teamup
        ).pack(anchor="w")
        ttk.Button(
            teamup_side, text="Browse all for this hero",
            style="Ghost.TButton", command=self._browse_all_hero_teamups
        ).pack(anchor="w", pady=(4, 0))

        self._hero_scroll = ScrollFrame(page, bg=BG)
        self._hero_scroll.pack(fill="both", expand=True, padx=18, pady=(0, 12))
        self._hero_grid = self._hero_scroll.inner
        for col in range(3):
            self._hero_grid.grid_columnconfigure(col, weight=1, uniform="hero")
        self._hero_search.trace_add("write", lambda *_: self._render_hero_grid())
        role_filter.bind("<<ComboboxSelected>>",
                         lambda _event: self._render_hero_grid())
        self._render_hero_grid()

    def _render_hero_grid(self) -> None:
        for child in self._hero_grid.winfo_children():
            child.destroy()
        role = self._hero_role.get()
        matches = marvel.search_heroes(self._hero_search.get(), role)
        self._hero_count.configure(text=f"{len(matches)} HEROES")
        if not matches:
            tk.Label(self._hero_grid, text="No heroes match these filters.",
                     bg=BG, fg=TEXT_DIM, font=("Segoe UI", 10)
                     ).grid(row=0, column=0, sticky="w", padx=8, pady=14)
            return
        for index, hero in enumerate(matches):
            row, col = divmod(index, 3)
            tile = self._panel(self._hero_grid, padx=12, pady=9)
            tile.grid(row=row, column=col, sticky="nsew", padx=5, pady=5)
            tk.Label(tile, text=hero["name"], bg=CARD, fg=TEXT,
                     font=("Segoe UI", 10, "bold")).pack(anchor="w")
            role_label = tk.Label(
                tile, text=self._role_text(hero), bg=CARD,
                fg=self._role_color(hero), font=("Segoe UI", 8, "bold"))
            role_label.pack(anchor="w", pady=(3, 6))
            ttk.Button(
                tile, text="View details", style="Ghost.TButton",
                command=lambda entry=hero: self._show_hero_details(entry)
            ).pack(anchor="w")

    def _show_hero_details(self, hero: dict) -> None:
        profile = marvel.get_hero_profile(hero["id"])
        if profile is None:
            self._hero_detail_title.configure(text=hero["name"])
            self._hero_detail_roles.configure(text="Profile data is unavailable.")
            self._hero_detail_summary.configure(text="")
            self._hero_detail_focus.configure(text="Kit focus: —")
            self._hero_detail_teamups.delete(0, "end")
            self._hero_detail_teamups.insert("end", "No profile data.")
            self._hero_detail_teamup_rows = []
            return

        self._selected_hero_profile = profile
        self._hero_detail_title.configure(text=profile["name"])
        roles = profile["roles"]
        if len(roles) > 1:
            role_line = "Flexible role selection across all three roles."
        else:
            role_line = _ROLE_HINTS.get(roles[0], "Hero role reference.")
        self._hero_detail_roles.configure(
            text=f"{role_line}  ·  Role: {self._role_text(profile)}")
        self._hero_detail_summary.configure(text=profile["summary"])
        labels = [tag.replace("-", " ").title() for tag in profile["focus_tags"]]
        self._hero_detail_focus.configure(text="Kit focus: " + "  ·  ".join(labels))

        self._hero_detail_teamups.delete(0, "end")
        self._hero_detail_teamup_rows = profile["team_ups"]
        if not self._hero_detail_teamup_rows:
            self._hero_detail_teamups.insert("end", "No Team-Up options listed.")
        else:
            for item in self._hero_detail_teamup_rows:
                self._hero_detail_teamups.insert(
                    "end", f"{item['name']}  ·  with {item['partner_name']}")
            self._hero_detail_teamups.selection_set(0)

    def _browse_hero_teamup(self) -> None:
        selection = self._hero_detail_teamups.curselection()
        if not selection or not getattr(self, "_hero_detail_teamup_rows", None):
            return
        item = self._hero_detail_teamup_rows[selection[0]]
        self._teamup_hero_filter.set("All heroes")
        self._teamup_search.set(item["name"])
        self.show_page("team_ups")
        self._render_teamup_list()

    def _browse_all_hero_teamups(self) -> None:
        profile = getattr(self, "_selected_hero_profile", None)
        if not profile:
            return
        self._teamup_search.set("")
        self._teamup_hero_filter.set(profile["name"])
        self.show_page("team_ups")
        self._render_teamup_list()

    def _build_team_ups(self) -> None:
        page = self._register_page("team_ups")
        controls = tk.Frame(page, bg=BG)
        controls.pack(fill="x", padx=18, pady=(8, 8))

        tk.Label(controls, text="SEARCH", bg=BG, fg=TEXT_FAINT,
                 font=("Segoe UI", 8, "bold")).pack(side="left")
        self._teamup_search = tk.StringVar()
        ttk.Entry(controls, textvariable=self._teamup_search, width=30).pack(
            side="left", padx=(8, 14))

        tk.Label(controls, text="HERO", bg=BG, fg=TEXT_FAINT,
                 font=("Segoe UI", 8, "bold")).pack(side="left")
        self._teamup_hero_filter = tk.StringVar(value="All heroes")
        hero_names = ["All heroes"] + [hero["name"] for hero in self.heroes]
        hero_filter = ttk.Combobox(
            controls, textvariable=self._teamup_hero_filter,
            state="readonly", width=22, values=hero_names)
        hero_filter.pack(side="left", padx=8)

        self._teamup_count = tk.Label(
            controls, text="", bg=BG, fg=TEXT_DIM,
            font=("Segoe UI", 8))
        self._teamup_count.pack(side="right")

        columns = tk.Frame(page, bg=BG)
        columns.pack(fill="both", expand=True, padx=18, pady=(0, 12))
        columns.grid_columnconfigure(0, weight=3)
        columns.grid_columnconfigure(1, weight=2)
        columns.grid_rowconfigure(0, weight=1)

        listing = self._panel(columns, padx=10, pady=10)
        listing.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        detail = self._panel(columns, padx=14, pady=12)
        detail.grid(row=0, column=1, sticky="nsew", padx=(7, 0))

        section_title(listing, "Season 11.5 Team-Ups", bg=CARD).pack(anchor="w")
        self._teamup_list = tk.Listbox(
            listing, height=20, bg=BG_RAISED, fg=TEXT,
            selectbackground=PURPLE, selectforeground="#FFFFFF",
            highlightthickness=1, highlightbackground=LINE,
            relief="flat", exportselection=False,
            font=("Segoe UI", 9))
        self._teamup_list.pack(fill="both", expand=True, pady=(8, 0))
        self._teamup_list.bind("<<ListboxSelect>>", self._show_teamup_details)

        section_title(detail, "Pairing details", bg=CARD).pack(anchor="w")
        self._teamup_detail_title = tk.Label(
            detail, text="Select a Team-Up", bg=CARD, fg=TEXT,
            font=("Segoe UI", 13, "bold"), wraplength=320, justify="left")
        self._teamup_detail_title.pack(anchor="w", pady=(8, 12))
        self._teamup_detail_hero = tk.Label(
            detail, text="Hero receiving the Team-Up: —", bg=CARD,
            fg=TEXT_DIM, font=("Segoe UI", 9), justify="left",
            wraplength=320)
        self._teamup_detail_hero.pack(anchor="w", pady=(0, 8))
        self._teamup_detail_partner = tk.Label(
            detail, text="Required partner: —", bg=CARD,
            fg=TEXT_DIM, font=("Segoe UI", 9), justify="left",
            wraplength=320)
        self._teamup_detail_partner.pack(anchor="w", pady=(0, 8))
        self._teamup_detail_note = tk.Label(
            detail,
            text=("Selecting both heroes makes this pairing available. "
                  "Choose the Team-Up loadout in-game to equip it."),
            bg=CARD, fg=TEXT_FAINT, font=("Segoe UI", 8),
            justify="left", wraplength=320)
        self._teamup_detail_note.pack(anchor="w", pady=(8, 0))

        self._teamup_search.trace_add(
            "write", lambda *_: self._render_teamup_list())
        hero_filter.bind(
            "<<ComboboxSelected>>", lambda _event: self._render_teamup_list())
        self._render_teamup_list()

    def _render_teamup_list(self) -> None:
        chosen_name = self._teamup_hero_filter.get()
        chosen_id = "All"
        if chosen_name != "All heroes":
            chosen_id = next(
                (hero["id"] for hero in self.heroes
                 if hero["name"] == chosen_name), "")
        matches = marvel.search_team_ups(self._teamup_search.get(), chosen_id)
        self._teamup_source_rows = matches
        self._teamup_list.delete(0, "end")
        for item in matches:
            hero = self._hero_by_id[item["hero_id"]]["name"]
            partner = self._hero_by_id[item["partner_id"]]["name"]
            self._teamup_list.insert(
                "end", f"{item['name']}  ·  {hero} + {partner}")
        self._teamup_count.configure(text=f"{len(matches)} / 112 TEAM-UPS")
        if matches:
            self._teamup_list.selection_clear(0, "end")
            self._teamup_list.selection_set(0)
            self._show_teamup_details()
        else:
            self._teamup_detail_title.configure(text="No matching Team-Ups")
            self._teamup_detail_hero.configure(text="Hero receiving the Team-Up: —")
            self._teamup_detail_partner.configure(text="Required partner: —")

    def _show_teamup_details(self, _event=None) -> None:
        selection = self._teamup_list.curselection()
        if not selection:
            return
        item = self._teamup_source_rows[selection[0]]
        hero = self._hero_by_id[item["hero_id"]]["name"]
        partner = self._hero_by_id[item["partner_id"]]["name"]
        self._teamup_detail_title.configure(text=item["name"])
        self._teamup_detail_hero.configure(
            text=f"Hero receiving the Team-Up: {hero}")
        self._teamup_detail_partner.configure(
            text=f"Required partner: {partner}")

    def _build_team_builder(self) -> None:
        page = self._register_page("team_builder")
        scroll = ScrollFrame(page, bg=BG)
        scroll.pack(fill="both", expand=True)
        body = scroll.inner

        heading = tk.Frame(body, bg=BG)
        heading.pack(fill="x", padx=18, pady=(8, 8))
        tk.Label(heading, text="TEAM BUILDER", bg=BG, fg=TEXT,
                 font=("Segoe UI", 12, "bold")).pack(anchor="w")
        tk.Label(
            heading,
            text="Choose up to six unique heroes. Saved compositions stay on this PC.",
            bg=BG, fg=TEXT_DIM, font=("Segoe UI", 9)
        ).pack(anchor="w", pady=(3, 0))

        columns = tk.Frame(body, bg=BG)
        columns.pack(fill="both", expand=True, padx=18, pady=(0, 12))
        columns.grid_columnconfigure(0, weight=1, uniform="team")
        columns.grid_columnconfigure(1, weight=1, uniform="team")

        picker = self._panel(columns, padx=12, pady=10)
        picker.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        selected = self._panel(columns, padx=12, pady=10)
        selected.grid(row=0, column=1, sticky="nsew", padx=(7, 0))

        section_title(picker, "Hero catalogue", bg=CARD).pack(anchor="w")
        self._team_search = tk.StringVar()
        self._team_role = tk.StringVar(value="All")
        search_row = tk.Frame(picker, bg=CARD)
        search_row.pack(fill="x", pady=(6, 6))
        ttk.Entry(search_row, textvariable=self._team_search).pack(
            side="left", fill="x", expand=True)
        ttk.Combobox(
            search_row, textvariable=self._team_role, state="readonly",
            width=13, values=("All", "Vanguard", "Duelist", "Strategist")
        ).pack(side="left", padx=(6, 0))
        self._team_hero_list = tk.Listbox(
            picker, height=13, bg=BG_RAISED, fg=TEXT,
            selectbackground=PURPLE, selectforeground="#FFFFFF",
            highlightthickness=1, highlightbackground=LINE,
            relief="flat", exportselection=False,
            font=("Segoe UI", 9))
        self._team_hero_list.pack(fill="both", expand=True)
        ttk.Button(picker, text="Add selected hero →",
                   style="Accent.TButton", command=self._add_team_hero
                   ).pack(anchor="w", pady=(8, 0))
        self._team_search.trace_add("write", lambda *_: self._render_team_hero_list())
        self._team_role.trace_add("write", lambda *_: self._render_team_hero_list())

        section_title(selected, "Current composition", bg=CARD).pack(anchor="w")
        self._team_count = tk.Label(
            selected, text="0 / 6 selected", bg=CARD, fg=TEXT_DIM,
            font=("Segoe UI", 9, "bold"))
        self._team_count.pack(anchor="w", pady=(5, 4))
        self._team_list = tk.Listbox(
            selected, height=7, bg=BG_RAISED, fg=TEXT,
            selectbackground=PURPLE, selectforeground="#FFFFFF",
            highlightthickness=1, highlightbackground=LINE,
            relief="flat", exportselection=False,
            font=("Segoe UI", 9))
        self._team_list.pack(fill="x", expand=False)
        team_actions = tk.Frame(selected, bg=CARD)
        team_actions.pack(fill="x", pady=(6, 10))
        ttk.Button(team_actions, text="Remove selected", style="Ghost.TButton",
                   command=self._remove_team_hero).pack(side="left")
        ttk.Button(team_actions, text="Clear", style="Ghost.TButton",
                   command=self._clear_team).pack(side="left", padx=6)

        self._team_roles_label = tk.Label(
            selected, text="Role coverage: —", bg=CARD, fg=TEXT_DIM,
            font=("Segoe UI", 8))
        self._team_roles_label.pack(anchor="w", pady=(0, 8))

        section_title(selected, "Available Team-Ups", bg=CARD).pack(anchor="w")
        self._active_teamup_list = tk.Listbox(
            selected, height=4, bg=BG_RAISED, fg=TEXT,
            selectbackground=PURPLE, selectforeground="#FFFFFF",
            highlightthickness=1, highlightbackground=LINE,
            relief="flat", exportselection=False,
            font=("Segoe UI", 8))
        self._active_teamup_list.pack(fill="x", pady=(5, 10))

        section_title(selected, "Save composition", bg=CARD).pack(anchor="w")
        self._team_name = tk.StringVar(value="My Team")
        ttk.Entry(selected, textvariable=self._team_name).pack(
            fill="x", pady=(5, 6))
        ttk.Button(selected, text="Save team", style="Accent.TButton",
                   command=self._save_current_team).pack(anchor="w")

        section_title(selected, "Saved teams", bg=CARD).pack(
            anchor="w", pady=(14, 4))
        self._saved_team_list = tk.Listbox(
            selected, height=5, bg=BG_RAISED, fg=TEXT,
            selectbackground=PURPLE, selectforeground="#FFFFFF",
            highlightthickness=1, highlightbackground=LINE,
            relief="flat", exportselection=False,
            font=("Segoe UI", 9))
        self._saved_team_list.pack(fill="x")
        saved_actions = tk.Frame(selected, bg=CARD)
        saved_actions.pack(fill="x", pady=(6, 0))
        ttk.Button(saved_actions, text="Load", style="Ghost.TButton",
                   command=self._load_selected_team).pack(side="left")
        ttk.Button(saved_actions, text="Delete", style="Danger.TButton",
                   command=self._delete_selected_team).pack(side="left", padx=6)

        self._render_team_hero_list()
        self._render_team()

    def _render_team_hero_list(self) -> None:
        self._team_hero_list.delete(0, "end")
        chosen_role = self._team_role.get()
        matches = marvel.search_heroes(self._team_search.get(), chosen_role)
        self._team_source_ids = [hero["id"] for hero in matches]
        for hero in matches:
            label = f"{hero['name']}  ·  {self._role_text(hero)}"
            self._team_hero_list.insert("end", label)

    def _add_team_hero(self) -> None:
        selection = self._team_hero_list.curselection()
        if not selection:
            self._toast("Select a hero first.", "info")
            return
        hero_id = self._team_source_ids[selection[0]]
        if hero_id in self._team_ids:
            self._toast("That hero is already in this team.", "warn")
            return
        if len(self._team_ids) >= 6:
            self._toast("A team can contain six heroes.", "warn")
            return
        self._team_ids.append(hero_id)
        self._render_team()

    def _remove_team_hero(self) -> None:
        selection = self._team_list.curselection()
        if not selection:
            return
        self._team_ids.pop(selection[0])
        self._render_team()

    def _clear_team(self) -> None:
        self._team_ids.clear()
        self._editing_team_id = None
        self._team_name.set("My Team")
        self._render_team()

    def _render_team(self) -> None:
        self._team_list.delete(0, "end")
        for index, hero_id in enumerate(self._team_ids, start=1):
            hero = self._hero_by_id[hero_id]
            self._team_list.insert(
                "end", f"{index}. {hero['name']}  ·  {self._role_text(hero)}")
        self._team_count.configure(text=f"{len(self._team_ids)} / 6 selected")
        counts = {"Vanguard": 0, "Duelist": 0, "Strategist": 0}
        flexible = 0
        for hero_id in self._team_ids:
            roles = self._hero_by_id[hero_id]["roles"]
            if len(roles) > 1:
                flexible += 1
            else:
                counts[roles[0]] += 1
        self._team_roles_label.configure(
            text=("Role coverage: "
                  f"Vanguard {counts['Vanguard']}  ·  "
                  f"Duelist {counts['Duelist']}  ·  "
                  f"Strategist {counts['Strategist']}"
                  + (f"  ·  Flexible {flexible}" if flexible else ""))
        )
        self._active_teamup_list.delete(0, "end")
        active_team_ups = marvel.get_available_team_ups(self._team_ids)
        if not active_team_ups:
            self._active_teamup_list.insert("end", "No complete pairings yet.")
        else:
            for item in active_team_ups:
                hero = self._hero_by_id[item["hero_id"]]["name"]
                partner = self._hero_by_id[item["partner_id"]]["name"]
                self._active_teamup_list.insert(
                    "end", f"{item['name']}  ·  {hero} + {partner}")

    def _refresh_saved_teams(self) -> None:
        try:
            self._saved_team_rows = marvel.list_teams()
        except marvel.TeamStoreError as exc:
            self._saved_team_rows = []
            self._toast(str(exc), "error")
        self._saved_team_list.delete(0, "end")
        for team in self._saved_team_rows:
            self._saved_team_list.insert(
                "end", f"{team['name']}  ·  {len(team['hero_ids'])}/6")

    def _load_selected_team(self) -> None:
        selection = self._saved_team_list.curselection()
        if not selection:
            self._toast("Select a saved team to load.", "info")
            return
        team = self._saved_team_rows[selection[0]]
        self._editing_team_id = team["id"]
        self._team_ids = list(team["hero_ids"])
        self._team_name.set(team["name"])
        self._render_team()
        self._toast(f"Loaded '{team['name']}'.", "ok")

    def _save_current_team(self) -> None:
        try:
            saved = marvel.save_team(
                self._team_name.get(), self._team_ids, self._editing_team_id)
        except (ValueError, marvel.TeamStoreError) as exc:
            self._toast(str(exc), "error")
            return
        self._editing_team_id = saved["id"]
        self._team_name.set(saved["name"])
        self._refresh_saved_teams()
        self._toast(f"Saved '{saved['name']}'.", "ok")

    def _delete_selected_team(self) -> None:
        selection = self._saved_team_list.curselection()
        if not selection:
            self._toast("Select a saved team to delete.", "info")
            return
        team = self._saved_team_rows[selection[0]]
        if not marvel.delete_team(team["id"]):
            self._toast("That saved team no longer exists.", "warn")
            self._refresh_saved_teams()
            return
        if self._editing_team_id == team["id"]:
            self._editing_team_id = None
        self._refresh_saved_teams()
        self._toast(f"Deleted '{team['name']}'.", "ok")

    def _toast(self, message: str, kind: str = "info") -> None:
        try:
            self.app.toast.show(message, kind=kind)
        except Exception:
            pass

    def on_show(self) -> None:
        if self._active_page == "team_builder":
            self._refresh_saved_teams()
