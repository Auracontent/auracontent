import asyncio
import base64
import io
import os
import random
import re
import subprocess
import time
import wave
from pathlib import Path
import requests
from mutagen.mp3 import MP3
from config.settings import GEMINI_TTS_MODELS
from .text_fr import normalize_fr

try:
    import edge_tts
except ImportError:
    edge_tts = None


def audio_duration(path: str) -> float:
    """Durée sans dépendre de soundfile/kokoro."""
    try:
        if path.endswith(".mp3"):
            return MP3(path).info.length
        with wave.open(path, "rb") as wf:
            return wf.getnframes() / wf.getframerate()
    except Exception:
        return 0.0



_PROVENANCE_MARKERS = (b"c2pa", b"jumb", b"Generative AI", b"trainedAlgorithmicMedia", b"SynthID")


def _strip_provenance(pcm: bytes, sr: int = 24000) -> bytes:
    """Gemini TTS appends its provenance metadata (C2PA / SynthID, « Created by Google Generative AI ») after the audio.
    Written as PCM it plays as a burst of loud crackle at the end of every clip. Replace that block with silence (same
    length, so timings do not move).

    The block is located from the metadata itself: it starts a little before the first marker found in the tail
    (box header), and the cut moves back over the frames that look like data, not speech (loud and very high
    zero-crossing rate, or runs of zero bytes), at most 0.25 s. Before 13/12, the cut needed a clear silence before a
    block of at most 0.5 s : on long clips read in one go (format long), the crackle stayed in."""
    pcm = pcm[: len(pcm) // 2 * 2]
    tail = 1 << 20                                           # 1 Mo : ~22 s de PCM, le bloc est bien plus court
    zone = pcm[-tail:]
    hits = [zone.find(m) for m in _PROVENANCE_MARKERS]
    hits = [h for h in hits if h >= 0]
    if not hits:
        return pcm
    import numpy as np
    first = len(pcm) - len(zone) + min(hits)                 # premier marqueur (octets)
    start = max(0, first - 64) // 2                          # en échantillons, en-tête de boîte compris
    x = np.frombuffer(pcm, np.int16).astype(np.float32) / 32767
    n = int(0.01 * sr)

    def looks_like_data(i: int) -> bool:
        f = x[i:i + n]
        return len(f) == n and bool(_data_frames(f[None, :])[0])
    back = int(0.25 * sr)
    i = start
    while i - n >= max(0, start - back) and looks_like_data(i - n):
        i -= n
    start = i
    head = np.frombuffer(pcm[: start * 2], np.int16).astype(np.float32)
    f = min(int(0.005 * sr), len(head))                     # 5 ms de fondu : la coupe ne claque pas
    if f:
        head[-f:] *= np.linspace(1, 0, f)
    return head.astype(np.int16).tobytes() + bytes(len(pcm) - start * 2)


def _data_frames(f, zeros: bool = True):
    """Fenêtres (lignes de `f`, 10 ms) qui sont des données lues comme du son, pas de la voix :
    - texte (ASCII) : octets < 0x80, donc échantillons tous positifs et forts -> gros décalage continu ;
    - binaire : bruit blanc très fort (une voix forte est une voyelle, au taux de passage par zéro bas ; un « s » est
      bien moins fort) ;
    - longues suites d'octets nuls."""
    import numpy as np
    level = 20 * np.log10(np.sqrt((f ** 2).mean(1)) + 1e-9)
    zcr = np.abs(np.diff(np.signbit(f).astype(np.int8), axis=1)).mean(1)
    dc = np.abs(f.mean(1))
    loud = ((dc > 0.08) & (level > -25)) | ((level > -11) & (zcr > 0.3))
    return loud | ((f == 0).mean(1) > 0.3) if zeros else loud


def crackles(x, sr: int = 24000, min_ms: int = 30) -> list[tuple[float, float]]:
    """Passages qui sonnent comme un grésillement (des données lues comme du son), d'au moins `min_ms` :
    [(début, fin), ...] en secondes. Sert de contrôle après la voix."""
    import numpy as np
    x = np.asarray(x, np.float32)
    n = int(0.01 * sr); k = len(x) // n
    if k == 0:
        return []
    bad = _data_frames(x[: k * n].reshape(k, n), zeros=False)     # le silence n'est pas un grésillement
    out, run = [], None
    for j, b in enumerate(bad):
        if b and run is None:
            run = j
        if (not b or j == k - 1) and run is not None:
            end = j + (1 if b else 0)
            if (end - run) * 10 >= min_ms:
                out.append((run * n / sr, end * n / sr))
            run = None
    return out


def verbatim_model(model: str) -> bool:
    """Gemini TTS 3.8 et suivants lisent le champ `text` mot pour mot : une consigne écrite dedans est dite à voix
    haute (Kouroukan Fouga, 21/12). La direction de jeu va dans `speechMetadata.style`. Avant 3.8 : dans le texte."""
    m = re.match(r"gemini-(\d+)\.(\d+)", model)
    return bool(m) and (int(m[1]), int(m[2])) >= (3, 8)


def _pcm(data: bytes) -> bytes:
    """Échantillons seuls : Gemini 3.8 renvoie un fichier WAV complet, les modèles d'avant du PCM sans en-tête."""
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        return data
    with wave.open(io.BytesIO(data), "rb") as w:
        if (w.getnchannels(), w.getsampwidth(), w.getframerate()) != (1, 2, 24000):
            raise RuntimeError(f"format audio Gemini inattendu : {w.getparams()}")
        return w.readframes(w.getnframes())


class AudioEngine:
    GEMINI_MIN_INTERVAL = 12.0

    def __init__(self, audio_cfg: dict, output_dir="assets/audio_clips", min_scene_duration=3.0):
        self.cfg = audio_cfg
        self.engines = list(audio_cfg.get("engines", ["gemini", "edge"]))
        self.pron = [(re.compile(p, re.I), r) for p, r in audio_cfg.get("pronunciation", {}).items()]
        self.out = Path(output_dir)
        self.out.mkdir(parents=True, exist_ok=True)
        self.min_dur = min_scene_duration
        self.gemini_key = os.getenv("GEMINI_API_KEY", "")
        if "gemini" in self.engines and not self.gemini_key:
            self.engines.remove("gemini")
        self._last_gemini_call = 0.0
        self.gemini_models = list(audio_cfg.get("gemini_models") or GEMINI_TTS_MODELS)

    # ---------- texte ----------
    @staticmethod
    def voice_text(scene: dict) -> str:
        """Texte lu : `spoken` si la chaîne le fournit (finance : nombres en toutes lettres), sinon `text`."""
        return scene.get("spoken") or scene["text"]

    def prepare_text(self, text: str) -> str:
        text = normalize_fr(text)
        for rx, repl in self.pron:
            text = rx.sub(repl, text)
        return text

    # ---------- moteurs ----------
    # Direction de jeu selon le rôle narratif de la scène (s'ajoute au style de la voix)
    ROLE_DIRECTIONS = {
        "hook": "Opening line: grab attention immediately, intimate and gripping, slight urgency.",
        "tension": "Build tension, slightly lower and slower.",
        "escalation": "Rising intensity, tighter rhythm.",
        "reveal": "Slow down, dramatic pause before the key fact, then say it clearly.",
        "cta": "Warm, direct, conversational, like talking to one viewer.",
    }

    def _directions(self, scene: dict) -> list[str]:
        """Consignes de jeu par rôle de scène ; audio.role_directions: false les coupe (voix native, finance)."""
        if self.cfg.get("role_directions", True) is False:
            return []
        extras = [self.ROLE_DIRECTIONS.get(scene.get("role", "")), scene.get("voice_direction")]
        return [e for e in extras if e]

    def _gemini_style(self, role, scene):
        style = self.cfg["gemini"][role]["style"]
        return " ".join([style, *self._directions(scene)])

    @staticmethod
    def _retry_delay(body: str) -> float | None:
        """Délai conseillé par Google sur un 429 par minute ; None si quota journalier (inutile d'attendre)."""
        if "PerDay" in body or "per_day" in body.lower():
            return None
        m = re.search(r'"retryDelay":\s*"(\d+(?:\.\d+)?)s"', body)
        return min(float(m.group(1)) + 1, 65) if m else 30.0

    def _gemini_request(self, prompt: str, speech_config: dict, path, script: dict | None = None) -> None:
        """Appel TTS Gemini avec retries (429 par minute, 5xx) et bascule de modèle (quota du jour, 404).
        `script` ({"text", "style"}) : texte seul et direction à part, pour les modèles qui lisent tout mot pour mot
        (`verbatim_model`) ; les autres reçoivent `prompt`, consignes et texte ensemble."""
        last_error = None
        for model in list(self.gemini_models):
            for _ in range(3):
                wait = self.GEMINI_MIN_INTERVAL - (time.time() - self._last_gemini_call)
                if wait > 0:
                    time.sleep(wait)
                self._last_gemini_call = time.time()
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
                part = {"text": prompt}
                if script and verbatim_model(model):
                    part = {"text": script["text"], "speechMetadata": {"style": script["style"]}}
                payload = {
                    "contents": [{"role": "user", "parts": [part]}],
                    "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": speech_config},
                }
                r = requests.post(url, json=payload, timeout=180, headers={"x-goog-api-key": self.gemini_key})
                if r.status_code == 200:
                    # une réponse « 200 » peut arriver sans audio (finishReason OTHER, filtre…) : c'est un échec à
                    # réessayer, puis le modèle suivant ; avant le 12/12 c'était un KeyError qui arrêtait tout
                    cand = (r.json().get("candidates") or [{}])[0]
                    parts = (cand.get("content") or {}).get("parts") or []
                    inline = next((p["inlineData"] for p in parts if "inlineData" in p), None)
                    if not inline:
                        last_error = f"Gemini {model} : réponse sans audio (finishReason={cand.get('finishReason')})"
                        print(f"      ⚠️ {last_error}, nouvel essai")
                        time.sleep(3)
                        continue
                    pcm = _strip_provenance(_pcm(base64.b64decode(inline["data"])))
                    with wave.open(str(path), "wb") as wf:
                        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(24000)
                        wf.writeframes(pcm)
                    self.last_model = model           # modèle qui a vraiment parlé (rapport de voix)
                    return
                last_error = f"Gemini {model} HTTP {r.status_code}: {r.text[:200]}"
                if r.status_code == 429:
                    delay = self._retry_delay(r.text)
                    if delay is None:  # quota journalier de ce modèle : on passe au modèle TTS suivant
                        print(f"      ⛔ Quota journalier atteint sur {model}, modèle TTS suivant.")
                        self.gemini_models.remove(model)
                        break
                    print(f"      ⏳ Limite par minute sur {model}, nouvel essai dans {delay:.0f}s...")
                    time.sleep(delay)
                    continue
                if r.status_code in (500, 503):
                    time.sleep(5)
                    continue
                if r.status_code == 404:
                    self.gemini_models.remove(model)
                break
        raise RuntimeError(last_error or "Gemini TTS indisponible")

    def _gemini(self, text, role, path, scene=None):
        style = self._gemini_style(role, scene or {})
        voice = self.cfg["gemini"][role]["voice"]
        # `script` : Gemini 3.8 lit mot pour mot tout ce qu'il reçoit ; sans lui, la consigne était dite à voix haute
        # dans la traduction (Mandela, 24/12/2026)
        self._gemini_request(f"{style}\nRead this French text naturally:\n{text}",
                             {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}, path,
                             script={"text": text, "style": style})

    # ---------- narration complète en UNE requête (7x moins de quota TTS) ----------
    SPEAKER_LABELS = {"narrator": "Narrateur", "witness": "Temoin"}

    @staticmethod
    def _role(scene) -> str:
        role = scene.get("voice_type", "narrator")
        return role if role in ("narrator", "witness") else "narrator"

    def _batch_prompt(self, scenes, texts) -> tuple[str, dict]:
        roles = [self._role(s) for s in scenes]
        multi = len(set(roles)) > 1
        directions = []
        for i, scene in enumerate(scenes, start=1):
            extras = self._directions(scene)
            if extras:
                directions.append(f"- Paragraph {i}: {' '.join(extras)}")
        header = [self.cfg["gemini"]["narrator"]["style"]]
        if multi:
            header.append(f"Witness voice ({self.SPEAKER_LABELS['witness']}): {self.cfg['gemini']['witness']['style']}")
        header.append("Read this French narration naturally, as one continuous documentary voice-over. "
                      "Make a clear pause of about one second between paragraphs. Never read the speaker labels.")
        if directions:
            header.append("Delivery per paragraph:\n" + "\n".join(directions))
        if multi:
            body = "\n\n".join(f"{self.SPEAKER_LABELS[r]}: {t}" for r, t in zip(roles, texts))
            speech = {"multiSpeakerVoiceConfig": {"speakerVoiceConfigs": [
                {"speaker": self.SPEAKER_LABELS[r], "voiceConfig": {"prebuiltVoiceConfig": {
                    "voiceName": self.cfg["gemini"][r]["voice"]}}} for r in ("narrator", "witness")]}}
        else:
            body = "\n\n".join(texts)
            speech = {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": self.cfg["gemini"][roles[0]]["voice"]}}}
        # Consignes d'un côté, transcription de l'autre (format des exemples Google) : la voix ne lit que la suite
        return "\n".join(header) + "\n\nTRANSCRIPT TO READ ALOUD (read only this):\n\n" + body, speech

    @staticmethod
    def detect_silences(path: str, noise_db: int = -35, min_silence: float = 0.3) -> list[tuple[float, float]]:
        """Intervalles de silence (début, fin) détectés par ffmpeg silencedetect."""
        out = subprocess.run(
            ["ffmpeg", "-hide_banner", "-i", str(path), "-af", f"silencedetect=noise={noise_db}dB:d={min_silence}",
             "-f", "null", "-"], capture_output=True, text=True, timeout=120,
        ).stderr
        starts = [float(x) for x in re.findall(r"silence_start: (-?\d+(?:\.\d+)?)", out)]
        ends = [float(x) for x in re.findall(r"silence_end: (\d+(?:\.\d+)?)", out)]
        return list(zip(starts, ends))

    @staticmethod
    def split_points(total: float, weights: list[float], silences: list[tuple[float, float]]) -> list[float] | None:
        """Instants de coupe entre scènes : chaque frontière attendue (proportionnelle à la longueur du texte)
        est calée sur le silence le plus proche. None si une frontière n'a pas de silence plausible."""
        n = len(weights)
        if n < 2:
            return []
        tolerance = max(1.5, 0.4 * total / n)
        cuts, cumulative, prev = [], 0.0, 0.0
        for w in weights[:-1]:
            cumulative += w
            expected = total * cumulative / sum(weights)
            candidates = [((a + b) / 2, b - a) for a, b in silences
                          if prev + 0.5 < (a + b) / 2 < total - 0.5 and abs((a + b) / 2 - expected) <= tolerance]
            if not candidates:
                return None
            # le plus proche, en favorisant les pauses longues (fin de paragraphe)
            mid, _ = min(candidates, key=lambda c: abs(c[0] - expected) - 1.5 * c[1])
            cuts.append(mid)
            prev = mid
        return cuts

    def _gemini_batch(self, scenes) -> None:
        texts = [self.prepare_text(self.voice_text(s)) for s in scenes]
        prompt, speech = self._batch_prompt(scenes, texts)
        full = self.out / "narration_full.wav"
        self._gemini_request(prompt, speech, full)

        total = audio_duration(str(full))
        cuts = self.split_points(total, [len(t) for t in texts], self.detect_silences(str(full)))
        if cuts is None:
            raise RuntimeError("découpage aux silences impossible")

        with wave.open(str(full), "rb") as wf:
            rate, params, frames = wf.getframerate(), wf.getparams(), wf.readframes(wf.getnframes())
        width = params.sampwidth * params.nchannels
        bounds = [0.0] + cuts + [total]
        for scene, start, end in zip(scenes, bounds, bounds[1:]):
            path = self.out / f"scene_{scene['id']}.wav"
            with wave.open(str(path), "wb") as out:
                out.setparams(params)
                out.writeframes(frames[int(start * rate) * width:int(end * rate) * width])
            scene.update(audio_path=str(path), tts_engine="gemini",
                         duration=max(audio_duration(str(path)), self.min_dur))
            print(f"     Scène {scene['id']} [{self._role(scene)}] via gemini, narration unique ({scene['duration']:.1f}s)")

    async def _edge(self, text, role, path):
        if edge_tts is None:
            raise RuntimeError("edge_tts non installé")
        p = self.cfg["edge"][role]
        await edge_tts.Communicate(text, voice=p["voice"], rate=p.get("rate", "+0%"),
                                   pitch=p.get("pitch", "+0Hz")).save(str(path))

    # ---------- cascade ----------
    async def generate(self, text, name, role="narrator", scene=None):
        text = self.prepare_text(text)
        last_err = None
        # audio.retries : essais de la MÊME voix (moteurs autres que Gemini) avant le moteur suivant ; absent = 1,
        # pause de audio.retry_pause secondes [min, max] entre deux essais. Gemini : comportement inchangé.
        tries = max(1, int(self.cfg.get("retries", 1)))
        pause = list(self.cfg.get("retry_pause") or [3, 5])
        for engine in list(self.engines):
            ext = "mp3" if engine == "edge" else "wav"
            path = self.out / f"{name}.{ext}"
            if engine == "gemini":
                try:
                    await asyncio.to_thread(self._gemini, text, role, path, scene)
                    if audio_duration(str(path)) > 0:
                        return str(path), engine
                except Exception as e:
                    last_err = e
                    print(f"      ⚠️ {engine} a échoué : {e}")
                    self.engines.remove("gemini")
                continue
            for attempt in range(1, tries + 1):
                try:
                    await self._edge(text, role, path)
                    if audio_duration(str(path)) > 0:
                        return str(path), engine
                    raise RuntimeError("fichier audio vide")
                except Exception as e:
                    last_err = e
                    suffix = f" ({attempt}/{tries})" if tries > 1 else ""
                    print(f"      ⚠️ {engine} a échoué{suffix} : {e}")
                    if attempt < tries:
                        await asyncio.sleep(random.uniform(float(pause[0]), float(pause[-1])))
        raise RuntimeError(f"Aucun moteur TTS disponible : {last_err}")

    async def _render(self, scene):
        role = self._role(scene)
        path, engine = await self.generate(self.voice_text(scene), f"scene_{scene['id']}", role, scene)
        scene.update(audio_path=path, tts_engine=engine, duration=max(audio_duration(path), self.min_dur))
        print(f"     Scène {scene['id']} [{role}] via {engine} ({scene['duration']:.1f}s)")

    async def process_script(self, scenes: list[dict]) -> list[dict]:
        if "gemini" in self.engines and len(scenes) > 1 and self.cfg.get("batch_tts", True):
            try:
                await asyncio.to_thread(self._gemini_batch, scenes)
                return scenes
            except Exception as e:
                print(f"      ⚠️ Narration en une requête impossible ({e}) : une requête par scène.")
        for scene in scenes:
            await self._render(scene)
        # Une seule voix par vidéo : si le moteur a changé en cours de route, on refait tout avec le dernier
        engines = {s["tts_engine"] for s in scenes}
        if len(engines) > 1:
            print(f"     🔁 Voix mélangées ({', '.join(sorted(engines))}) : régénération complète pour une voix unique.")
            for scene in scenes:
                await self._render(scene)
        return scenes
