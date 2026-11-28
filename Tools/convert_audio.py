"""
Converts the source sounds before import (plain Python + numpy, run outside the editor):

    python Tools/convert_audio.py "<folder with the source WAVs>"

96 kHz / 24-bit (or 16-bit) is far more than a game needs and Unreal stores the imported audio inside the asset, so:
48 kHz / 16-bit, mono for the 3D sounds (they are positioned in the world), stereo for the 2D ones.
Windowed-sinc low-pass before halving the sample rate, TPDF dither when reducing to 16 bit.
Output goes to Saved/AudioImport (ignored by git); then run Tools/setup_audio.py in the editor.
"""
import struct, sys, wave
import numpy as np

import os
SRC = sys.argv[1] if len(sys.argv) > 1 else r"D:/Downloads/Music"
DST = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Saved", "AudioImport")
os.makedirs(DST, exist_ok=True)
FILES = {  # source name -> (output name, mono?)
    # SW_Ambient is not converted: it is the Freesound preview (Ogg Vorbis, already 48 kHz), copied to
    # Saved/AudioImport/SW_Ambient.ogg as-is. See the Credits in README.md.
    "Cannon Height Adjustment.wav": ("SW_CannonHeightAdjustment", True),
    "Cannon Shot 2.wav": ("SW_CannonShot", True),
    "Explosion 1.wav": ("SW_Explosion_01", True),
    "Explosion 2.wav": ("SW_Explosion_02", True),
    "Marker Marked.wav": ("SW_MarkerMarked", False),
}

def read_wav(path):
    data = open(path, "rb").read()
    i, fmt, samples = 12, None, None
    while i + 8 <= len(data):
        chunk, size = data[i:i+4], struct.unpack("<I", data[i+4:i+8])[0]
        body = data[i+8:i+8+size]
        if chunk == b"fmt ":
            fmt = struct.unpack("<HHIIHH", body[:16])
        elif chunk == b"data":
            samples = body
        i += 8 + size + (size & 1)
    tag, channels, rate, _, _, bits = fmt
    assert tag == 1 and bits in (16, 24), (path, fmt)
    if bits == 16:
        values = np.frombuffer(samples[: len(samples) // 2 * 2], dtype="<i2").astype(np.float64) / 32768.0
    else:
        raw = np.frombuffer(samples[: len(samples) // 3 * 3], dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        values = raw[:, 0] | (raw[:, 1] << 8) | (raw[:, 2] << 16)
        values = np.where(values & 0x800000, values - 0x1000000, values).astype(np.float64) / 8388608.0
    return values.reshape(-1, channels), rate

taps = np.arange(-64, 65)
cutoff = 0.45  # of the ORIGINAL sample rate's Nyquist/2 band -> ~21.6 kHz
kernel = np.sinc(2 * cutoff * taps / 2) * np.blackman(len(taps))
kernel /= kernel.sum()

for source, (name, mono) in FILES.items():
    audio, rate = read_wav(f"{SRC}/{source}")
    assert rate == 96000
    if mono:
        audio = audio.mean(axis=1, keepdims=True)
    filtered = np.stack([np.convolve(audio[:, c], kernel, mode="same") for c in range(audio.shape[1])], axis=1)
    decimated = filtered[::2]
    peak = np.abs(decimated).max()
    if peak > 0.999:
        decimated *= 0.999 / peak
    rng = np.random.default_rng(1)
    dither = (rng.random(decimated.shape) - rng.random(decimated.shape)) / 32768.0
    pcm = np.clip(np.round((decimated + dither) * 32767.0), -32768, 32767).astype("<i2")
    with wave.open(f"{DST}/{name}.wav", "wb") as out:
        out.setnchannels(pcm.shape[1]); out.setsampwidth(2); out.setframerate(48000)
        out.writeframes(pcm.tobytes())
    print("{:28s} {:6.1f}s {}ch peak={:.2f}".format(name, len(pcm) / 48000, pcm.shape[1], peak))
