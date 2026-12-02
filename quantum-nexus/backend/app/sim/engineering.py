"""Ingénierie : circuits, signal, asservissement, thermique, décroissance radioactive, diffusion neutronique."""
from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy import signal
from scipy.integrate import solve_ivp
from scipy.linalg import solve_banded

from app.core.i18n import t
from app.sim.base import Param, ParamError, Result, Simulation, downsample, register


# =========================================================================== circuits RC / RL / RLC
@register
class RLCCircuit(Simulation):
    id = "rlc-circuit"
    domain = "engineering"
    title = t("Circuits RC, RL et RLC série", "Series RC, RL and RLC circuits")
    summary = t("Réponse indicielle et sinusoïdale, régimes d'amortissement, résonance, facteur de qualité, diagramme de Bode.",
                "Step and sine response, damping regimes, resonance, quality factor, Bode diagram.")
    equations = [
        r"RC:\ \tau\dot v_C + v_C = v_{in},\ \tau=RC\qquad RL:\ L\dot i + Ri = v_{in}",
        r"RLC:\ LC\,\ddot v_C + RC\,\dot v_C + v_C = v_{in},\quad \omega_0=\frac{1}{\sqrt{LC}},\ \zeta=\frac R2\sqrt{\frac CL},\ Q=\frac1R\sqrt{\frac LC}",
        r"H_{RC}(s)=\frac{1}{1+sRC},\quad H_{RL}(s)=\frac{R}{R+sL}\ (v_R),\quad H_{RLC}(s)=\frac{1}{LCs^2+RCs+1}\ (v_C)",
    ]
    assumptions = [
        t("Composants idéaux linéaires, source de tension idéale.", "Ideal linear components, ideal voltage source."),
        t("Conditions initiales nulles (circuit déchargé).", "Zero initial conditions (discharged circuit)."),
        t("Sortie : tension du condensateur (RC, RLC) ou de la résistance (RL).", "Output: capacitor voltage (RC, RLC) or resistor voltage (RL)."),
    ]
    explanation = t(
        "L'équation différentielle du circuit est intégrée numériquement (Radau, tolérance 1e-10) et comparée à la "
        "solution analytique : exponentielle pour RC/RL, et, pour RLC, régime pseudo-périodique ($\\zeta<1$), critique "
        "($\\zeta=1$) ou apériodique ($\\zeta>1$). Le diagramme de Bode est calculé directement depuis $H(j\\omega)$ et "
        "vérifié avec `scipy.signal`. À la résonance, $|H_{RLC}(j\\omega_0)| = Q$.",
        "The circuit ODE is integrated numerically (Radau, tolerance 1e-10) and compared with the analytic solution: "
        "exponential for RC/RL and, for RLC, underdamped ($\\zeta<1$), critically damped ($\\zeta=1$) or overdamped "
        "($\\zeta>1$). The Bode diagram is computed directly from $H(j\\omega)$ and cross-checked with `scipy.signal`. At "
        "resonance $|H_{RLC}(j\\omega_0)| = Q$.")
    params = [
        Param("circuit", t("Circuit", "Circuit"), "RLC", kind="choice", choices=["RC", "RL", "RLC"]),
        Param("source", t("Source", "Source"), "step", kind="choice", choices=["step", "sine"]),
        Param("R", t("Résistance R", "Resistance R"), 100.0, unit="Ω", min=0.01, max=1e7, log=True),
        Param("L", t("Inductance L", "Inductance L"), 10.0, unit="mH", min=1e-4, max=1e5, log=True),
        Param("C", t("Capacité C", "Capacitance C"), 1.0, unit="µF", min=1e-6, max=1e5, log=True),
        Param("V0", t("Amplitude V₀", "Amplitude V₀"), 1.0, unit="V", min=1e-6, max=1e4),
        Param("f", t("Fréquence (source sinusoïdale)", "Frequency (sine source)"), 1000.0, unit="Hz", min=1e-3, max=1e9, log=True),
        Param("t_max", t("Durée", "Duration"), 2.0, unit="ms", min=1e-6, max=1e6, log=True),
    ]
    references = ["P. Horowitz & W. Hill, The Art of Electronics, 3rd ed. (CUP, 2015)",
                  "C. K. Alexander & M. N. O. Sadiku, Fundamentals of Electric Circuits (McGraw-Hill)"]
    tags = ["ode", "bode", "resonance"]

    def compute(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:
        ck = p["circuit"]
        R, L, C, V0 = p["R"], p["L"] * 1e-3, p["C"] * 1e-6, p["V0"]
        T = p["t_max"] * 1e-3
        w = 2 * math.pi * p["f"]
        vin = (lambda tt: V0 * np.ones_like(np.asarray(tt, dtype=float))) if p["source"] == "step" else (lambda tt: V0 * np.sin(w * np.asarray(tt, dtype=float)))
        if ck == "RLC":
            num, den = [1.0], [L * C, R * C, 1.0]
            w0 = 1 / math.sqrt(L * C)
            zeta = R / 2 * math.sqrt(C / L)
            tau_slow = 1 / (zeta * w0) if zeta <= 1 else 1 / (w0 * (zeta - math.sqrt(zeta**2 - 1)))
            f_rhs = lambda tt, y: [y[1], (float(vin(tt)) - R * C * y[1] - y[0]) / (L * C)]  # noqa: E731
            y0 = [0.0, 0.0]
        elif ck == "RC":
            num, den = [1.0], [R * C, 1.0]
            tau_slow = R * C
            f_rhs = lambda tt, y: [(float(vin(tt)) - y[0]) / (R * C)]  # noqa: E731
            y0 = [0.0]
        else:
            num, den = [R], [L, R]
            tau_slow = L / R
            f_rhs = lambda tt, y: [(float(vin(tt)) - R * y[0]) / L]  # noqa: E731
            y0 = [0.0]
        tt = np.linspace(0, T, 3000)
        fast = min(tau_slow, 1 / w if p["source"] == "sine" else tau_slow)
        if T / fast > 1e6:
            raise ParamError("durée trop longue devant la constante de temps (> 1e6)")
        sol = solve_ivp(f_rhs, (0, T), y0, method="Radau", t_eval=tt, rtol=1e-10, atol=1e-12 * V0, max_step=fast / 5)
        y = sol.y[0] if ck != "RL" else R * sol.y[0]
        out_label = "v_R" if ck == "RL" else "v_C"
        res.scalar("tau", tau_slow * 1e3, "ms", t("Constante de temps (lente)", "Time constant (slowest)"))
        if ck == "RLC":
            res.scalar("f0", w0 / (2 * math.pi), "Hz", t("Fréquence propre f₀", "Natural frequency f₀"))
            res.scalar("zeta", zeta, "", t("Amortissement ζ", "Damping ratio ζ"))
            res.scalar("Q", 1 / (2 * zeta), "", t("Facteur de qualité Q", "Quality factor Q"))
            regime = "pseudo-périodique / underdamped" if zeta < 1 - 1e-9 else ("critique / critical" if abs(zeta - 1) <= 1e-9 else "apériodique / overdamped")
            res.note(t(f"Régime : {regime}", f"Regime: {regime}"))
        else:
            res.scalar("fc", 1 / (2 * math.pi * tau_slow), "Hz", t("Fréquence de coupure f_c", "Cut-off frequency f_c"))
        # Solution analytique (échelon)
        if p["source"] == "step":
            if ck in ("RC", "RL"):
                exact = V0 * (1 - np.exp(-tt / tau_slow))
            else:
                a = zeta * w0
                if zeta < 1 - 1e-9:
                    wd = w0 * math.sqrt(1 - zeta**2)
                    exact = V0 * (1 - np.exp(-a * tt) * (np.cos(wd * tt) + a / wd * np.sin(wd * tt)))
                elif abs(zeta - 1) <= 1e-9:
                    exact = V0 * (1 - np.exp(-a * tt) * (1 + a * tt))
                else:
                    s1 = -a + w0 * math.sqrt(zeta**2 - 1)
                    s2 = -a - w0 * math.sqrt(zeta**2 - 1)
                    exact = V0 * (1 + (s2 * np.exp(s1 * tt) - s1 * np.exp(s2 * tt)) / (s1 - s2))
            err = float(np.max(np.abs(y - exact)))
            res.check(t("Réponse indicielle : ODE vs analytique", "Step response: ODE vs analytic"), err, 0.0, tol=1e-6 * V0, mode="abs",
                      unit="V", reference_label="solution exacte")
            res.error(t("Écart max ODE/analytique", "Max ODE/analytic deviation"), err, t("Radau rtol 1e-10", "Radau rtol 1e-10"))
        else:
            H = np.polyval(num, 1j * w) / np.polyval(den, 1j * w)
            amp_th = V0 * abs(H)
            if T > 12 * tau_slow and T > 2 / p["f"]:
                last = tt > T - 1 / p["f"]
                amp_num = float(np.max(np.abs(y[last])))
                res.check(t("Amplitude en régime permanent vs |H(jω)|·V₀", "Steady-state amplitude vs |H(jω)|·V₀"),
                          amp_num, amp_th, tol=2e-3, unit="V", reference_label="|H(jω)| V₀")
            else:
                res.note(t("Durée trop courte pour atteindre le régime permanent (t_max > 12τ et > 2 périodes requis).",
                           "Duration too short to reach steady state (t_max > 12τ and > 2 periods required)."))
            res.scalar("gain", abs(H), "", t("Gain |H(jω)|", "Gain |H(jω)|"))
            res.scalar("phase", math.degrees(np.angle(H)), "°", t("Phase arg H(jω)", "Phase arg H(jω)"))
        idx = downsample(tt, 800)
        res.plot("response", t("Réponse temporelle", "Time response"), "t [ms]", "tension / voltage [V]",
                 [{"name": "v_in", "x": tt[idx] * 1e3, "y": vin(tt[idx]), "mode": "lines", "dash": "dot"},
                  {"name": f"{out_label} (ODE)", "x": tt[idx] * 1e3, "y": y[idx], "mode": "lines"}]
                 + ([{"name": f"{out_label} (exact)", "x": tt[idx] * 1e3, "y": exact[idx], "mode": "lines", "dash": "dash"}] if p["source"] == "step" else []))
        # Bode
        wc = w0 if ck == "RLC" else 1 / tau_slow
        ws = np.logspace(math.log10(wc) - 3, math.log10(wc) + 3, 600)
        Hd = np.polyval(num, 1j * ws) / np.polyval(den, 1j * ws)
        _, Hs = signal.freqs(num, den, worN=ws)
        res.check(t("Bode direct vs scipy.signal", "Direct Bode vs scipy.signal"), float(np.max(np.abs(Hd - Hs))), 0.0, tol=1e-9, mode="abs")
        if ck == "RLC":
            Hw0 = abs(np.polyval(num, 1j * w0) / np.polyval(den, 1j * w0))
            res.check(t("|H(jω₀)| = Q", "|H(jω₀)| = Q"), Hw0, 1 / (2 * zeta), tol=1e-9, reference_label="Q")
        else:
            Hc = abs(np.polyval(num, 1j / tau_slow) / np.polyval(den, 1j / tau_slow))
            res.check(t("Gain à f_c : −3,0103 dB", "Gain at f_c: −3.0103 dB"), 20 * math.log10(Hc), -10 * math.log10(2), tol=1e-9, mode="abs", unit="dB")
        fr = ws / (2 * math.pi)
        res.plot("bode_mag", t("Bode — module", "Bode — magnitude"), "f [Hz]", "|H| [dB]",
                 [{"name": "|H(jω)|", "x": fr, "y": 20 * np.log10(np.abs(Hd)), "mode": "lines"}], log_x=True)
        res.plot("bode_phase", t("Bode — phase", "Bode — phase"), "f [Hz]", "φ [°]",
                 [{"name": "arg H(jω)", "x": fr, "y": np.degrees(np.unwrap(np.angle(Hd))), "mode": "lines"}], log_x=True)


# =========================================================================== Fourier / signal
@register
class SignalFourier(Simulation):
    id = "signal-fourier"
    domain = "engineering"
    title = t("Traitement du signal et transformée de Fourier", "Signal processing and Fourier transform")
    summary = t("Synthèse de signaux, spectre FFT, fenêtrage, théorème de Parseval, repliement, filtre de Butterworth.",
                "Signal synthesis, FFT spectrum, windowing, Parseval's theorem, aliasing, Butterworth filter.")
    equations = [
        r"X_k = \sum_{n=0}^{N-1} x_n e^{-2i\pi kn/N},\qquad f_k = k\,\frac{f_s}{N}",
        r"\sum_n |x_n|^2 = \frac1N\sum_k |X_k|^2\quad\text{(Parseval)}",
        r"f_{\text{alias}} = \left|f - f_s\,\mathrm{round}(f/f_s)\right|,\qquad |H_{\text{Butterworth}}(f_c)| = 1/\sqrt2",
    ]
    assumptions = [
        t("Échantillonnage uniforme à f_s ; transformée discrète (périodisation implicite).", "Uniform sampling at f_s; discrete transform (implicit periodisation)."),
        t("Bruit gaussien blanc reproductible (graine).", "Reproducible white Gaussian noise (seed)."),
        t("Filtre numérique Butterworth (transformation bilinéaire, scipy.signal).", "Digital Butterworth filter (bilinear transform, scipy.signal)."),
    ]
    explanation = t(
        "La FFT décompose le signal échantillonné en fréquences. Une fréquence supérieure à $f_s/2$ (Nyquist) est "
        "repliée : la simulation prédit la fréquence apparente et vérifie qu'elle correspond au pic mesuré. Le fenêtrage "
        "réduit les fuites spectrales. L'égalité de Parseval est vérifiée à la précision machine, et le gain du filtre "
        "de Butterworth à la fréquence de coupure vaut exactement $1/\\sqrt2$ (−3 dB).",
        "The FFT decomposes the sampled signal into frequencies. A frequency above $f_s/2$ (Nyquist) is aliased: the "
        "simulation predicts the apparent frequency and checks it against the measured peak. Windowing reduces spectral "
        "leakage. Parseval's identity is checked to machine precision, and the Butterworth filter gain at the cut-off "
        "frequency is exactly $1/\\sqrt2$ (−3 dB).")
    params = [
        Param("signal", t("Signal", "Signal"), "sines", kind="choice", choices=["sines", "square", "chirp", "sines+noise"]),
        Param("f1", t("Fréquence f₁", "Frequency f₁"), 50.0, unit="Hz", min=0.01, max=1e6, log=True),
        Param("f2", t("Fréquence f₂ (ou fin du chirp)", "Frequency f₂ (or chirp end)"), 120.0, unit="Hz", min=0.01, max=1e6, log=True),
        Param("A2", t("Amplitude relative de f₂", "Relative amplitude of f₂"), 0.5, min=0.0, max=10.0),
        Param("noise", t("Écart-type du bruit", "Noise standard deviation"), 0.5, min=0.0, max=10.0),
        Param("fs", t("Fréquence d'échantillonnage f_s", "Sampling frequency f_s"), 1000.0, unit="Hz", min=1.0, max=1e7, log=True),
        Param("duration", t("Durée", "Duration"), 1.0, unit="s", min=1e-4, max=100.0, log=True),
        Param("window", t("Fenêtre", "Window"), "hann", kind="choice", choices=["rect", "hann", "hamming", "blackman"]),
        Param("cutoff", t("Coupure du filtre passe-bas", "Low-pass cut-off"), 80.0, unit="Hz", min=0.01, max=1e7, log=True),
        Param("order", t("Ordre du filtre", "Filter order"), 4, kind="int", min=1, max=12),
    ]
    references = ["A. V. Oppenheim & R. W. Schafer, Discrete-Time Signal Processing, 3rd ed. (Pearson, 2010)",
                  "F. J. Harris, Proc. IEEE 66, 51 (1978) — windows"]
    stochastic = True
    tags = ["fft", "filter", "parseval"]

    def compute(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:
        fs, Tt = p["fs"], p["duration"]
        N = int(round(fs * Tt))
        if N < 16 or N > 2_000_000:
            raise ParamError("nombre d'échantillons f_s × durée hors de [16, 2e6]")
        tt = np.arange(N) / fs
        f1, f2 = p["f1"], p["f2"]
        sg = p["signal"]
        if sg in ("sines", "sines+noise"):
            x = np.sin(2 * math.pi * f1 * tt) + p["A2"] * np.sin(2 * math.pi * f2 * tt)
            if sg == "sines+noise":
                x = x + rng.normal(0, p["noise"], N)
        elif sg == "square":
            x = signal.square(2 * math.pi * f1 * tt)
        else:
            x = signal.chirp(tt, f0=f1, t1=Tt, f1=f2, method="linear")
        win = np.ones(N) if p["window"] == "rect" else signal.get_window(p["window"], N)
        X = np.fft.rfft(x)
        Xf = np.fft.fft(x)
        parseval = abs(np.sum(x**2) - np.sum(np.abs(Xf) ** 2) / N) / max(np.sum(x**2), 1e-300)
        res.check(t("Théorème de Parseval", "Parseval's theorem"), float(parseval), 0.0, tol=1e-10, mode="abs")
        freqs = np.fft.rfftfreq(N, 1 / fs)
        Xw = np.fft.rfft(x * win)
        amp = 2 * np.abs(Xw) / np.sum(win)  # amplitude d'une sinusoïde (fenêtre corrigée)
        nyq = fs / 2
        res.scalar("nyquist", nyq, "Hz", t("Fréquence de Nyquist", "Nyquist frequency"))
        res.scalar("df", fs / N, "Hz", t("Résolution spectrale", "Spectral resolution"))
        if sg in ("sines", "sines+noise", "square"):
            f_alias = abs(f1 - fs * round(f1 / fs))
            if f1 > nyq:
                res.note(t(f"f₁ > f_s/2 : repliement, fréquence apparente {f_alias:.4g} Hz.", f"f₁ > f_s/2: aliasing, apparent frequency {f_alias:.4g} Hz."))
            k = int(np.argmax(amp[1:]) + 1)
            # interpolation parabolique sur le log de l'amplitude
            if 1 <= k < len(amp) - 1:
                a0, a1, a2 = np.log(amp[k - 1] + 1e-300), np.log(amp[k] + 1e-300), np.log(amp[k + 1] + 1e-300)
                den = a0 - 2 * a1 + a2
                off = 0.5 * (a0 - a2) / den if den != 0 else 0.0
            else:
                off = 0.0
            f_peak = (k + off) * fs / N
            res.scalar("f_peak", f_peak, "Hz", t("Pic principal mesuré", "Measured main peak"))
            main_is_f1 = sg == "square" or p["A2"] < 1  # f₁ est le pic dominant
            if main_is_f1 and 2 * fs / N < f_alias < nyq - 2 * fs / N:
                res.check(t("Pic FFT vs fréquence (repliée) attendue", "FFT peak vs expected (aliased) frequency"), f_peak, f_alias,
                          tol=fs / N, mode="abs", unit="Hz", reference_label="f₁ (alias)")
        # filtre
        if p["cutoff"] >= nyq:
            res.note(t("Coupure ≥ Nyquist : filtre non appliqué.", "Cut-off ≥ Nyquist: filter not applied."))
            y = x
        else:
            sos = signal.butter(p["order"], p["cutoff"], btype="low", fs=fs, output="sos")
            y = signal.sosfiltfilt(sos, x) if N > 3 * (2 * len(sos) + 1) else signal.sosfilt(sos, x)
            wf, H = signal.sosfreqz(sos, worN=4096, fs=fs)
            _, Hc = signal.sosfreqz(sos, worN=[p["cutoff"]], fs=fs)
            res.check(t("Butterworth : |H(f_c)| = 1/√2", "Butterworth: |H(f_c)| = 1/√2"), float(abs(Hc[0])), 1 / math.sqrt(2), tol=1e-6)
            res.plot("filter", t("Réponse en fréquence du filtre", "Filter frequency response"), "f [Hz]", "|H| [dB]",
                     [{"name": f"Butterworth n={p['order']}", "x": wf[1:], "y": 20 * np.log10(np.maximum(np.abs(H[1:]), 1e-12)), "mode": "lines"}], log_x=True)
        res.error(t("Résidu relatif de Parseval", "Parseval relative residual"), float(parseval), t("Arrondi flottant", "Floating-point round-off"))
        idx = np.arange(min(N, 800))
        res.plot("time", t("Signal (début)", "Signal (start)"), "t [s]", "x",
                 [{"name": "x(t)", "x": tt[idx], "y": x[idx], "mode": "lines"},
                  {"name": "filtré / filtered", "x": tt[idx], "y": y[idx], "mode": "lines"}])
        fi = downsample(freqs, 800)
        res.plot("spectrum", t("Spectre d'amplitude (fenêtré)", "Amplitude spectrum (windowed)"), "f [Hz]", "amplitude",
                 [{"name": f"|X(f)| ({p['window']})", "x": freqs[fi], "y": amp[fi], "mode": "lines"},
                  {"name": "filtré / filtered", "x": freqs[fi], "y": (2 * np.abs(np.fft.rfft(y * win)) / np.sum(win))[fi], "mode": "lines"}], log_y=True)
        if N <= 400_000:
            f_s, t_s, S = signal.spectrogram(x, fs=fs, nperseg=min(256, N // 4))
            ss_f = max(1, len(f_s) // 100)
            ss_t = max(1, len(t_s) // 100)
            res.field_("spectrogram", "heatmap", t("Spectrogramme", "Spectrogram"),
                       {"x": t_s[::ss_t].tolist(), "y": f_s[::ss_f].tolist(), "z": (10 * np.log10(S[::ss_f, ::ss_t] + 1e-20)).tolist(),
                        "x_label": "t [s]", "y_label": "f [Hz]", "z_label": "dB", "colorscale": "Viridis"})


# =========================================================================== PID
@register
class PIDControl(Simulation):
    id = "pid-control"
    domain = "engineering"
    title = t("Asservissement PID", "PID control loop")
    summary = t("Boucle fermée PID sur un procédé du 1er ou 2e ordre (avec retard de Padé) : réponse indicielle, marges de stabilité.",
                "Closed-loop PID on a first- or second-order plant (with Padé delay): step response, stability margins.")
    equations = [
        r"C(s) = K_p + \frac{K_i}{s} + \frac{K_d s}{T_f s + 1}",
        r"G_1(s) = \frac{K}{\tau s + 1},\qquad G_2(s) = \frac{K\omega_n^2}{s^2+2\zeta\omega_n s+\omega_n^2},\qquad e^{-\theta s}\approx\frac{1-\theta s/2}{1+\theta s/2}",
        r"T(s) = \frac{C(s)G(s)}{1+C(s)G(s)},\qquad y(\infty) = \lim_{s\to0} T(s)\quad\text{(valeur finale)}",
    ]
    assumptions = [
        t("Systèmes linéaires invariants ; consigne en échelon unité.", "Linear time-invariant systems; unit step set-point."),
        t("Retard pur approché par Padé d'ordre 1.", "Pure delay approximated by first-order Padé."),
        t("Dérivée filtrée (constante T_f) pour rendre le correcteur propre.", "Filtered derivative (time constant T_f) to make the controller proper."),
    ]
    explanation = t(
        "La fonction de transfert en boucle fermée est construite par algèbre polynomiale, puis sa réponse indicielle est "
        "calculée de deux façons indépendantes (`scipy.signal.step` et intégration d'une réalisation d'état par Runge–Kutta). "
        "La valeur finale est comparée au théorème de la valeur finale : avec une action intégrale, l'erreur statique est "
        "nulle. Les marges de gain et de phase sont lues sur la réponse en fréquence de la boucle ouverte.",
        "The closed-loop transfer function is built by polynomial algebra, and its step response is computed in two "
        "independent ways (`scipy.signal.step` and Runge–Kutta integration of a state-space realisation). The final value "
        "is compared with the final value theorem: with integral action the steady-state error vanishes. Gain and phase "
        "margins are read from the open-loop frequency response.")
    params = [
        Param("plant", t("Procédé", "Plant"), "second_order", kind="choice", choices=["first_order", "second_order"]),
        Param("K", t("Gain statique K", "Static gain K"), 1.0, min=0.001, max=1000.0),
        Param("tau", t("Constante de temps τ (1er ordre)", "Time constant τ (1st order)"), 1.0, unit="s", min=1e-3, max=1e4),
        Param("wn", t("Pulsation propre ωₙ (2e ordre)", "Natural frequency ωₙ (2nd order)"), 2.0, unit="rad/s", min=1e-3, max=1e4),
        Param("zeta", t("Amortissement ζ (2e ordre)", "Damping ζ (2nd order)"), 0.3, min=0.0, max=10.0),
        Param("delay", t("Retard θ", "Delay θ"), 0.0, unit="s", min=0.0, max=100.0),
        Param("Kp", t("Gain proportionnel Kp", "Proportional gain Kp"), 2.0, min=0.0, max=1e4),
        Param("Ki", t("Gain intégral Ki", "Integral gain Ki"), 1.0, unit="1/s", min=0.0, max=1e4),
        Param("Kd", t("Gain dérivé Kd", "Derivative gain Kd"), 0.5, unit="s", min=0.0, max=1e4),
        Param("Tf", t("Filtre de dérivée T_f", "Derivative filter T_f"), 0.01, unit="s", min=1e-5, max=10.0, log=True),
        Param("t_max", t("Durée", "Duration"), 20.0, unit="s", min=0.01, max=1e5),
    ]
    references = ["K. J. Åström & R. M. Murray, Feedback Systems (Princeton, 2008)",
                  "K. Ogata, Modern Control Engineering, 5th ed. (Pearson, 2010)"]
    tags = ["control", "pid", "bode", "margins"]

    def compute(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:
        K = p["K"]
        if p["plant"] == "first_order":
            gn, gd = np.array([K]), np.array([p["tau"], 1.0])
        else:
            wn, z = p["wn"], p["zeta"]
            gn, gd = np.array([K * wn**2]), np.array([1.0, 2 * z * wn, wn**2])
        if p["delay"] > 0:
            th = p["delay"]
            gn = np.polymul(gn, [-th / 2, 1.0])
            gd = np.polymul(gd, [th / 2, 1.0])
        Kp, Ki, Kd, Tf = p["Kp"], p["Ki"], p["Kd"], p["Tf"]
        # C = [Kp s (Tf s+1) + Ki (Tf s+1) + Kd s²] / [s (Tf s+1)]
        cn = np.polyadd(np.polyadd(np.polymul([Kp, 0.0], [Tf, 1.0]), np.polymul([Ki], [Tf, 1.0])), [Kd, 0.0, 0.0])
        cd = np.polymul([1.0, 0.0], [Tf, 1.0])
        if Ki == 0:  # pas d'intégrateur : simplifier le pôle en 0
            cn = np.polyadd(np.polymul([Kp], [Tf, 1.0]), [Kd, 0.0])
            cd = np.array([Tf, 1.0])
        ln, ld = np.polymul(cn, gn), np.polymul(cd, gd)
        tn, td = ln, np.polyadd(ld, ln)
        tn = np.trim_zeros(tn, "f"); td = np.trim_zeros(td, "f")
        poles = np.roots(td)
        stable = bool(np.all(poles.real < -1e-12))
        res.scalar("stable", 1.0 if stable else 0.0, "", t("Boucle fermée stable (1 = oui)", "Closed loop stable (1 = yes)"))
        res.table("poles", t("Pôles en boucle fermée", "Closed-loop poles"), ["Re", "Im"], [[float(z.real), float(z.imag)] for z in poles])
        tt = np.linspace(0, p["t_max"], 4000)
        sys = signal.lti(tn, td)
        _, y = signal.step(sys, T=tt)
        # vérification indépendante : réalisation d'état + RK45
        A, B, Cm, D = signal.tf2ss(tn, td)
        fsol = solve_ivp(lambda _t, xx: A @ xx + B[:, 0], (0, p["t_max"]), np.zeros(A.shape[0]), t_eval=tt, rtol=1e-9, atol=1e-12, method="DOP853")
        if fsol.success and np.all(np.isfinite(fsol.y)):
            y2 = (Cm @ fsol.y)[0] + D[0, 0]
            scale = max(1.0, float(np.max(np.abs(y))))
            res.check(t("Réponse indicielle : signal.step vs intégration d'état", "Step response: signal.step vs state integration"),
                      float(np.max(np.abs(y - y2))) / scale, 0.0, tol=1e-5, mode="abs")
        if not stable:
            res.note(t("Boucle fermée instable : réponse divergente (pôle à partie réelle ≥ 0).", "Unstable closed loop: diverging response (pole with Re ≥ 0)."))
        else:
            y_inf = float(np.polyval(tn, 0) / np.polyval(td, 0))
            res.scalar("y_final_theory", y_inf, "", t("Valeur finale théorique", "Theoretical final value"))
            res.scalar("ss_error", 1 - y_inf, "", t("Erreur statique", "Steady-state error"))
            slowest = float(np.max(poles.real))
            if p["t_max"] > 6 / abs(slowest):  # résidu du mode le plus lent ≲ e^{-6}
                res.check(t("Valeur finale vs théorème de la valeur finale", "Final value vs final value theorem"), float(y[-1]), y_inf,
                          tol=5e-3 * max(1.0, abs(y_inf)), mode="abs", reference_label="lim T(s), s→0")
            else:
                res.note(t("Durée insuffisante pour atteindre le régime permanent.", "Duration too short to reach steady state."))
            # métriques
            yf = y_inf if y_inf != 0 else 1.0
            try:
                t10 = tt[np.argmax(y >= 0.1 * yf)]; t90 = tt[np.argmax(y >= 0.9 * yf)]
                res.scalar("rise_time", float(t90 - t10), "s", t("Temps de montée (10–90 %)", "Rise time (10–90 %)"))
            except IndexError:
                pass
            res.scalar("overshoot", max(0.0, float((np.max(y) - yf) / abs(yf) * 100)), "%", t("Dépassement", "Overshoot"))
            outside = np.where(np.abs(y - yf) > 0.02 * abs(yf))[0]
            if len(outside) and outside[-1] < len(tt) - 1:
                res.scalar("settling_time", float(tt[outside[-1] + 1]), "s", t("Temps de réponse à 2 %", "2 % settling time"))
        # marges
        ws = np.logspace(-3, 4, 4000)
        Lw = np.polyval(ln, 1j * ws) / np.polyval(ld, 1j * ws)
        mag = np.abs(Lw)
        ph = np.degrees(np.unwrap(np.angle(Lw)))
        gc = np.where((mag[:-1] >= 1) & (mag[1:] < 1))[0]
        if len(gc):
            i = gc[0]
            pm = 180 + float(np.interp(0, [-math.log(mag[i]), -math.log(mag[i + 1])], [ph[i], ph[i + 1]]))
            res.scalar("phase_margin", pm, "°", t("Marge de phase", "Phase margin"))
            res.scalar("w_gc", float(ws[i]), "rad/s", t("Pulsation de coupure", "Gain crossover"))
        pc = np.where((ph[:-1] > -180) & (ph[1:] <= -180))[0]
        if len(pc):
            i = pc[0]
            gm = -20 * math.log10(float(np.interp(-180, [ph[i + 1], ph[i]], [mag[i + 1], mag[i]])))
            res.scalar("gain_margin", gm, "dB", t("Marge de gain", "Gain margin"))
        res.error(t("Écart entre deux intégrations indépendantes", "Deviation between two independent integrations"),
                  float(np.max(np.abs(y - y2))) if fsol.success else float("nan"), t("signal.step vs DOP853", "signal.step vs DOP853"))
        idx = downsample(tt, 800)
        res.plot("step", t("Réponse indicielle en boucle fermée", "Closed-loop step response"), "t [s]", "y",
                 [{"name": "y(t)", "x": tt[idx], "y": y[idx], "mode": "lines"},
                  {"name": "consigne / set-point", "x": [0, p["t_max"]], "y": [1, 1], "mode": "lines", "dash": "dash"}])
        res.plot("bode_ol_mag", t("Boucle ouverte — module", "Open loop — magnitude"), "ω [rad/s]", "|L| [dB]",
                 [{"name": "|C G|", "x": ws[::5], "y": 20 * np.log10(np.maximum(mag[::5], 1e-300)), "mode": "lines"}], log_x=True)
        res.plot("bode_ol_phase", t("Boucle ouverte — phase", "Open loop — phase"), "ω [rad/s]", "φ [°]",
                 [{"name": "arg C G", "x": ws[::5], "y": ph[::5], "mode": "lines"}], log_x=True)


# =========================================================================== transferts thermiques
@register
class HeatTransfer(Simulation):
    id = "heat-transfer"
    domain = "engineering"
    title = t("Transferts thermiques : paroi multicouche et refroidissement", "Heat transfer: multilayer wall and cooling")
    summary = t("Conduction stationnaire (résistances thermiques en série) et refroidissement transitoire (capacité localisée, nombre de Biot).",
                "Steady conduction (thermal resistances in series) and transient cooling (lumped capacitance, Biot number).")
    equations = [
        r"q = \frac{T_{\infty,i}-T_{\infty,e}}{R_{\text{tot}}},\quad R_{\text{tot}} = \frac1{h_i}+\sum_k\frac{e_k}{\lambda_k}+\frac1{h_e}\ \ [\mathrm{m^2K/W}]",
        r"\rho c\,\frac{\partial T}{\partial t} = \lambda\frac{\partial^2T}{\partial x^2},\quad -\lambda\partial_xT|_{s} = h\,(T_s-T_\infty)",
        r"\text{Bi} = \frac{hL_c}{\lambda},\qquad T(t) = T_\infty + (T_0-T_\infty)\,e^{-t/\tau},\ \tau=\frac{\rho cL_c}{h}\ \ (\text{Bi}<0.1)",
    ]
    assumptions = [
        t("Conduction 1D, propriétés constantes, contact parfait entre couches.", "1D conduction, constant properties, perfect contact between layers."),
        t("Convection décrite par des coefficients h constants ; pas de rayonnement.", "Convection via constant coefficients h; no radiation."),
        t("Refroidissement : plaque de demi-épaisseur L_c refroidie sur ses deux faces.", "Cooling: slab of half-thickness L_c cooled on both faces."),
        t("Propriétés de matériaux par défaut : valeurs typiques de l'aluminium, indicatives.", "Default material properties: typical, indicative values for aluminium."),
    ]
    explanation = t(
        "Paroi : la solution exacte est linéaire par morceaux ; la méthode des volumes finis la reproduit exactement, "
        "ce qui valide l'assemblage. Refroidissement : le modèle à capacité localisée suppose une température uniforme, "
        "valable si $\\text{Bi}<0{,}1$. On le compare à la solution par différences finies (implicite) de la conduction "
        "dans la plaque : l'écart croît avec Bi.",
        "Wall: the exact solution is piecewise linear; the finite-volume method reproduces it exactly, validating the "
        "assembly. Cooling: the lumped-capacitance model assumes a uniform temperature, valid when $\\text{Bi}<0.1$. It is "
        "compared with an implicit finite-difference solution of conduction in the slab: the gap grows with Bi.")
    params = [
        Param("mode", t("Mode", "Mode"), "wall", kind="choice", choices=["wall", "cooling"]),
        Param("e1", t("Épaisseur couche 1", "Layer 1 thickness"), 20.0, unit="cm", min=0.01, max=200.0),
        Param("k1", t("Conductivité couche 1", "Layer 1 conductivity"), 0.8, unit="W/(m·K)", min=1e-3, max=500.0, log=True),
        Param("e2", t("Épaisseur couche 2 (0 = absente)", "Layer 2 thickness (0 = none)"), 10.0, unit="cm", min=0.0, max=200.0),
        Param("k2", t("Conductivité couche 2", "Layer 2 conductivity"), 0.04, unit="W/(m·K)", min=1e-3, max=500.0, log=True),
        Param("e3", t("Épaisseur couche 3 (0 = absente)", "Layer 3 thickness (0 = none)"), 1.5, unit="cm", min=0.0, max=200.0),
        Param("k3", t("Conductivité couche 3", "Layer 3 conductivity"), 0.25, unit="W/(m·K)", min=1e-3, max=500.0, log=True),
        Param("h_in", t("h intérieur", "Inner h"), 8.0, unit="W/(m²·K)", min=0.1, max=1e5, log=True),
        Param("h_out", t("h extérieur / h de refroidissement", "Outer h / cooling h"), 25.0, unit="W/(m²·K)", min=0.1, max=1e5, log=True),
        Param("T_in", t("T intérieure / T initiale", "Inner T / initial T"), 20.0, unit="°C", min=-273.0, max=3000.0),
        Param("T_out", t("T extérieure / T ambiante", "Outer T / ambient T"), -5.0, unit="°C", min=-273.0, max=3000.0),
        Param("Lc", t("Demi-épaisseur de la plaque (refroidissement)", "Slab half-thickness (cooling)"), 1.0, unit="cm", min=0.01, max=100.0),
        Param("rho", t("Masse volumique ρ", "Density ρ"), 2700.0, unit="kg/m³", min=1.0, max=25000.0),
        Param("cp", t("Capacité thermique massique c", "Specific heat c"), 900.0, unit="J/(kg·K)", min=1.0, max=20000.0),
        Param("k_solid", t("Conductivité du solide", "Solid conductivity"), 237.0, unit="W/(m·K)", min=1e-3, max=1000.0, log=True),
        Param("t_max", t("Durée (refroidissement)", "Duration (cooling)"), 1800.0, unit="s", min=1.0, max=1e7, log=True),
    ]
    references = ["F. P. Incropera, D. P. DeWitt et al., Fundamentals of Heat and Mass Transfer, 7th ed. (Wiley, 2011)",
                  "Y. A. Çengel, Heat and Mass Transfer (McGraw-Hill)"]
    tags = ["conduction", "biot", "finite-volume"]

    def compute(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:
        if p["mode"] == "wall":
            self._wall(p, res)
        else:
            self._cooling(p, res)

    def _wall(self, p: dict[str, Any], res: Result) -> None:
        layers = [(p["e1"] * 1e-2, p["k1"])] + [(p[f"e{i}"] * 1e-2, p[f"k{i}"]) for i in (2, 3) if p[f"e{i}"] > 0]
        hi, he, Ti, Te = p["h_in"], p["h_out"], p["T_in"], p["T_out"]
        Rs = [1 / hi] + [e / k for e, k in layers] + [1 / he]
        Rt = sum(Rs)
        q = (Ti - Te) / Rt
        Tfaces = [Ti - q * Rs[0]]
        for e, k in layers:
            Tfaces.append(Tfaces[-1] - q * e / k)
        res.scalar("R_total", Rt, "m²·K/W", t("Résistance thermique totale", "Total thermal resistance"))
        res.scalar("U", 1 / Rt, "W/(m²·K)", t("Coefficient de transmission U", "Thermal transmittance U"))
        res.scalar("q", q, "W/m²", t("Densité de flux", "Heat flux density"))
        # volumes finis
        M = 50
        dxs, ks = [], []
        for e, k in layers:
            dxs += [e / M] * M; ks += [k] * M
        dxs, ks = np.array(dxs), np.array(ks)
        n = len(dxs)
        G = 1 / (dxs[:-1] / (2 * ks[:-1]) + dxs[1:] / (2 * ks[1:]))
        G0 = 1 / (1 / hi + dxs[0] / (2 * ks[0]))
        Gn = 1 / (1 / he + dxs[-1] / (2 * ks[-1]))
        ab = np.zeros((3, n))
        diag = np.zeros(n); rhs = np.zeros(n)
        diag[:-1] += G; diag[1:] += G
        diag[0] += G0; diag[-1] += Gn
        rhs[0] = G0 * Ti; rhs[-1] = Gn * Te
        ab[1] = diag; ab[0, 1:] = -G; ab[2, :-1] = -G
        Tc = solve_banded((1, 1), ab, rhs)
        q_fv = float(G0 * (Ti - Tc[0]))
        res.check(t("Flux : volumes finis vs résistances en série", "Flux: finite volumes vs series resistances"), q_fv, q, tol=1e-9,
                  unit="W/m²", reference_label="ΔT/R_tot")
        Ts_fv = Tc[0] + q_fv * dxs[0] / (2 * ks[0])
        res.check(t("Température de surface intérieure", "Inner surface temperature"), float(Ts_fv), Tfaces[0], tol=1e-9 * max(1, abs(Ti - Te)),
                  mode="abs", unit="°C")
        res.error(t("Écart volumes finis / analytique (profil linéaire → exact)", "Finite-volume / analytic deviation (linear profile → exact)"),
                  abs(q_fv - q), t("W/m²", "W/m²"))
        x = np.concatenate([[0.0], np.cumsum(dxs) - dxs / 2, [float(np.sum(dxs))]])
        Tfv = np.concatenate([[Ts_fv], Tc, [Tc[-1] - q_fv * dxs[-1] / (2 * ks[-1])]])
        xf = np.concatenate([[0.0], np.cumsum([e for e, _ in layers])])
        res.plot("profile", t("Profil de température dans la paroi", "Temperature profile in the wall"), "x [cm]", "T [°C]",
                 [{"name": "volumes finis / finite volumes", "x": x * 100, "y": Tfv, "mode": "markers"},
                  {"name": "analytique / analytic", "x": xf * 100, "y": Tfaces, "mode": "lines"}])
        res.table("layers", t("Couches", "Layers"), ["couche/layer", "e [cm]", "λ [W/mK]", "R [m²K/W]", "T entrée [°C]", "T sortie [°C]"],
                  [[i + 1, e * 100, k, e / k, Tfaces[i], Tfaces[i + 1]] for i, (e, k) in enumerate(layers)])

    def _cooling(self, p: dict[str, Any], res: Result) -> None:
        Lc, h, k, rho, c = p["Lc"] * 1e-2, p["h_out"], p["k_solid"], p["rho"], p["cp"]
        T0, Tinf, tmax = p["T_in"], p["T_out"], p["t_max"]
        Bi = h * Lc / k
        tau = rho * c * Lc / h
        alpha = k / (rho * c)
        res.scalar("Bi", Bi, "", t("Nombre de Biot", "Biot number"))
        res.scalar("tau", tau, "s", t("Constante de temps τ", "Time constant τ"))
        tt = np.linspace(0, tmax, 400)
        lumped = Tinf + (T0 - Tinf) * np.exp(-tt / tau)
        ode = solve_ivp(lambda _t, T: [-(T[0] - Tinf) / tau], (0, tmax), [T0], t_eval=tt, rtol=1e-11, atol=1e-12).y[0]
        res.check(t("Modèle localisé : ODE vs exponentielle", "Lumped model: ODE vs exponential"), float(np.max(np.abs(ode - lumped))), 0.0,
                  tol=1e-6 * max(1, abs(T0 - Tinf)), mode="abs", unit="K")
        # différences finies implicites sur la demi-plaque (symétrie en x=0, convection en x=Lc)
        n = 60
        dx = Lc / n
        nt = 2000
        dt = tmax / nt
        Fo = alpha * dt / dx**2
        ab = np.zeros((3, n + 1))
        ab[1, :] = 1 + 2 * Fo
        ab[0, 1:] = -Fo; ab[2, :-1] = -Fo
        ab[0, 1] = -2 * Fo  # symétrie
        ab[2, n - 1] = -2 * Fo
        ab[1, n] = 1 + 2 * Fo + 2 * Fo * dx * h / k
        T = np.full(n + 1, T0, dtype=float)
        mean = [T0]
        wq = np.ones(n + 1); wq[0] = wq[-1] = 0.5
        sample = set(np.linspace(0, nt, 400).astype(int).tolist())
        tt_fd = [0.0]
        for kk in range(1, nt + 1):
            rhs = T.copy()
            rhs[n] += 2 * Fo * dx * h / k * Tinf
            T = solve_banded((1, 1), ab, rhs)
            if kk in sample:
                mean.append(float(np.sum(wq * T) / n)); tt_fd.append(kk * dt)
        mean = np.array(mean); tt_fd = np.array(tt_fd)
        lumped_fd = Tinf + (T0 - Tinf) * np.exp(-tt_fd / tau)
        dev = float(np.max(np.abs(mean - lumped_fd)))
        res.scalar("max_dev", dev, "K", t("Écart max moyenne FD / localisé", "Max deviation FD mean / lumped"))
        if Bi < 0.1:
            res.check(t("Bi < 0,1 : conduction FD ≈ modèle localisé", "Bi < 0.1: FD conduction ≈ lumped model"), dev, 0.0,
                      tol=max(0.02, Bi) * abs(T0 - Tinf), mode="abs", unit="K")
        else:
            res.note(t("Bi ≥ 0,1 : le modèle à capacité localisée n'est pas valable (gradients internes).",
                       "Bi ≥ 0.1: the lumped-capacitance model is not valid (internal gradients)."))
        res.error(t("Pas de temps implicite (Euler arrière, O(Δt))", "Implicit time step (backward Euler, O(Δt))"), dt / tau,
                  t("Δt/τ (erreur relative ~ Δt/2τ)", "Δt/τ (relative error ~ Δt/2τ)"))
        res.plot("cooling", t("Refroidissement", "Cooling"), "t [s]", "T [°C]",
                 [{"name": "localisé / lumped", "x": tt, "y": lumped, "mode": "lines"},
                  {"name": "FD (moyenne / mean)", "x": tt_fd, "y": mean, "mode": "lines", "dash": "dash"}])
        res.plot("final_profile", t("Profil final dans la plaque", "Final profile in the slab"), "x [cm]", "T [°C]",
                 [{"name": "T(x, t_max)", "x": np.linspace(0, Lc, n + 1) * 100, "y": T, "mode": "lines"}])


# =========================================================================== décroissance radioactive
HALF_LIVES = {
    # valeurs de référence courantes (tables NNDC/NUBASE, arrondies)
    "C-14": (5730.0, "y"),
    "I-131": (8.0252, "d"),
    "Co-60": (5.2714, "y"),
}
UNIT_S = {"s": 1.0, "min": 60.0, "h": 3600.0, "d": 86400.0, "y": 365.25 * 86400.0}


def bateman(t_: np.ndarray, lam: np.ndarray, N0: float) -> np.ndarray:
    """Solution de Bateman pour une chaîne 1 → 2 → … → n (λ distincts), N_1(0) = N0. Retourne (n, len(t))."""
    n = len(lam)
    out = np.zeros((n, len(t_)))
    for i in range(n):
        pref = N0 * np.prod(lam[:i])
        s = np.zeros_like(t_, dtype=float)
        for j in range(i + 1):
            den = np.prod([lam[k] - lam[j] for k in range(i + 1) if k != j])
            s += np.exp(-lam[j] * t_) / den
        out[i] = pref * s
    return out


@register
class RadioactiveDecay(Simulation):
    id = "radioactive-decay"
    domain = "engineering"
    title = t("Décroissance radioactive et chaînes de filiation", "Radioactive decay and decay chains")
    summary = t("Équations de Bateman, intégration numérique et Monte-Carlo stochastique (fluctuations en √N).",
                "Bateman equations, numerical integration and stochastic Monte Carlo (√N fluctuations).")
    equations = [
        r"\frac{dN_1}{dt} = -\lambda_1N_1,\quad \frac{dN_i}{dt} = \lambda_{i-1}N_{i-1}-\lambda_iN_i,\quad \lambda=\frac{\ln2}{T_{1/2}}",
        r"N_n(t) = N_0\prod_{k=1}^{n-1}\lambda_k\sum_{j=1}^{n}\frac{e^{-\lambda_jt}}{\prod_{k\ne j}(\lambda_k-\lambda_j)}\quad\text{(Bateman)}",
        r"N_1(t)\sim\mathcal B\!\left(N_0,e^{-\lambda_1t}\right):\ \sigma = \sqrt{N_0p(1-p)}",
    ]
    assumptions = [
        t("Chaîne linéaire sans embranchement ; dernier descendant stable.", "Linear chain without branching; last daughter stable."),
        t("Désintégrations indépendantes (processus de Poisson).", "Independent decays (Poisson process)."),
        t("Monte-Carlo : tirages binomiaux par pas de temps (exact pour un seul nucléide).", "Monte Carlo: binomial draws per time step (exact for a single nuclide)."),
    ]
    explanation = t(
        "Chaque noyau se désintègre indépendamment avec la probabilité $\\lambda\\,dt$. La solution analytique de "
        "Bateman est comparée à l'intégration numérique (Radau). La simulation Monte-Carlo montre que le nombre de "
        "noyaux restants suit une loi binomiale : les fluctuations relatives décroissent comme $1/\\sqrt{N_0}$. Les "
        "périodes des préréglages proviennent de tables de référence (valeurs arrondies) ; pour un usage quantitatif, "
        "consulter les tables à jour (NNDC, NUBASE).",
        "Each nucleus decays independently with probability $\\lambda\\,dt$. Bateman's analytic solution is compared with "
        "numerical integration (Radau). The Monte Carlo simulation shows that the number of remaining nuclei is binomial: "
        "relative fluctuations decrease as $1/\\sqrt{N_0}$. Preset half-lives come from reference tables (rounded); for "
        "quantitative work consult up-to-date tables (NNDC, NUBASE).")
    params = [
        Param("preset", t("Nucléide", "Nuclide"), "custom-chain", kind="choice", choices=["C-14", "I-131", "Co-60", "custom-chain"]),
        Param("n_species", t("Nombre de nucléides radioactifs (chaîne)", "Number of radioactive nuclides (chain)"), 3, kind="int", min=1, max=3),
        Param("T1", t("Période T½ (1)", "Half-life T½ (1)"), 10.0, min=1e-9, max=1e12, log=True),
        Param("T2", t("Période T½ (2)", "Half-life T½ (2)"), 3.0, min=1e-9, max=1e12, log=True),
        Param("T3", t("Période T½ (3)", "Half-life T½ (3)"), 20.0, min=1e-9, max=1e12, log=True),
        Param("unit", t("Unité de temps", "Time unit"), "d", kind="choice", choices=list(UNIT_S)),
        Param("t_max", t("Durée (en unité choisie, 0 = auto)", "Duration (chosen unit, 0 = auto)"), 0.0, min=0.0, max=1e13),
        Param("N0", t("Nombre initial N₀ (Monte-Carlo)", "Initial number N₀ (Monte Carlo)"), 1000, kind="int", min=1, max=10**9),
        Param("runs", t("Réalisations Monte-Carlo", "Monte Carlo realisations"), 200, kind="int", min=2, max=5000),
    ]
    references = ["H. Bateman, Proc. Camb. Phil. Soc. 15, 423 (1910)", "K. S. Krane, Introductory Nuclear Physics (Wiley, 1988)",
                  "NNDC, National Nuclear Data Center — https://www.nndc.bnl.gov"]
    stochastic = True
    tags = ["bateman", "monte-carlo", "nuclear"]

    def compute(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:
        if p["preset"] != "custom-chain":
            T12, unit = HALF_LIVES[p["preset"]]
            halves = [T12]
            res.note(t(f"{p['preset']} : T½ = {T12} {unit} (valeur de référence arrondie).", f"{p['preset']}: T½ = {T12} {unit} (rounded reference value)."))
        else:
            unit = p["unit"]
            halves = [p["T1"], p["T2"], p["T3"]][: p["n_species"]]
            res.note(t("Chaîne personnalisée : périodes illustratives saisies par l'utilisateur.", "Custom chain: illustrative user-entered half-lives."))
        lam = math.log(2) / np.array(halves)
        if len(set(np.round(lam / lam.max(), 12))) != len(lam):
            raise ParamError("les périodes de la chaîne doivent être distinctes (forme de Bateman)")
        tmax = p["t_max"] if p["t_max"] > 0 else 5 * max(halves) * (1 if len(halves) == 1 else 1.5)
        tt = np.linspace(0, tmax, 600)
        N0 = 1.0
        B = bateman(tt, lam, N0)
        n = len(lam)

        def rhs(_t: float, y: np.ndarray) -> np.ndarray:
            d = -lam * y
            d[1:] += lam[:-1] * y[:-1]
            return d

        y0 = np.zeros(n); y0[0] = N0
        sol = solve_ivp(rhs, (0, tmax), y0, t_eval=tt, method="Radau", rtol=1e-11, atol=1e-14)
        err = float(np.max(np.abs(sol.y - B)))
        res.check(t("Intégration numérique vs Bateman", "Numerical integration vs Bateman"), err, 0.0, tol=1e-7, mode="abs",
                  unit="N/N₀", reference_label="Bateman")
        res.error(t("Écart max ODE/Bateman (fraction de N₀)", "Max ODE/Bateman deviation (fraction of N₀)"), err, t("Radau rtol 1e-11", "Radau rtol 1e-11"))
        for i, h in enumerate(halves):
            res.scalar(f"lambda{i + 1}", float(lam[i]), f"1/{unit}", t(f"Constante λ{i + 1}", f"Decay constant λ{i + 1}"))
            res.scalar(f"tau{i + 1}", 1 / float(lam[i]), unit, t(f"Durée de vie moyenne τ{i + 1}", f"Mean lifetime τ{i + 1}"))
        if n >= 2:
            imax = int(np.argmax(B[1]))
            tm_ex = math.log(lam[1] / lam[0]) / (lam[1] - lam[0])
            res.scalar("t_max_daughter", tm_ex, unit, t("Instant du maximum du descendant 2", "Time of daughter-2 maximum"))
            res.check(t("Maximum du descendant : t* = ln(λ₂/λ₁)/(λ₂−λ₁)", "Daughter maximum: t* = ln(λ₂/λ₁)/(λ₂−λ₁)"),
                      float(tt[imax]), tm_ex, tol=tt[1] - tt[0], mode="abs", unit=unit)
        # Monte-Carlo
        Nmc, R = p["N0"], p["runs"]
        steps = 600
        dt = tmax / (steps - 1)
        pdec = 1 - np.exp(-lam * dt)
        counts = np.zeros((R, n), dtype=np.int64)
        counts[:, 0] = Nmc
        hist = np.zeros((steps, R, n), dtype=np.int64)
        hist[0] = counts
        for k in range(1, steps):
            dec = rng.binomial(counts, pdec)
            counts = counts - dec
            counts[:, 1:] += dec[:, :-1]
            hist[k] = counts
        mean1 = hist[:, :, 0].mean(axis=1)
        std1 = hist[:, :, 0].std(axis=1, ddof=1)
        p_s = np.exp(-lam[0] * tt)
        th_std = np.sqrt(Nmc * p_s * (1 - p_s))
        k_half = int(np.argmin(np.abs(tt - halves[0])))
        res.check(t("Moyenne MC de N₁ à T½ vs N₀/2", "MC mean of N₁ at T½ vs N₀/2"), float(mean1[k_half]), Nmc * p_s[k_half],
                  tol=5 * th_std[k_half] / math.sqrt(R) + 1e-9, mode="abs", reference_label="N₀ e^{−λt}")
        if R >= 20 and th_std[k_half] > 0:
            res.check(t("Écart-type MC vs binomial √(N₀p(1−p))", "MC standard deviation vs binomial √(N₀p(1−p))"), float(std1[k_half]),
                      float(th_std[k_half]), tol=5 / math.sqrt(2 * (R - 1)), reference_label="binomial")
        res.scalar("rel_fluct", float(th_std[k_half] / (Nmc * p_s[k_half])), "", t("Fluctuation relative à T½ (théorie)", "Relative fluctuation at T½ (theory)"))
        idx = downsample(tt, 600)
        names = [f"N{i + 1}" for i in range(n)]
        tr = [{"name": f"{names[i]} (Bateman)", "x": tt[idx], "y": B[i, idx], "mode": "lines"} for i in range(n)]
        tr.append({"name": "stable", "x": tt[idx], "y": (N0 - B.sum(axis=0))[idx], "mode": "lines", "dash": "dot"})
        tr += [{"name": f"{names[i]} (MC, ⟨N⟩/N₀)", "x": tt[idx][::6], "y": (hist[:, :, i].mean(axis=1) / Nmc)[idx][::6], "mode": "markers"} for i in range(n)]
        res.plot("chain", t("Populations normalisées", "Normalised populations"), f"t [{unit}]", "N/N₀", tr)
        res.plot("fluct", t("Fluctuations de N₁ (Monte-Carlo vs binomial)", "Fluctuations of N₁ (Monte Carlo vs binomial)"), f"t [{unit}]", "σ(N₁)",
                 [{"name": "MC", "x": tt[idx], "y": std1[idx], "mode": "lines"},
                  {"name": "√(N₀p(1−p))", "x": tt[idx], "y": th_std[idx], "mode": "lines", "dash": "dash"}])
        res.plot("realisations", t("Quelques réalisations de N₁(t)", "A few realisations of N₁(t)"), f"t [{unit}]", "N₁",
                 [{"name": f"#{r + 1}", "x": tt[idx], "y": hist[idx, r, 0], "mode": "lines"} for r in range(min(R, 5))])


# =========================================================================== diffusion neutronique (pédagogique)
@register
class NeutronDiffusion(Simulation):
    id = "neutron-diffusion"
    domain = "engineering"
    title = t("Diffusion neutronique à un groupe (modèle pédagogique)", "One-group neutron diffusion (pedagogical model)")
    summary = t("Réacteur plaque 1D homogène : facteur de multiplication k_eff par itération de puissance, laplacien géométrique, taille critique.",
                "Homogeneous 1D slab reactor: k_eff by power iteration, geometric buckling, critical size.")
    equations = [
        r"-D\frac{d^2\phi}{dx^2} + \Sigma_a\phi = \frac{1}{k}\nu\Sigma_f\phi,\qquad \phi\!\left(\pm(\tfrac a2+d)\right)=0",
        r"k_{\text{eff}} = \frac{\nu\Sigma_f}{\Sigma_a + DB_g^2},\quad B_g = \frac{\pi}{a+2d},\quad d\approx 2.13\,D",
        r"\phi(x) \propto \cos(B_gx),\qquad a_c = \frac{\pi}{\sqrt{(\nu\Sigma_f-\Sigma_a)/D}} - 2d",
    ]
    assumptions = [
        t("MODÈLE PÉDAGOGIQUE : théorie de la diffusion à un groupe d'énergie, milieu homogène, géométrie plaque infinie.",
          "PEDAGOGICAL MODEL: one-energy-group diffusion theory, homogeneous medium, infinite slab geometry."),
        t("Sections efficaces par défaut illustratives (pas de données nucléaires évaluées).", "Default cross-sections are illustrative (no evaluated nuclear data)."),
        t("Distance d'extrapolation d = 0,7104·3D ; pas de réflecteur, pas de contre-réaction thermique.", "Extrapolation distance d = 0.7104·3D; no reflector, no thermal feedback."),
    ]
    explanation = t(
        "Ce modèle d'enseignement résout le problème aux valeurs propres de la diffusion neutronique par différences "
        "finies et itération de puissance (méthode des sources). Le résultat est comparé à la solution analytique du "
        "réacteur plaque nu. **Il ne s'agit en aucun cas d'un outil de conception, de sûreté ou de criticité certifié** : "
        "les calculs réels requièrent des codes validés (transport multigroupe, Monte-Carlo) et des données évaluées.",
        "This teaching model solves the neutron-diffusion eigenvalue problem by finite differences and power (source) "
        "iteration. The result is compared with the analytic bare-slab solution. **It is in no way a certified design, "
        "safety or criticality tool**: real calculations require validated codes (multigroup transport, Monte Carlo) and "
        "evaluated data.")
    params = [
        Param("a", t("Épaisseur de la plaque a", "Slab thickness a"), 50.0, unit="cm", min=1.0, max=1000.0),
        Param("D", t("Coefficient de diffusion D", "Diffusion coefficient D"), 1.0, unit="cm", min=0.01, max=10.0),
        Param("sigma_a", t("Section efficace d'absorption Σa", "Absorption cross-section Σa"), 0.066, unit="1/cm", min=1e-5, max=10.0, log=True),
        Param("nu_sigma_f", t("Production νΣf", "Production νΣf"), 0.070, unit="1/cm", min=0.0, max=10.0),
        Param("N", t("Points de grille", "Grid points"), 400, kind="int", min=20, max=5000),
    ]
    references = ["J. R. Lamarsh & A. J. Baratta, Introduction to Nuclear Engineering, 3rd ed. (Prentice Hall, 2001)",
                  "J. J. Duderstadt & L. J. Hamilton, Nuclear Reactor Analysis (Wiley, 1976)"]
    pedagogical = True
    tags = ["eigenvalue", "power-iteration", "pedagogical"]

    @staticmethod
    def _solve(a: float, D: float, sa: float, nsf: float, N: int) -> tuple[np.ndarray, np.ndarray, float, int]:
        d = 0.7104 * 3 * D
        H = a / 2 + d
        x = np.linspace(-H, H, N + 2)[1:-1]
        h = x[1] - x[0]
        ab = np.zeros((3, N))
        ab[1] = 2 * D / h**2 + sa
        ab[0, 1:] = -D / h**2; ab[2, :-1] = -D / h**2
        phi = np.ones(N)
        k = 1.0
        it = 0
        for it in range(1, 5000):
            src = nsf * phi / k
            phin = solve_banded((1, 1), ab, src)
            kn = k * np.sum(nsf * phin) / np.sum(nsf * phi)
            phin /= np.max(phin)
            if abs(kn - k) < 1e-13 and np.max(np.abs(phin - phi)) < 1e-10:
                phi, k = phin, kn
                break
            phi, k = phin, kn
        return x, phi, float(k), it

    def compute(self, p: dict[str, Any], rng: np.random.Generator, res: Result) -> None:
        a, D, sa, nsf, N = p["a"], p["D"], p["sigma_a"], p["nu_sigma_f"], p["N"]
        if nsf <= 0:
            raise ParamError("νΣf doit être > 0")
        res.note(t("⚠ Modèle pédagogique : NE PAS utiliser pour la conception, la sûreté ou la criticité de systèmes réels. Valeurs de sections efficaces illustratives.",
                   "⚠ Pedagogical model: DO NOT use for design, safety or criticality of real systems. Cross-section values are illustrative."))
        x, phi, k, it = self._solve(a, D, sa, nsf, N)
        d = 0.7104 * 3 * D
        Bg = math.pi / (a + 2 * d)
        k_an = nsf / (sa + D * Bg**2)
        res.scalar("k_eff", k, "", t("k_eff (numérique)", "k_eff (numerical)"))
        res.scalar("k_eff_analytic", k_an, "", t("k_eff (analytique)", "k_eff (analytic)"))
        res.scalar("k_inf", nsf / sa, "", t("k∞ = νΣf/Σa", "k∞ = νΣf/Σa"))
        res.scalar("L_diff", math.sqrt(D / sa), "cm", t("Longueur de diffusion L", "Diffusion length L"))
        res.scalar("iterations", it, "", t("Itérations de puissance", "Power iterations"))
        if nsf > sa:
            ac = math.pi / math.sqrt((nsf - sa) / D) - 2 * d
            res.scalar("a_critical", ac, "cm", t("Épaisseur critique a_c", "Critical thickness a_c"))
        state = "surcritique / supercritical" if k > 1 + 1e-6 else ("sous-critique / subcritical" if k < 1 - 1e-6 else "critique / critical")
        res.note(t(f"État : {state} (régime stationnaire de la valeur propre fondamentale).", f"State: {state} (fundamental eigenvalue)."))
        res.check(t("k_eff numérique vs analytique", "Numerical vs analytic k_eff"), k, k_an, tol=max(1e-4, 10 * ((x[1] - x[0]) * Bg) ** 2), reference_label="νΣf/(Σa+DB²)")
        cosref = np.cos(Bg * x)
        res.check(t("Flux vs cos(B_g x)", "Flux vs cos(B_g x)"), float(np.max(np.abs(phi - cosref))), 0.0, tol=1e-3, mode="abs")
        _, _, k2, _ = self._solve(a, D, sa, nsf, N // 2)
        res.error(t("Erreur de discrétisation sur k (Richardson, N/2)", "Discretisation error on k (Richardson, N/2)"), abs(k - k2) / 3,
                  t("Schéma d'ordre 2", "Second-order scheme"))
        idx = downsample(x, 800)
        res.plot("flux", t("Profil de flux normalisé", "Normalised flux profile"), "x [cm]", "φ/φ_max",
                 [{"name": "φ (numérique)", "x": x[idx], "y": phi[idx], "mode": "lines"},
                  {"name": "cos(B_g x)", "x": x[idx], "y": cosref[idx], "mode": "lines", "dash": "dash"}])
        aa = np.linspace(max(1.0, 0.2 * a), 3 * a, 200)
        res.plot("k_vs_a", t("k_eff en fonction de l'épaisseur", "k_eff vs thickness"), "a [cm]", "k_eff",
                 [{"name": "k_eff(a)", "x": aa, "y": nsf / (sa + D * (math.pi / (aa + 2 * d)) ** 2), "mode": "lines"},
                  {"name": "k = 1", "x": [aa[0], aa[-1]], "y": [1, 1], "mode": "lines", "dash": "dash"}])
