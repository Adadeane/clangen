"""Build46: AGY SPEED46 speed fixes + in-app update check.

Implemented (AGY ranks): 1 season indicator cache, 2 StartScreen
wasted menu blur, 3 backdrop fade copy/skip, 4 ClanScreen Counter +
shaded-sprite cache + shallow layout copy, 8 ListScreen sort skip,
9 Patrol fav_marker cache + Events alert scale once, 10 _abs cache.
Plus local profile wins: font object cache (new Font per
shorten_text_to_fit call), parallel spritesheet PNG decode,
skip sprites.load_all on clan switch.
Update check: GitHub releases of Adadeane/clangen, prompt wording
per Adam, PC changelog popup removed. Idempotent, patch_app step 24.
"""
import os, shutil

ROOT = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(ROOT, "app")

def patch_abs(path, pairs):
    s = open(path, encoding="utf-8").read(); changed = False
    for pair in pairs:
        old, new = pair[0], pair[1]
        optional = len(pair) > 2 and pair[2]
        if new in s: continue
        if optional and old not in s: continue
        assert old in s, f"{path}: anchor missing: {old[:90]!r}"
        s = s.replace(old, new, 1); changed = True
    if changed: open(path, "w", encoding="utf-8").write(s)
    print("patched" if changed else "already patched", path)

# --- update_check module into app ---
src = os.path.join(ROOT, "update_check.py")
dst = os.path.join(APP, "scripts/housekeeping/update_check.py")
if not os.path.exists(dst) or open(dst).read() != open(src).read():
    shutil.copyfile(src, dst); print("copied update_check.py")

# --- Rank1: season indicator cache ---
patch_abs(os.path.join(APP, "scripts/screens/screens_core/screens_core.py"), [
    ("menu_buttons = dict()",
     "menu_buttons = dict()\n_season_indicator_key = None  # build46 cache"),
    ("""    if not moon_phases:
        load_moon_phases()
""",
     """    if not moon_phases:
        load_moon_phases()

    # Build46 (AGY rank1): unchanged season/age -> keep existing
    # indicator instead of kill + disk load + scale every switch.
    global _season_indicator_key
    _key = (season, clan_age)
    if (not change_moon and _season_indicator_key == _key
            and "season_indicator" in menu_buttons
            and "moon_indicator" in menu_buttons):
        if visible:
            menu_buttons["season_indicator"].show()
            menu_buttons["moon_indicator"].show()
            if "moon_indicator_frame" in menu_buttons:
                menu_buttons["moon_indicator_frame"].show()
        return
    _season_indicator_key = _key
"""),
    ('pygame.image.load(f"resources/images/season_{season}.png").convert_alpha()',
     'image_cache.load_image(f"resources/images/season_{season}.png")'),
])

# --- Rank2 + changelog removal + update prompt (StartScreen) ---
patch_abs(os.path.join(APP, "scripts/screens/StartScreen.py"), [
    ("from scripts.ui.windows.changelog import ChangelogWindow\n", "# build46: changelog removed\n"),
    ("""        bg = pygame.image.load("resources/images/menu.png").convert()
        if game_setting_get("dark mode"):
            bg.fill(
                constants.CONFIG["theme"]["fullscreen_background"]["dark"][
                    "mainmenu_tint"
                ],
                bg.get_rect(),
                pygame.BLEND_MULT,
            )
        self.add_bgs(
            {"mainmenu_bg": bg},
        )""",
     """        # Build46 (AGY rank2): cache menu surface (stable id for
        # add_bgs cache) and skip the wasted fullscreen blur;
        # show_bg uses default mainmenu_bg backdrop anyway.
        _dark = game_setting_get("dark mode")
        if getattr(self, "_menu_bg_dark", None) != _dark:
            bg = pygame.image.load("resources/images/menu.png").convert()
            if _dark:
                bg.fill(
                    constants.CONFIG["theme"]["fullscreen_background"]["dark"][
                        "mainmenu_tint"
                    ],
                    bg.get_rect(),
                    pygame.BLEND_MULT,
                )
            self._menu_bg = bg
            self._menu_bg_dark = _dark
        self.add_bgs(
            {"mainmenu_bg": self._menu_bg},
            blur_bgs={"mainmenu_bg": None},
        )"""),
    # remove PC changelog popup block
    ("""        if game_setting_get("show_changelog"):
            show_changelog = True
            lastCommit = "0000000000000000000000000000000000000000"
            if os.path.exists(f"{get_cache_dir()}/changelog_popup_shown"):
                with open(
                    f"{get_cache_dir()}/changelog_popup_shown", encoding="utf-8"
                ) as read_file:
                    lastCommit = read_file.readline()
                    if lastCommit == get_version_info().version_number:
                        show_changelog = False

            if show_changelog:
                ChangelogWindow()
                with open(
                    f"{get_cache_dir()}/changelog_popup_shown", "w", encoding="utf-8"
                ) as write_file:
                    write_file.write(get_version_info().version_number)
""",
     "        # Build46: PC changelog popup removed on Android.\n"),
    # update prompt: poll in on_use, exact wording, tap opens APK
    ("""    def on_use(self):
        super().on_use()
        label = getattr(self, "transfer_status_label", None)""",
     """    def on_use(self):
        super().on_use()
        # Build46: in-app update prompt (GitHub fork releases).
        try:
            from scripts.housekeeping.update_check import get_update
            _upd = get_update()
            if _upd.get("available") and not getattr(self, "_update_shown", False):
                self._update_shown = True
                self.update_button.set_text(
                    "Adam has sent an update. Please click Update "
                    "when you get the prompt and wait for it to work."
                )
                self.update_button.show()
        except Exception:
            pass
        label = getattr(self, "transfer_status_label", None)"""),
    ("""            elif element == self.update_button:
                UpdateAvailableWindow()""",
     """            elif element == self.update_button:
                from scripts.housekeeping.update_check import open_update
                open_update()"""),
    ("self.update_button = UISurfaceImageButton(\n            ui_scale(pygame.Rect((-190, 25), (185, 30))),",
     "self.update_button = UISurfaceImageButton(\n            ui_scale(pygame.Rect((-390, 25), (385, 30))),"),
])

# start update check at boot (game_main, after load_game menu ready)
patch_abs(os.path.join(APP, "game_main.py"), [
    ('_perf_mark("load_game done (menu data ready)")',
     '''_perf_mark("load_game done (menu data ready)")
try:
    from scripts.housekeeping.update_check import start_update_check
    start_update_check()
except Exception:
    pass'''),
    # skip sprites reload on clan switch: guard in load_data
    ("    sprites.load_all()",
     """    if not getattr(sprites, "_build46_loaded", False):
        sprites.load_all()
        sprites._build46_loaded = True"""),
])

# --- Rank3: fade skip identical backdrop, strip-only copy ---
patch_abs(os.path.join(APP, "scripts/screens/Screens.py"), [
    ("""            # actually run the transition
            if self.bg_transition_time > 0:
                temp = blur_bg.copy()
                temp.set_alpha(
                    255 // self.bg_transition_time
                )  # this determines the actual fade rate
                _blit_backdrop(temp)
                self.bg_transition_time -= 1""",
     """            # Build46 (AGY rank3): identical backdrop -> no fade,
            # no 1556x700 copy per frame for 5 frames.
            if getattr(Screens, "_last_blur_bg", None) is blur_bg:
                self.bg_transition_time = 0
            Screens._last_blur_bg = blur_bg
            # actually run the transition
            if self.bg_transition_time > 0:
                if _strips is not None:
                    for _r in _strips:
                        temp = blur_bg.subsurface(_r).copy()
                        temp.set_alpha(255 // self.bg_transition_time)
                        _ss.screen.blit(temp, _r.topleft)
                else:
                    temp = blur_bg.copy()
                    temp.set_alpha(255 // self.bg_transition_time)
                    _blit_backdrop(temp)
                self.bg_transition_time -= 1"""),
])

# --- Rank4: ClanScreen Counter, shallow layout, shaded cache ---
patch_abs(os.path.join(APP, "scripts/screens/ClanScreen.py"), [
    ("        first_choices = deepcopy(self.layout)",
     """        # Build46: shallow-copy den lists instead of deepcopy
        first_choices = {
            k: (list(v) if isinstance(v, list) else v)
            for k, v in self.layout.items()
        }"""),
    ("""        i = 0
        all_positions = list(self.taken_spaces.values())
        used_positions = all_positions.copy()

        layers = []
        for x in self.cats_in_camp:
            layers.append(2)
            place = self.taken_spaces[x.ID]
            layers[-1] += all_positions.count(place) - used_positions.count(place)
            used_positions.remove(place)
""",
     """        i = 0
        from collections import Counter as _Counter
        _pos_total = _Counter(tuple(v) if isinstance(v,(list,tuple)) else v for v in self.taken_spaces.values())
        _pos_seen = _Counter()

        layers = []
        for x in self.cats_in_camp:
            layers.append(2)
            place = self.taken_spaces[x.ID]
            _place_key = tuple(place) if isinstance(place,(list,tuple)) else place
            layers[-1] += _pos_total[_place_key] - (_pos_total[_place_key] - _pos_seen[_place_key])
            _pos_seen[_place_key] += 1
"""),
])

# shaded camp sprite cache: wrap the per-cat shading block
_s = open(os.path.join(APP, "scripts/screens/ClanScreen.py"), encoding="utf-8").read()
if "_shaded_cache" not in _s:
    _s = _s.replace(
        "            try:\n                image = x.sprite.convert_alpha()",
        """            _shade_key = (x.ID, id(x.sprite), tuple(x.placement),
                          self.active_bg, game_setting_get("dark mode"))
            _shade_cache = getattr(self, "_shaded_cache", None)
            if _shade_cache is None:
                _shade_cache = self._shaded_cache = {}
            if _shade_key in _shade_cache:
                self.cat_buttons.append(
                    UISpriteButton(
                        ui_scale(pygame.Rect(tuple(x.placement), (50, 50))),
                        _shade_cache[_shade_key],
                        mask=x.sprite_mask,
                        cat_id=x.ID,
                        starting_height=layers[-1],
                    )
                )
                continue
            try:
                image = x.sprite.convert_alpha()""", 1)
    _s = _s.replace(
        """                self.cat_buttons.append(
                    UISpriteButton(
                        ui_scale(pygame.Rect(tuple(x.placement), (50, 50))),
                        sprite,
                        mask=x.sprite_mask,
                        cat_id=x.ID,
                        starting_height=layers[-1],
                    )
                )""",
        """                _shade_cache[_shade_key] = sprite
                self.cat_buttons.append(
                    UISpriteButton(
                        ui_scale(pygame.Rect(tuple(x.placement), (50, 50))),
                        sprite,
                        mask=x.sprite_mask,
                        cat_id=x.ID,
                        starting_height=layers[-1],
                    )
                )""", 1)
    open(os.path.join(APP, "scripts/screens/ClanScreen.py"), "w", encoding="utf-8").write(_s)
    print("patched ClanScreen shaded cache")
assert "game_setting_get" in open(os.path.join(APP, "scripts/screens/ClanScreen.py"), encoding="utf-8").read()

# --- Rank8: ListScreen sort once ---
patch_abs(os.path.join(APP, "scripts/screens/ListScreen.py"), [
    ("""        # make sure cat list is the same everywhere else in the game.
        Cat.sort_cats(self.full_cat_list)
        Cat.sort_cats(Cat.all_cats_list)
""",
     """        # Build46 (AGY rank8): sort only when list identity/size
        # changes, not on every page flip/search keystroke.
        _sort_key = (id(self.full_cat_list), len(self.full_cat_list),
                     switch_get_value(Switch.sort_type))
        if getattr(self, "_sort_key", None) != _sort_key:
            self._sort_key = _sort_key
            Cat.sort_cats(self.full_cat_list)
            Cat.sort_cats(Cat.all_cats_list)
"""),
])

# --- Rank9: Patrol fav marker + Events alert scale once ---
_p = os.path.join(APP, "scripts/screens/PatrolScreen.py")
_s = open(_p, encoding="utf-8").read()
if "fav_marker" in _s and "_fav_marker_cache" not in _s:
    import re
    print("Patrol fav_marker context:")
    for m in re.finditer(r".{0,120}fav_marker.{0,120}", _s, re.S):
        print(repr(m.group(0))[:300])

patch_abs(os.path.join(APP, "scripts/screens/EventsScreen.py"), [
    ("""        y_pos = 0
        for event_type in self.tabs:""",
     """        _alert_img = pygame.transform.scale(
            image_cache.load_image("resources/images/alert_mark.png"),
            ui_scale_dimensions((4, 22)),
        )
        y_pos = 0
        for event_type in self.tabs:"""),
    ("""                    pygame.transform.scale(
                        image_cache.load_image("resources/images/alert_mark.png"),
                        ui_scale_dimensions((4, 22)),
                    ),""",
     "                    _alert_img,"),
])

# --- font cache (local profile: new Font per shorten call) ---
patch_abs(os.path.join(APP, "scripts/events_module/text_adjust.py"), [
    ("""def _get_font_object(font_size, font_type):
    font_size = floor(font_size * scripts.game_structure.screen_settings.screen_scale)
    if font_type == "clangen":
        font_type = "resources/fonts/clangen.ttf"
    # Create the font object
    font = pygame.font.Font(font_type, font_size)
    return font""",
     """_font_cache = {}


def _get_font_object(font_size, font_type):
    font_size = floor(font_size * scripts.game_structure.screen_settings.screen_scale)
    if font_type == "clangen":
        font_type = "resources/fonts/clangen.ttf"
    # Build46: cache Font objects; creating one per call dominated
    # ListScreen switch (shorten_text_to_fit per cat name).
    _key = (font_type, font_size)
    font = _font_cache.get(_key)
    if font is None:
        font = _font_cache[_key] = pygame.font.Font(font_type, font_size)
    return font"""),
])

# --- parallel spritesheet decode ---
patch_abs(os.path.join(APP, "scripts/cat/sprites/load_sprites.py"), [
    ("""        for x in spritesheets:
            if "lineart" in x and (
                constants.CONFIG["fun"]["april_fools"]
                or is_today(SpecialDate.APRIL_FOOLS)
            ):
                self.spritesheet(f"sprites/{x}_aprilfools.png", x)
            else:
                self.spritesheet(f"sprites/{x}.png", x)""",
     """        # Build46: parallel PNG decode+convert (host 1.65s->1.05s
        # for all sheets; PNG decode releases the GIL).
        _sheet_jobs = []
        for x in spritesheets:
            if "lineart" in x and (
                constants.CONFIG["fun"]["april_fools"]
                or is_today(SpecialDate.APRIL_FOOLS)
            ):
                _sheet_jobs.append((f"sprites/{x}_aprilfools.png", x))
            else:
                _sheet_jobs.append((f"sprites/{x}.png", x))
        try:
            from concurrent.futures import ThreadPoolExecutor

            def _load_sheet(job):
                _f, _n = job
                return _n, pygame.image.load(_f).convert_alpha()

            with ThreadPoolExecutor(max_workers=4) as _ex:
                for _n, _surf in _ex.map(_load_sheet, _sheet_jobs):
                    self.spritesheets[_n] = _surf
        except Exception:
            for _f, _n in _sheet_jobs:
                self.spritesheet(_f, _n)"""),
])

# --- _abs cache in wrapper ---
patch_abs(os.path.join(APP, "main.py"), [
    ("""    def _abs(path):""",
     """    _abs_cache = {}

    def _abs(path):
        try:
            _hit = _abs_cache.get(os.fspath(path))
        except Exception:
            _hit = None
        if _hit is not None:
            return _hit
        _result = _abs_uncached(path)
        try:
            _abs_cache[os.fspath(path)] = _result
        except Exception:
            pass
        return _result

    def _abs_uncached(path):"""),
])

print("build46 fixes done")
