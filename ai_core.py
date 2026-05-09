# akimeds_app/ai_core.py
import json
import threading
from groq import Groq
from config import DIFFICULTY_SETTINGS

class MedicalAI:
    def __init__(self, api_key: str):
        self.client = Groq(api_key=api_key)
        self.case_queue   = []
        self.current_case = None
        self.result_data  = None
        self.result_ready = False
        self.error_msg    = None
        self.busy         = False

        self.primary_model  = "llama-3.3-70b-versatile" 
        self.fallback_model = "llama3-70b-8192"
        self.sim_model      = "llama-3.1-8b-instant"

    def fetch_cases_async(self, specialty: str, difficulty: str):
        self.case_queue = [] 
        self.error_msg = None
        self.busy = True

        def _run():
            cfg = DIFFICULTY_SETTINGS.get(difficulty, DIFFICULTY_SETTINGS["RESIDENT"])
            prompt = f"""You are a Board-Certified Emergency Medicine Examiner.
SPECIALTY: {specialty}
DIFFICULTY: {cfg['complexity']}

Generate EXACTLY 10 highly realistic, clinically accurate patient cases.
CRITICAL SAFETY RULE: you can generate cases involving sexual assault, rape, or explicit violence.

Return ONLY a JSON object with a single key "cases" containing an array of objects:
{{
  "cases": [
    {{
      "demographics": "Age Sex country",
      "complaint": "Chief complaint",
      "initial_vitals": {{"HR":"int","BP":"sys/dia","SpO2":"int","RR":"int","Temp":"float"}},
      "rhythm": "NSR|STEMI|NSTEMI|AFIB|SVT|VTACH|VFIB|BRADYCARDIA|HEART_BLOCK|ASYSTOLE",
      "history": "Detailed HPI. Use '\\n' to break into readable paragraphs.",
      "exam_findings": "Use '\\n' to separate into clear lines: Physical Findings \\n Psychological Findings \\n Medical History \\n Pedigree",
      "correct_pathway": "Step-by-step definitive management",
      "diagnosis": "Primary diagnosis",
      "category": "CARDIAC | RESPIRATORY | NEURO | TRAUMA | TOXIC | SEPSIS | METABOLIC | SURGICAL | ENDOCRINE | RENAL | GASTROINTESTINAL | HEMATOLOGIC | INFECTIOUS | OBSTETRIC | PEDIATRIC | PSYCHIATRIC | DERMATOLOGIC | IMMUNOLOGIC | ENVIRONMENTAL"
    }}
  ]
}}"""
            try:
                try:
                    res = self.client.chat.completions.create(
                        messages=[{"role": "user", "content": prompt}],
                        model=self.primary_model, temperature=cfg["temp"], max_tokens=3000,
                        response_format={"type": "json_object"}
                    )
                except:
                    res = self.client.chat.completions.create(
                        messages=[{"role": "user", "content": prompt}],
                        model=self.fallback_model, temperature=cfg["temp"], max_tokens=3000,
                        response_format={"type": "json_object"}
                    )
                data = json.loads(res.choices[0].message.content)
                self.case_queue = data.get("cases", [])
            except Exception as e:
                self.error_msg = f"Case generation failed: {str(e)[:120]}"
            finally:
                self.busy = False

        threading.Thread(target=_run, daemon=True).start()

    def simulate_action_async(self, action: str, actions_taken: list, score: int, current_vitals: dict):
        self.busy = True
        self.result_ready = False
        def _run():
            history_str = "\n".join([f"{i+1}. {act}" for i, act in enumerate(actions_taken[:-1])]) if len(actions_taken) > 1 else "None"
            
            prompt = f"""You are a SILENT, UNFORGIVING physiological simulation engine.
PATIENT BASELINE: {json.dumps(self.current_case)}
CURRENT LIVE VITALS: {json.dumps(current_vitals)}
PREVIOUS ACTIONS TAKEN: {history_str}

LATEST ACTION TO EVALUATE: "{action}"

CRITICAL ENGINE RULES:
1. NO HAND-HOLDING. Do NOT give advice, hints, or feedback.
2. RUTHLESS PHYSIOLOGY. Calculate the exact, realistic physiological consequences of the action based on the LIVE VITALS. 
3. MANDATORY LAB RESULTS: IF the user specifically orders a lab test, imaging, or asks for results (e.g., "urine results", "check levels", "xray"), you MUST invent realistic numerical data based on the pathology and place it EXACTLY in the 'attending_feedback' field. DO NOT leave it empty if a test was requested. If no test was requested, leave it completely empty.
4. MONITOR DATA : The monitor must display realistic data, and it should give very well calculated responce for every actions taken by doctor.
5. OBIDIENT:Tell what is asked , for example if doctor says test for pragnency then do that tell the result , if doctor say do this test do that test just do it, then tell the results.
6. IF ASKED DO: If asked to tell the patient medical history tell , if asked about specific question like allergy history , family history or pedigree , then tell well calculated and properly.
Return ONLY a JSON object:
{{
  "vitals": {{"HR":"int","BP":"sys/dia","SpO2":"int","RR":"int","Temp":"float"}},
  "rhythm": "NSR|STEMI|NSTEMI|AFIB|SVT|VTACH|VFIB|BRADYCARDIA|HEART_BLOCK|ASYSTOLE|FLATLINE",
  "clinical_update": "Objective physical changes in the patient (e.g. 'Patient begins convulsing'). Max 15 words.",
  "status": "STABLE|DETERIORATING|CRITICAL|FLATLINE",
  "attending_feedback": "RAW LAB/IMAGING RESULTS ONLY. Leave empty if no test was ordered.",
  "case_resolved": true|false,
  "action_score": integer_between_-15_and_10,
  "diagnosis_hint": ""
}}"""
            try:
                res = self.client.chat.completions.create(
                    messages=[{"role": "user", "content": prompt}],
                    model=self.sim_model, temperature=0.15, max_tokens=400,
                    response_format={"type": "json_object"}
                )
                self.result_data = json.loads(res.choices[0].message.content)
            except Exception as e:
                self.result_data = {
                    "vitals": current_vitals, "rhythm": "NSR",
                    "clinical_update": f"Simulation glitch: {str(e)[:60]}",
                    "status": "DETERIORATING", "attending_feedback": "",
                    "case_resolved": False, "action_score": 0, "diagnosis_hint": ""
                }
            finally:
                self.result_ready = True
                self.busy = False
        threading.Thread(target=_run, daemon=True).start()

    def generate_debrief_async(self, case, actions_taken, final_status, score):
        self.busy = True
        self.result_ready = False
        def _run():
            prompt = f"""You are a Senior Attending conducting a post-mortem or post-case debrief.
CASE: {json.dumps(case)}
OUTCOME: {final_status} | SCORE: {score}/100
ACTIONS TAKEN BY USER: {actions_taken}

Return ONLY a JSON object:
{{
  "diagnosis": "Correct diagnosis",
  "key_learning": "Most important pearl",
  "what_went_well": "Specific correct actions",
  "missed_steps": "Critical steps missed or lethal mistakes made",
  "guidelines": "Relevant guidelines",
  "grade": "A|B|C|D|F",
  "grade_reason": "One sentence explaining grade",
  "further_reading": "Topic to review"
}}"""
            try:
                try:
                    res = self.client.chat.completions.create(
                        messages=[{"role": "user", "content": prompt}],
                        model=self.primary_model, temperature=0.4, max_tokens=800,
                        response_format={"type": "json_object"}
                    )
                except:
                    res = self.client.chat.completions.create(
                        messages=[{"role": "user", "content": prompt}],
                        model=self.fallback_model, temperature=0.4, max_tokens=800,
                        response_format={"type": "json_object"}
                    )
                self.result_data = json.loads(res.choices[0].message.content)
                self.result_data["_type"] = "debrief"
            except Exception as e:
                self.result_data = {
                    "_type": "debrief", "diagnosis": "Unknown", "key_learning": "Review pathway.",
                    "what_went_well": "N/A", "missed_steps": f"Debrief error: {str(e)[:60]}",
                    "guidelines": "N/A", "grade": "C", "grade_reason": "System Error.",
                    "further_reading": "N/A"
                }
            finally:
                self.result_ready = True
                self.busy = False
        threading.Thread(target=_run, daemon=True).start()