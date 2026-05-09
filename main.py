# akimeds_app/main.py
import pygame
import sys
import time
import os
import json

from config import *
from ecg_engine import ECGEngine
from ai_core import MedicalAI

# ══════════════════════════════════════════════════════════════════════
# FONT & RENDER UTILS
# ══════════════════════════════════════════════════════════════════════

class Fonts:
    def __init__(self):
        self._cache = {}
        self.mono_family = next((f for f in ["consolas", "courier new", "monospace"] if pygame.font.SysFont(f, 12)), None)
        self.sans_family = next((f for f in ["segoe ui", "helvetica neue", "arial"] if pygame.font.SysFont(f, 12)), None)

    def get(self, family, size, bold=False):
        key = (family, size, bold)
        if key not in self._cache:
            try: self._cache[key] = pygame.font.SysFont(family, size, bold=bold)
            except: self._cache[key] = pygame.font.Font(None, size + 4)
        return self._cache[key]

    @property
    def mono_xl(self): return self.get(self.mono_family, 36, True)
    @property
    def mono_lg(self): return self.get(self.mono_family, 26, True)
    @property
    def mono_md(self): return self.get(self.mono_family, 18)
    @property
    def mono_sm(self): return self.get(self.mono_family, 14)
    @property
    def mono_xs(self): return self.get(self.mono_family, 12)
    @property
    def sans_lg(self): return self.get(self.sans_family, 20, True)
    @property
    def sans_md(self): return self.get(self.sans_family, 16)
    @property
    def sans_sm(self): return self.get(self.sans_family, 13)

def draw_rounded_rect(surf, color, rect, radius=6, border_color=None, border_width=1):
    pygame.draw.rect(surf, color, rect, border_radius=radius)
    if border_color: pygame.draw.rect(surf, border_color, rect, border_width, border_radius=radius)

def draw_text(surf, font, text, color, x, y, anchor="topleft", max_width=None):
    if max_width:
        while font.size(text)[0] > max_width and len(text) > 4: text = text[:-4] + "..."
    surf_t = font.render(str(text), True, color)
    r = surf_t.get_rect(**{anchor: (x, y)})
    surf.blit(surf_t, r)
    return r

def draw_text_wrapped(surf, font, text, color, x, y, max_width):
    line_height = font.get_linesize() + 4
    words = str(text).split()
    line = ""
    cy = y
    for word in words:
        test = line + word + " "
        if font.size(test)[0] <= max_width:
            line = test
        else:
            if line.strip(): 
                draw_text(surf, font, line.rstrip(), color, x, cy)
                cy += line_height
            line = word + " "
    if line.strip():
        draw_text(surf, font, line.rstrip(), color, x, cy)
        cy += line_height
    return cy

# ══════════════════════════════════════════════════════════════════════
# MAIN APP UI LAYER
# ══════════════════════════════════════════════════════════════════════

class AkimedsPro:
    def __init__(self):
        pygame.init()
        try: 
            if not hasattr(pygame.scrap, 'get_text'): pygame.scrap.init()
        except: pass

        self.window = pygame.display.set_mode((SCREEN_W, SCREEN_H), pygame.RESIZABLE)
        self.screen = pygame.Surface((SCREEN_W, SCREEN_H))
        pygame.display.set_caption(f"AKIMEDS PRO v{APP_VERSION} — Clinical Simulation")
        
        self.clock = pygame.time.Clock()
        self.fonts = Fonts()
        self.ecg = ECGEngine()

        self.state = "AUTH"
        self.api_key = ""
        self.ai = None
        self.difficulty = "RESIDENT"
        self.active_input, self.auth_input, self.search_input, self.order_input = "auth", "", "", ""
        self.selected_spec = 0

        self.vitals = {"HR":"--","BP":"--/--","SpO2":"--","RR":"--","Temp":"--"}
        self.target_vitals = {"HR":"--","BP":"--/--","SpO2":"--","RR":"--","Temp":"--"}
        self.status, self.rhythm = "STABLE", "NSR"
        
        self.history_log, self.actions_taken, self.score = [], [], 50
        self.case_start_t, self.debrief_data = 0.0, None
        self.flash_alpha, self.flash_color, self.tick = 0, C["status_critical"], 0
        self.buttons, self.mouse_pos, self.mouse_down = {}, (0, 0), False
        
        self.log_scroll = 0
        self.triage_scroll = 0
        
        self.notif_text, self.notif_color, self.notif_until = "", C["ecg_normal"], 0.0

        self.load_config()

    def load_config(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE) as f: cfg = json.load(f)
                self.api_key, self.difficulty = cfg.get("key", ""), cfg.get("difficulty", "RESIDENT")
                if len(self.api_key) > 10:
                    self.ai = MedicalAI(self.api_key)
                    self.ai.fetch_cases_async(SPECIALTIES[0], self.difficulty)
                    self.state = "LOADING"
            except: pass

    def save_config(self):
        try:
            with open(CONFIG_FILE, "w") as f: json.dump({"key": self.api_key, "difficulty": self.difficulty}, f)
        except: pass

    def log(self, text, color=None, bold=False):
        color = color or C["text_primary"]
        prefix = "● " if bold else "  "
        font = self.fonts.mono_sm
        # Ensure text doesn't bleed into the new visual scrollbar
        max_w = (SCREEN_W - 460) - 50 

        raw_lines = str(text).split('\n')
        
        for idx, raw_line in enumerate(raw_lines):
            # Preserve intentional blank lines
            if not raw_line.strip():
                self.history_log.append({"text": "", "color": color, "ts": time.time()})
                continue
                
            current_prefix = prefix if idx == 0 else "    " 
            words = (current_prefix + raw_line).split(' ')
            current_line = ""
            
            for word in words:
                test_line = current_line + word + " "
                if font.size(test_line)[0] < max_w:
                    current_line = test_line
                else:
                    if current_line.strip():
                        self.history_log.append({"text": current_line, "color": color, "ts": time.time()})
                    current_line = "    " + word + " "
            
            if current_line.strip():
                self.history_log.append({"text": current_line, "color": color, "ts": time.time()})

        while len(self.history_log) > 300: self.history_log.pop(0)
        self.log_scroll = max(0, len(self.history_log) - 1)

    def notify(self, text, color=None, duration=3.0):
        self.notif_text, self.notif_color, self.notif_until = text, color or C["ecg_normal"], time.time() + duration

    def reg_btn(self, btn_id, rect, label, bg=None, hover=None, text_color=None, border=None, radius=6, font=None):
        r = pygame.Rect(rect)
        self.buttons[btn_id] = r
        hovered = r.collidepoint(self.mouse_pos)
        draw_rounded_rect(self.screen, (hover or C["btn_hover"]) if hovered else (bg or C["btn"]), r, radius, C["border_active"] if hovered else (border or C["border"]), 1)
        surf = (font or self.fonts.mono_md).render(label, True, text_color or C["text_primary"])
        self.screen.blit(surf, (r.centerx - surf.get_width()//2, r.centery - surf.get_height()//2))

    def get_clipboard(self):
        try:
            if hasattr(pygame.scrap, 'get_text'):
                text = pygame.scrap.get_text()
                if text: return text.strip()
            else:
                raw = pygame.scrap.get(pygame.SCRAP_TEXT)
                if raw: return raw.decode("utf-8", errors="ignore").replace("\x00","").strip()
        except: pass
        import tkinter as tk
        try: root = tk.Tk(); root.withdraw(); return root.clipboard_get()
        except: return ""

    def take_case(self, idx):
        if idx >= len(self.ai.case_queue): return
        c = self.ai.case_queue.pop(idx)
        self.ai.current_case = c
        
        init_v = dict(c.get("initial_vitals", {}))
        self.vitals = dict(init_v)
        self.target_vitals = dict(init_v)
        
        self.rhythm, self.status = c.get("rhythm", "NSR"), "DETERIORATING"
        self.history_log, self.actions_taken, self.score, self.order_input = [], [], 50, ""
        self.active_input, self.case_start_t, self.log_scroll = "order", time.time(), 0
        self.triage_scroll = 0

        self.log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━", C["border_active"])
        self.log(f"TRAUMA ALERT — {c.get('category', 'EMERGENCY')} CASE", C["status_critical"], bold=True)
        self.log("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━", C["border_active"])
        self.log(f"PATIENT:   {c.get('demographics','?')}", C["ecg_blue"], bold=True)
        self.log(f"COMPLAINT: {c.get('complaint','')}", C["text_primary"])
        self.log("")
        
        # Bug Fix: Properly ingest the history block without splitting by periods
        self.log("HISTORY:", C["text_accent"])
        self.log(c.get("history", ""), C["text_secondary"])
        self.log("")
        
        # Bug Fix: Actually render the newly added exam findings and pedigree
        if c.get("exam_findings", "").strip():
            self.log("EXAM FINDINGS & PEDIGREE:", C["text_accent"])
            self.log(c.get("exam_findings", ""), C["text_secondary"])
            self.log("")

        self.log("AWAITING PHYSICIAN ORDERS...", C["status_deter"])
        self.state = "ACTIVE"

    def process_action_response(self):
        if not self.ai.result_ready: return
        data = self.ai.result_data
        self.ai.result_ready = False

        if data.get("_type") == "debrief":
            self.debrief_data, self.state = "DEBRIEF"
            return

        for k, v in data.get("vitals", {}).items(): 
            self.target_vitals[k] = str(v)
            
        self.status, self.rhythm = data.get("status", "DETERIORATING"), data.get("rhythm", self.rhythm)
        delta = data.get("action_score", 0)
        self.score = max(0, min(100, self.score + delta))

        self.log("")
        if data.get("clinical_update"): 
            self.log(f"PATIENT: {data['clinical_update']}", C["ecg_warn"])
            
        labs = data.get("attending_feedback", "").strip()
        if labs and labs.lower() not in ["none", "n/a", "null", ""]: 
            self.log(f"LABS/IMAGING: {labs}", C["ecg_blue"])

        if delta > 0: self.notify(f"+{delta} pts — Good decision", C["ecg_normal"])
        elif delta < 0: self.notify(f"{delta} pts — Incorrect action", C["status_critical"])

        if self.status in ("CRITICAL", "FLATLINE"): self.flash_alpha, self.flash_color = 120, C["status_critical"]

        if data.get("case_resolved", False):
            self.score = min(100, self.score + 10)
            self.log("\n▶▶▶ DEFINITIVE CARE REACHED — PATIENT STABILISED ◀◀◀", C["status_resolved"], bold=True)
            self.flash_alpha, self.flash_color = 80, C["ecg_normal"]
            self._begin_debrief()
            return
            
        if self.status == "FLATLINE":
            self.log("\n▶▶▶ PATIENT DECEASED — TIME OF DEATH CALLED ◀◀◀", C["status_flatline"], bold=True)
            self.target_vitals, self.rhythm = {"HR":"0","BP":"0/0","SpO2":"0","RR":"0","Temp":"--"}, "FLATLINE"
            self._begin_debrief()
            return
            
        self.state = "ACTIVE"

    def _begin_debrief(self):
        self.state = "PROCESSING_DEBRIEF"
        self.ai.generate_debrief_async(self.ai.current_case, self.actions_taken, self.status, self.score)

    def update_vitals_flow(self):
        if self.state not in ["ACTIVE", "PROCESSING", "PROCESSING_DEBRIEF"]: return
        
        for key in ["HR", "SpO2", "RR", "Temp"]:
            try:
                curr = float(self.vitals[key])
                targ = float(self.target_vitals[key])
                if abs(targ - curr) > 0.1:
                    curr += (targ - curr) * 0.02
                    if abs(targ - curr) < 0.5: curr = targ
                    if key == "Temp": self.vitals[key] = f"{curr:.1f}"
                    else: self.vitals[key] = str(int(round(curr)))
            except: pass
            
        try:
            c_sys, c_dia = map(float, self.vitals["BP"].split('/'))
            t_sys, t_dia = map(float, self.target_vitals["BP"].split('/'))
            sys_diff = t_sys - c_sys
            dia_diff = t_dia - c_dia
            
            if abs(sys_diff) > 0.1 or abs(dia_diff) > 0.1:
                c_sys += sys_diff * 0.02
                c_dia += dia_diff * 0.02
                if abs(sys_diff) < 0.5: c_sys = t_sys
                if abs(dia_diff) < 0.5: c_dia = t_dia
                self.vitals["BP"] = f"{int(round(c_sys))}/{int(round(c_dia))}"
        except: pass

    def handle_events(self):
        self._clicked_buttons = set()
        mx, my = pygame.mouse.get_pos()
        win_w, win_h = self.window.get_size()
        self.mouse_pos = (int(mx * (SCREEN_W / win_w)), int(my * (SCREEN_H / win_h)))

        for event in pygame.event.get():
            if event.type == pygame.QUIT: self.save_config(); pygame.quit(); sys.exit()
            
            if event.type == pygame.VIDEORESIZE:
                self.window = pygame.display.set_mode((event.w, event.h), pygame.RESIZABLE)

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for bid, rect in self.buttons.items():
                    if rect.collidepoint(self.mouse_pos): self._clicked_buttons.add(bid)
            
            if event.type == pygame.MOUSEWHEEL:
                if self.state in ("ACTIVE", "PROCESSING", "PROCESSING_DEBRIEF"):
                    self.log_scroll = max(0, min(max(0, len(self.history_log) - 1), self.log_scroll - event.y * 3))
                elif self.state == "TRIAGE" and self.ai and self.ai.case_queue:
                    max_scroll = max(0, len(self.ai.case_queue) * 170 - 450)
                    self.triage_scroll = max(0, min(max_scroll, self.triage_scroll - event.y * 40))

            if event.type == pygame.KEYDOWN: self._handle_keydown(event)

    def _handle_keydown(self, event):
        if pygame.key.get_mods() & pygame.KMOD_CTRL and event.key == pygame.K_v:
            clip = self.get_clipboard()
            if clip:
                clip = " ".join(clip.split())
                if self.active_input == "auth": self.auth_input += clip
                elif self.active_input == "search": self.search_input += clip
                elif self.active_input == "order": self.order_input += clip
            return

        if self.state == "AUTH":
            if event.key == pygame.K_RETURN and len(self.auth_input) > 10:
                self.api_key = self.auth_input.strip(); self.save_config()
                self.ai = MedicalAI(self.api_key); self.ai.fetch_cases_async(SPECIALTIES[0], self.difficulty); self.state = "LOADING"
            elif event.key == pygame.K_BACKSPACE: self.auth_input = self.auth_input[:-1]
            elif event.unicode.isprintable(): self.auth_input += event.unicode
        elif self.state == "TRIAGE":
            if event.key == pygame.K_RETURN and self.search_input.strip():
                self.ai.fetch_cases_async(self.search_input.strip(), self.difficulty)
                self.search_input, self.state = "", "LOADING"
                self.triage_scroll = 0
            elif event.key == pygame.K_BACKSPACE: self.search_input = self.search_input[:-1]
            elif event.unicode.isprintable() and len(self.search_input) < 80: self.search_input += event.unicode
        elif self.state == "ACTIVE" and not self.ai.busy:
            if event.key == pygame.K_RETURN and self.order_input.strip():
                action = self.order_input.strip(); self.order_input = ""; self.actions_taken.append(action)
                self.log(f"► ORDER: {action}", C["ecg_blue"])
                self.state = "PROCESSING"
                self.ai.simulate_action_async(action, self.actions_taken, self.score, self.target_vitals)
            elif event.key == pygame.K_BACKSPACE: self.order_input = self.order_input[:-1]
            elif event.unicode.isprintable() and len(self.order_input) < 140: self.order_input += event.unicode
        elif self.state == "DEBRIEF" and event.key == pygame.K_RETURN:
            self.state, self.active_input = "TRIAGE", "search"
            self.triage_scroll = 0

    def render(self):
        self.buttons.clear()
        self.screen.fill(C["bg"])
        
        if self.flash_alpha > 0:
            f = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA); f.fill((*self.flash_color, self.flash_alpha)); self.screen.blit(f, (0, 0))
            self.flash_alpha = max(0, self.flash_alpha - 3)

        draw_rounded_rect(self.screen, C["panel"], (0, 0, SCREEN_W, 44), 0); pygame.draw.line(self.screen, C["border"], (0, 44), (SCREEN_W, 44))
        draw_text(self.screen, self.fonts.mono_md, f"AKIMEDS PRO v{APP_VERSION}", C["border_active"], 14, 12)
        draw_text(self.screen, self.fonts.mono_sm, self.state, C["text_secondary"], SCREEN_W//2, 14, anchor="midtop")
        
        if self.state == "AUTH":
            cx, py = SCREEN_W // 2, 240
            draw_text(self.screen, self.fonts.mono_xl, "AKIMEDS PRO", C["border_active"], cx, 140, anchor="center")
            draw_rounded_rect(self.screen, C["panel"], (cx - 350, py, 700, 300), 10, C["border"])
            draw_text(self.screen, self.fonts.mono_md, "ENTER GROQ API KEY", C["text_accent"], cx, py + 24, anchor="center")
            draw_rounded_rect(self.screen, C["input_active"] if self.active_input == "auth" else C["input_bg"], (cx - 320, py + 78, 640, 46), 6, C["border_active"])
            disp = "*" * min(len(self.auth_input), 48) if self.auth_input else "Paste your Groq API key here (Ctrl+V)"
            draw_text(self.screen, self.fonts.mono_md, disp, C["text_primary"] if self.auth_input else C["text_dim"], cx - 308, py + 101, anchor="midleft")
            self.reg_btn("btn_auth_confirm", (cx - 100, py + 142, 200, 42), "CONNECT  [ENTER]", bg=C["btn_active"])
            if "btn_auth_confirm" in self._clicked_buttons and len(self.auth_input) > 10:
                self.api_key = self.auth_input.strip(); self.save_config(); self.ai = MedicalAI(self.api_key); self.ai.fetch_cases_async(SPECIALTIES[0], self.difficulty); self.state = "LOADING"
        
        elif self.state == "LOADING":
            cx, cy = SCREEN_W//2, SCREEN_H//2
            draw_text(self.screen, self.fonts.mono_lg, f"GENERATING CASES{'.' * (1 + (self.tick // 20) % 3)}", C["ecg_normal"], cx, cy - 40, anchor="center")
            if self.ai and self.ai.error_msg:
                draw_text_wrapped(self.screen, self.fonts.mono_sm, self.ai.error_msg, C["ecg_critical"], cx - 300, cy + 20, 600)
                self.reg_btn("btn_retry", (cx - 80, cy + 110, 160, 38), "RETRY", bg=C["btn_active"])
                if "btn_retry" in self._clicked_buttons: self.ai.fetch_cases_async(SPECIALTIES[self.selected_spec], self.difficulty)

        elif self.state == "TRIAGE":
            draw_text(self.screen, self.fonts.mono_lg, "EMERGENCY TRIAGE BOARD", C["border_active"], 20, 54)
            draw_rounded_rect(self.screen, C["input_active"], (20, 170, 680, 42), 6, C["border_active"])
            draw_text(self.screen, self.fonts.mono_md, self.search_input if self.search_input else "Search topic...", C["text_primary"], 32, 191, anchor="midleft")
            self.reg_btn("btn_generate", (712, 170, 180, 42), "GENERATE  [↵]", bg=C["btn_active"])
            if "btn_generate" in self._clicked_buttons: self.ai.fetch_cases_async(self.search_input or SPECIALTIES[0], self.difficulty); self.search_input, self.state = "", "LOADING"; self.triage_scroll = 0
            
            draw_text(self.screen, self.fonts.mono_md, f"PATIENTS  ({len(self.ai.case_queue if self.ai else [])} available)", C["ecg_warn"], 20, 224)
            if self.ai and self.ai.case_queue:
                old_clip = self.screen.get_clip()
                self.screen.set_clip(pygame.Rect(0, 245, SCREEN_W, SCREEN_H - 245))
                
                for i, case in enumerate(self.ai.case_queue):
                    cy_ = 252 + i * 170 - self.triage_scroll
                    if cy_ > SCREEN_H or cy_ + 155 < 245: continue
                        
                    draw_rounded_rect(self.screen, C["panel"], (20, cy_, SCREEN_W - 40, 155), 8, C["border"])
                    draw_text(self.screen, self.fonts.mono_lg, f"BED {i+1} | {case.get('demographics','?')}", C["ecg_blue"], 28, cy_ + 12)
                    draw_text_wrapped(self.screen, self.fonts.sans_md, f"CC: {case.get('complaint','')}", C["text_primary"], 28, cy_ + 50, SCREEN_W - 250)
                    self.reg_btn(f"take_{i}", (SCREEN_W - 200, cy_ + 55, 170, 44), "TAKE PATIENT", bg=(20, 55, 30))
                    if f"take_{i}" in self._clicked_buttons: 
                        self.take_case(i)
                        break
                self.screen.set_clip(old_clip)

        elif self.state in ("ACTIVE", "PROCESSING", "PROCESSING_DEBRIEF"):
            padding = 16
            rx = SCREEN_W - 440 - padding 
            log_w = rx - (padding * 2)    
            oy = SCREEN_H - 80            
            log_h = oy - 60 - padding     
            
            # Log Panel Render
            draw_rounded_rect(self.screen, C["panel"], (padding, 60, log_w, log_h), 6, C["border_dim"])
            old_clip = self.screen.get_clip()
            self.screen.set_clip(pygame.Rect(padding + 8, 68, log_w - 24, log_h - 16))
            
            line_height = 22
            vis = (log_h - 16) // line_height
            st = max(0, self.log_scroll - vis + 1)
            
            for i, ent in enumerate(self.history_log[st:st+vis+1]): 
                draw_text(self.screen, self.fonts.mono_sm, ent["text"], ent["color"], padding + 12, 70 + i*line_height)
            self.screen.set_clip(old_clip)
            
            # Visual Scrollbar for Log Panel
            if len(self.history_log) > vis:
                sb_x = padding + log_w - 12
                sb_y = 68
                sb_h_total = log_h - 16
                pygame.draw.rect(self.screen, C["border_dim"], (sb_x, sb_y, 6, sb_h_total), border_radius=3)
                
                thumb_h = max(20, int(sb_h_total * (vis / len(self.history_log))))
                scroll_range = len(self.history_log) - vis
                current_scroll = max(0, self.log_scroll - vis + 1)
                thumb_y = sb_y + (current_scroll / scroll_range) * (sb_h_total - thumb_h)
                
                pygame.draw.rect(self.screen, C["border_active"], (sb_x, thumb_y, 6, thumb_h), border_radius=3)

            # Order Bar
            draw_rounded_rect(self.screen, C["input_active"], (padding, oy, log_w, 60), 6, C["border_active"])
            draw_text(self.screen, self.fonts.mono_md, f"ORDER > {self.order_input}", C["text_primary"], padding + 16, oy + 20)

            # ECG Panel
            ecg_h = 200
            draw_rounded_rect(self.screen, C["panel"], (rx, 60, 440, ecg_h), 6, C["border_dim"])
            self.ecg.time_elapsed += 1.0 / FPS; pts = []
            for px in range(436):
                try: current_hr = float(self.vitals.get("HR", "70"))
                except: current_hr = 70.0
                v = self.ecg.get_voltage(self.ecg.time_elapsed - (436 - px) * 0.004, current_hr, self.rhythm)
                pts.append((rx + 2 + px, max(62, min(258, int(160 - v * 56)))))
                
            col = C["ecg_critical"] if self.status == "CRITICAL" or self.rhythm in ("VFIB", "VTACH", "FLATLINE", "ASYSTOLE") else C["ecg_normal"]
            if len(pts) > 1: pygame.draw.lines(self.screen, col, False, pts, 2)
            draw_text(self.screen, self.fonts.mono_xs, self.rhythm, col, rx + 10, 68)
            sweep_x = rx + 2 + int((self.ecg.time_elapsed * 250) % 436)
            pygame.draw.line(self.screen, (*col[:3], 40), (sweep_x, 62), (sweep_x, 258))

            # Vitals Panel
            draw_rounded_rect(self.screen, C["panel"], (rx, 60 + ecg_h + padding, 440, 380), 6, C["border_dim"])
            vitals_render_list = [
                ("HR", self.vitals.get("HR", "--"), "bpm", C["hr_color"]),
                ("BP", self.vitals.get("BP", "--"), "mmHg", C["bp_color"]),
                ("SpO2", self.vitals.get("SpO2", "--"), "%", C["spo2_color"]),
                ("RR", self.vitals.get("RR", "--"), "rpm", C["rr_color"]),
                ("Temp", self.vitals.get("Temp", "--"), "C", C["temp_color"])
            ]
            for i, (label, val, unit, color) in enumerate(vitals_render_list):
                v_y = 60 + ecg_h + padding + 20 + (i * 70)
                draw_text(self.screen, self.fonts.mono_md, f"{label}:", C["text_secondary"], rx + 20, v_y + 10)
                draw_text(self.screen, self.fonts.mono_xl, str(val), color, rx + 100, v_y)
                draw_text(self.screen, self.fonts.mono_sm, unit, C["text_dim"], rx + 300, v_y + 15)

            # Abandon Button
            self.reg_btn("btn_abandon", (rx, oy, 440, 60), "ABANDON CASE", bg=(40, 10, 10), border=C["status_critical"])
            if "btn_abandon" in self._clicked_buttons: self.state = "TRIAGE"

        elif self.state == "DEBRIEF" and self.debrief_data:
            draw_text(self.screen, self.fonts.mono_lg, "CASE DEBRIEF", C["border_active"], 20, 54)
            draw_text(self.screen, self.fonts.mono_xl, f"GRADE: {self.debrief_data.get('grade','?')}", C["ecg_warn"], 20, 100)
            draw_text_wrapped(self.screen, self.fonts.sans_md, self.debrief_data.get("missed_steps",""), C["text_primary"], 20, 150, SCREEN_W - 40)
            self.reg_btn("btn_next_case", (SCREEN_W//2 - 100, SCREEN_H - 64, 200, 44), "NEXT CASE", bg=C["btn_active"])
            if "btn_next_case" in self._clicked_buttons: self.state = "TRIAGE"

        if time.time() < self.notif_until and self.notif_text:
            draw_rounded_rect(self.screen, C["panel2"], (SCREEN_W // 2 - 200, SCREEN_H - 90, 400, 36), 18, self.notif_color)
            draw_text(self.screen, self.fonts.sans_sm, self.notif_text, self.notif_color, SCREEN_W // 2, SCREEN_H - 72, anchor="center")
            
        scaled_surf = pygame.transform.smoothscale(self.screen, self.window.get_size())
        self.window.blit(scaled_surf, (0, 0))
        pygame.display.flip()

    def run(self):
        while True:
            self.clock.tick(FPS)
            self.tick += 1
            self.handle_events()
            self.update_vitals_flow()
            if self.state in ("PROCESSING", "PROCESSING_DEBRIEF") and self.ai and self.ai.result_ready: self.process_action_response()
            if self.state == "LOADING" and self.ai and not self.ai.busy and self.ai.case_queue: self.state = "TRIAGE"
            self.render()

if __name__ == "__main__":
    AkimedsPro().run()