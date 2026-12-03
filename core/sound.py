"""Procedural sound effects using pygame.mixer (desktop + pygbag WebAssembly safe)."""

from __future__ import annotations

import array
import math
import random
import sys

import pygame


def _make_sound(
    samples: list[float],
    channels: int = 1,
    fmt: int = -16,
) -> pygame.mixer.Sound:
    if fmt == 32:  # Float32 PCM (some WebAudio / SDL2 backends)
        if channels >= 2:
            expanded = [max(-1.0, min(1.0, s)) for s in samples for _ in range(channels)]
        else:
            expanded = [max(-1.0, min(1.0, s)) for s in samples]
        buf = array.array("f", expanded)
        return pygame.mixer.Sound(buffer=buf.tobytes())

    # Default: 16-bit signed PCM
    if channels >= 2:
        ints = [max(-32767, min(32767, int(s * 32767))) for s in samples for _ in range(channels)]
    else:
        ints = [max(-32767, min(32767, int(s * 32767))) for s in samples]
    buf = array.array("h", ints)
    return pygame.mixer.Sound(buffer=buf.tobytes())


def _synth_tone(
    sample_rate: int,
    freq: float,
    duration: float,
    volume: float = 0.25,
    freq_end: float | None = None,
    harmonic: float = 0.15,
) -> list[float]:
    n = max(1, int(sample_rate * duration))
    f1 = freq
    f2 = freq_end if freq_end is not None else freq
    out: list[float] = []
    phase = 0.0
    for i in range(n):
        t = i / max(1, n - 1)
        f = f1 + (f2 - f1) * t
        phase += 2.0 * math.pi * f / sample_rate
        env = math.sin(math.pi * min(1.0, t / 0.08) * 0.5) if t < 0.08 else (1.0 - (t - 0.08) / 0.92) ** 1.6
        val = math.sin(phase) + harmonic * math.sin(2.0 * phase)
        out.append(val * env * volume)
    return out


def _synth_card_snap(sample_rate: int) -> list[float]:
    duration = 0.09
    n = max(1, int(sample_rate * duration))
    rng = random.Random(42)
    out: list[float] = []
    for i in range(n):
        t = i / max(1, n - 1)
        env = (1.0 - t) ** 2.6
        noise = rng.uniform(-1.0, 1.0) * 0.35 * ((1.0 - t) ** 4)
        thump = math.sin(2.0 * math.pi * (180.0 - 90.0 * t) * (i / sample_rate)) * 0.55
        out.append((noise + thump) * env * 0.4)
    return out


def _synth_chord(
    sample_rate: int,
    freqs: list[float],
    duration: float,
    volume: float = 0.22,
    stagger: float = 0.04,
) -> list[float]:
    total_samples = max(1, int(sample_rate * (duration + stagger * len(freqs))))
    out = [0.0] * total_samples
    for idx, f in enumerate(freqs):
        offset = int(idx * stagger * sample_rate)
        tone = _synth_tone(
            sample_rate,
            f,
            duration,
            volume=volume / max(1, len(freqs) * 0.65),
            harmonic=0.2,
        )
        for j, s in enumerate(tone):
            if offset + j < total_samples:
                out[offset + j] += s
    return out


class SoundManager:
    """Safely initializes and plays synthesized sound effects on Desktop and Web."""

    def __init__(self) -> None:
        self.muted: bool = False
        self.enabled: bool = False
        self._sounds: dict[str, pygame.mixer.Sound] = {}

        try:
            if not pygame.mixer.get_init():
                if sys.platform == "emscripten":
                    pygame.mixer.init()
                else:
                    pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            init_info = pygame.mixer.get_init()
            if not init_info:
                return
            sr, fmt, channels = init_info
            self._sounds = {
                "select": _make_sound(_synth_tone(sr, 620.0, 0.045, volume=0.14, freq_end=740.0), channels, fmt),
                "play": _make_sound(_synth_card_snap(sr), channels, fmt),
                "pass": _make_sound(_synth_tone(sr, 330.0, 0.14, volume=0.18, freq_end=220.0), channels, fmt),
                "clear": _make_sound(_synth_chord(sr, [440.0, 554.37, 659.25], 0.22, volume=0.2, stagger=0.035), channels, fmt),
                "special": _make_sound(_synth_chord(sr, [523.25, 659.25, 783.99, 1046.5], 0.35, volume=0.26, stagger=0.055), channels, fmt),
                "finish": _make_sound(_synth_chord(sr, [523.25, 659.25, 783.99, 1046.5], 0.48, volume=0.28, stagger=0.07), channels, fmt),
                "error": _make_sound(_synth_tone(sr, 190.0, 0.12, volume=0.18, freq_end=145.0), channels, fmt),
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
