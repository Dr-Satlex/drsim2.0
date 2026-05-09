# akimeds_app/ecg_engine.py
import math
import random

class ECGEngine:
    def __init__(self):
        self.time_elapsed = 0.0
        self._noise_buf = [random.gauss(0, 0.02) for _ in range(512)]
        self._noise_idx = 0

    def _noise(self):
        v = self._noise_buf[self._noise_idx % 512]
        self._noise_idx += 1
        return v

    def _baseline_wander(self, t):
        return (0.04 * math.sin(t * 0.8 + 0.3) + 0.02 * math.sin(t * 0.25) + self._noise())

    def get_voltage(self, t, hr_val, rhythm):
        try: hr = float(hr_val)
        except: hr = 0.0

        bw = self._baseline_wander(t)

        if hr <= 0 or rhythm in ("FLATLINE", "ASYSTOLE"): return bw * 0.5
        if rhythm == "VFIB":
            return (random.gauss(0, 0.6) * math.sin(t * (14 + random.gauss(0, 2))) +
                    random.gauss(0, 0.3) * math.sin(t * (9  + random.gauss(0, 1.5))) + bw)
        
        bps = (hr if hr > 0 else 70) / 60.0
        beat_t = (t * bps) % 1.0
        v = 0.0

        if rhythm == "AFIB":
            beat_t = (t * bps * (1.0 + random.gauss(0, 0.12))) % 1.0
            if 0.23 < beat_t < 0.25: v -= 0.18
            elif 0.25 <= beat_t < 0.28: v += 1.6
            elif 0.28 <= beat_t < 0.31: v -= 0.35
            elif 0.45 < beat_t < 0.60: v += 0.20 * math.sin((beat_t - 0.45) * math.pi / 0.15)
            v += 0.07 * math.sin(t * 38)
            return v + bw

        if rhythm == "VTACH":
            bps = max(160, hr) / 60.0
            beat_t = (t * bps) % 1.0
            if 0.15 < beat_t < 0.45: v += 1.9 * math.sin((beat_t - 0.15) * math.pi / 0.30)
            elif 0.50 < beat_t < 0.75: v -= 0.5 * math.sin((beat_t - 0.50) * math.pi / 0.25)
            return v + bw * 0.5

        if rhythm == "STEMI":
            if 0.10 < beat_t < 0.18: v += 0.14 * math.sin((beat_t - 0.10) * math.pi / 0.08)
            elif 0.22 < beat_t < 0.24: v -= 0.18
            elif 0.24 <= beat_t < 0.27: v += 1.75
            elif 0.27 <= beat_t < 0.30: v -= 0.25
            elif 0.30 <= beat_t < 0.50: v += 0.45 * (1 - (beat_t - 0.30) / 0.20)
            elif 0.45 < beat_t < 0.65: v += 0.50 * math.sin((beat_t - 0.45) * math.pi / 0.20)
            return v + bw

        # Normal Sinus / Default
        if 0.10 < beat_t < 0.18: v += 0.15 * math.sin((beat_t - 0.10) * math.pi / 0.08)
        elif 0.22 < beat_t < 0.24: v -= 0.20
        elif 0.24 <= beat_t < 0.27: v += 1.80 * math.sin((beat_t - 0.24) * math.pi / 0.03)
        elif 0.27 <= beat_t < 0.305: v -= 0.40 * math.sin((beat_t - 0.27) * math.pi / 0.035)
        elif 0.44 < beat_t < 0.62: v += 0.28 * math.sin(((beat_t - 0.44) / 0.18) * math.pi)

        return v + bw