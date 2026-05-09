# akimeds_app/config.py

SCREEN_W, SCREEN_H = 1400, 800
FPS = 60
CONFIG_FILE = "akimeds_config.json"
APP_VERSION = "3.2-Release"

C = {
    "bg":              (4, 6, 10),
    "bg2":             (8, 12, 18),
    "panel":           (11, 17, 26),
    "panel2":          (15, 23, 35),
    "panel_hover":     (20, 30, 46),
    "border":          (25, 38, 55),
    "border_dim":      (18, 27, 40),
    "border_active":   (0, 180, 230),
    "ecg_normal":      (0, 245, 110),
    "ecg_warn":        (255, 195, 0),
    "ecg_critical":    (255, 55, 55),
    "ecg_blue":        (30, 180, 255),
    "hr_color":        (0, 235, 100),
    "bp_color":        (30, 175, 255),
    "spo2_color":      (255, 210, 0),
    "rr_color":        (200, 155, 255),
    "temp_color":      (255, 120, 50),
    "text_primary":    (225, 235, 248),
    "text_secondary":  (140, 162, 185),
    "text_dim":        (75, 95, 115),
    "text_accent":     (0, 200, 255),
    "status_stable":   (0, 210, 110),
    "status_deter":    (255, 185, 0),
    "status_critical": (255, 65, 65),
    "status_flatline": (180, 0, 0),
    "status_resolved": (0, 255, 180),
    "btn":             (16, 25, 38),
    "btn_hover":       (25, 40, 60),
    "btn_active":      (0, 130, 180),
    "input_bg":        (10, 16, 24),
    "input_active":    (12, 20, 32),
    "danger_bg":       (60, 8, 8),
}

STATUS_COLORS = {
    "STABLE":       C["status_stable"],
    "DETERIORATING":C["status_deter"],
    "CRITICAL":     C["status_critical"],
    "FLATLINE":     C["status_flatline"],
}

RHYTHM_MAP = {
    "NSR":      ("Normal Sinus Rhythm",    C["ecg_normal"]),
    "STEMI":    ("ST-Elevation MI",        C["ecg_critical"]),
    "NSTEMI":   ("Non-ST Elevation MI",    C["ecg_warn"]),
    "AFIB":     ("Atrial Fibrillation",    C["ecg_warn"]),
    "SVT":      ("Supraventricular Tach",  C["ecg_warn"]),
    "VTACH":    ("Ventricular Tach",       C["ecg_critical"]),
    "VFIB":     ("Ventricular Fibrillation",C["ecg_critical"]),
    "BRADYCARDIA":("Sinus Bradycardia",    C["ecg_warn"]),
    "HEART_BLOCK":("3rd Degree AV Block",  C["ecg_critical"]),
    "ASYSTOLE": ("Asystole",               C["ecg_critical"]),
    "FLATLINE": ("Asystole / Flatline",    C["ecg_critical"]),
}

DIFFICULTY_SETTINGS = {
    "INTERN":   {"label": "Intern (PGY-1)",  "temp": 0.4, "complexity": "basic"},
    "RESIDENT": {"label": "Resident (PGY-3)","temp": 0.55,"complexity": "intermediate"},
    "FELLOW":   {"label": "Fellow",          "temp": 0.70,"complexity": "advanced"},
    "ATTENDING":{"label": "Attending MD",    "temp": 0.85,"complexity": "expert"},
}

SPECIALTIES = [
    "General Emergency Medicine", "Cardiology — ACS & Arrhythmias",
    "Pulmonology — Respiratory Failure", "Toxicology & Overdose",
    "Trauma & Polytrauma", "Neurology — Stroke & Seizure",
    "Sepsis & Infectious Disease", "Endocrine Emergencies",
    "Obstetric Emergencies", "Pediatric Emergencies",
    "Surgical Abdomen", "Psychiatry — Acute Presentations",
]