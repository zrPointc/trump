"""Procedural sound effects using pygame.mixer (no external audio files)."""

from __future__ import annotations

import array
import math
import random

import pygame

SAMPLE_RATE = 22050


def _make_sound(samples: list[float]) -> pygame.mixer.Sound:
    buf = array.array(
        "h",
        (max(-32767, min(32767, int(s * 32767))) for s in samples),
    )
    return pygame.mixer.Sound(buffer=buf.tobytes())


def _synth_tone(
    freq: float,
    duration: float,
    volume: float = 0.25,
    freq_end: float | None = None,
    harmonic: float = 0.15,
) -> list[float]:
    n = int(SAMPLE_RATE * duration)
    f1 = freq
    f2 = freq_end if freq_end is not None else freq
    out: list[float] = []
    phase = 0.0
    for i in range(n):
        t = i / max(1, n - 1)
        f = f1 + (f2 - f1) * t
        phase += 2.0 * math.pi * f / SAMPLE_RATE
        env = math.sin(math.pi * min(1.0, t / 0.08) * 0.5) if t < 0.08 else (1.0 - (t - 0.08) / 0.92) ** 1.6
        val = math.sin(phase) + harmonic * math.sin(2.0 * phase)
        out.append(val * env * volume)
    return out


def _synth_card_snap() -> list[float]:
    duration = 0.09
    n = int(SAMPLE_RATE * duration)
    rng = random.Random(42)
    out: list[float] = []
    for i in range(n):
        t = i / max(1, n - 1)
        env = (1.0 - t) ** 2.6
        noise = rng.uniform(-1.0, 1.0) * 0.35 * ((1.0 - t) ** 4)
        thump = math.sin(2.0 * math.pi * (180.0 - 90.0 * t) * (i / SAMPLE_RATE)) * 0.55
        out.append((noise + thump) * env * 0.4)
    return out


def _synth_chord(freqs: list[float], duration: float, volume: float = 0.22, stagger: float = 0.04) -> list[float]:
    total_samples = int(SAMPLE_RATE * (duration + stagger * len(freqs)))
    out = [0.0] * total_samples
    for idx, f in enumerate(freqs):
        offset = int(idx * stagger * SAMPLE_RATE)
        tone = _synth_tone(f, duration, volume=volume / max(1, len(freqs) * 0.65), harmonic=0.2)
        for j, s in enumerate(tone):
            if offset + j < total_samples:
                out[offset + j] += s
    return out


class SoundManager:
    """Safely initializes and plays synthesized sound effects."""

    def __init__(self) -> None:
        self.muted: bool = False
        self.enabled: bool = False
        self._sounds: dict[str, pygame.mixer.Sound] = {}

        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=1, buffer=512)
            self._sounds = {
                "select": _make_sound(_synth_tone(620.0, 0.045, volume=0.14, freq_end=740.0)),
                "play": _make_sound(_synth_card_snap()),
                "pass": _make_sound(_synth_tone(330.0, 0.14, volume=0.18, freq_end=220.0)),
                "clear": _make_sound(_synth_chord([440.0, 554.37, 659.25], 0.22, volume=0.2, stagger=0.035)),
                "special": _make_sound(_synth_chord([523.25, 659.25, 783.99, 1046.5], 0.35, volume=0.26, stagger=0.055)),
                "finish": _make_sound(_synth_chord([523.25, 659.25, 783.99, 1046.5], 0.48, volume=0.28, stagger=0.07)),
                "error": _make_sound(_synth_tone(190.0, 0.12, volume=0.18, freq_end=145.0)),
            }
            self.enabled = True
        except Exception:
            self.enabled = False

    def toggle_mute(self) -> None:
        self.muted = not self.muted

    def play(self, name: str) -> None:
        if not self.enabled or self.muted:
            return
        snd = self._sounds.get(name)
        if snd is not None:
            try:
                snd.play()
            except Exception:
                pass
