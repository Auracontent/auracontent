"""Musique d'« Avant les Frontières » : instruments d'Afrique de l'Ouest synthétisés, musique seulement dans les sections."""
import numpy as np

from auracontent.channels.frontieres import score, timeline

SR = score.SR


def _tl(music, dur=36.0):
    lines = [(timeline.LEAD_IN + 4 * i, timeline.LEAD_IN + 4 * i + 3.5, f"Phrase {i}.") for i in range(int(dur // 4))]
    tl = timeline.Timeline(plan={"music": music}, lines=lines, vo_end=lines[-1][1])
    tl.words = timeline.split_words(tl.lines)
    return tl


def rms(x):
    return float(np.sqrt(np.mean(x ** 2)) + 1e-12)


def test_musique_seulement_dans_les_sections():
    """Format long : musique à l'ouverture et au sommet, rien sous l'exposé."""
    tl = _tl({"sections": [[0, "L2", "mineur", 4.0, 2], ["L6", "L8", "sauta", 4.0, 3]]})
    mus, _ = score.compose(tl, [], [])
    on = mus[int(2 * SR):int(6 * SR)]
    off = mus[int(tl.t("L3") * SR):int(tl.t("L5") * SR)]
    assert rms(off) < rms(on) * 1e-3                  # silence entre les deux sections (fondu compris)
    assert rms(mus[int((tl.t("L6") + 2) * SR):int((tl.t("L8") - 1) * SR)]) > rms(on) * 0.3


def test_anciens_noms_et_intensite():
    tl = _tl({"sections": [[0, "fin", "Dm", 4.0]]}, 12)   # anciens plans : mineur, intensité 1
    mus, _ = score.compose(tl, [], [])
    assert rms(mus) > 0
    quiet, _ = score.compose(_tl({"sections": [[0, "fin", "mineur", 4.0, 0]]}, 12), [], [])
    busy, _ = score.compose(_tl({"sections": [[0, "fin", "mineur", 4.0, 3]]}, 12), [], [])
    assert rms(busy) > rms(quiet)                           # djembé, balafon et tama s'ajoutent


def test_timbres_chauds():
    """La kora et la musique restent sous la zone de la voix : pas de son criard qui la couvre."""
    sy = score.Synth()
    x = sy.kora(score.hz(62), 0.05)
    sp = np.abs(np.fft.rfft(x)); f = np.fft.rfftfreq(len(x), 1 / SR)
    assert (sp * f).sum() / sp.sum() < 1200
    assert "lowpass" in score.MUSIC_EQ and "2800" in score.MUSIC_EQ
