"""Single-frame selection helpers for LoadVideoUI.

ComfyUI-independent (standard library only) so the logic can be unit
tested without torch / PyAV / a running ComfyUI.

Semantics
---------
``frame_index`` is a 0-based frame number counted from the start of the
video at the node's ``frame_rate`` (frames per second).  Frame ``i``
therefore corresponds to the time ``i / frame_rate`` seconds.  When the
video duration is known the index is clamped to the last frame instead
of failing, so an out-of-range value still returns a real frame.
"""

import math


def total_frames_for(duration_sec, frame_rate):
    """Number of frames in ``duration_sec`` at ``frame_rate`` fps.

    Returns ``None`` when the duration is unknown (<= 0).
    """
    if frame_rate is None or float(frame_rate) <= 0:
        raise ValueError("frame_rate must be a positive number")
    if duration_sec is None or float(duration_sec) <= 0:
        return None
    return max(1, int(math.ceil(float(duration_sec) * float(frame_rate))))


def clamp_frame_index(requested_index, duration_sec=None, frame_rate=24):
    """Clamp ``requested_index`` to a valid 0-based frame index.

    Negative values become 0.  When ``duration_sec`` is known, values
    past the end become the last frame's index.
    """
    index = int(requested_index)
    if index < 0:
        index = 0
    total = total_frames_for(duration_sec, frame_rate)
    if total is not None and index > total - 1:
        index = total - 1
    return index


def single_frame_time_range(requested_index, duration_sec=None, frame_rate=24):
    """Return ``(clamped_index, start_time, end_time)`` for one frame.

    ``[start_time, end_time)`` spans exactly one frame interval
    (``1 / frame_rate`` seconds) starting at the clamped frame.
    """
    fps = float(frame_rate)
    index = clamp_frame_index(requested_index, duration_sec, fps)
    start_time = index / fps
    end_time = start_time + 1.0 / fps
    return index, start_time, end_time


def pick_frame(frames, requested_index):
    """Pick one frame from a sequence, clamping the index.

    Works with lists/tuples and array-like objects supporting ``len``
    and integer indexing (e.g. numpy arrays / torch tensors, where the
    result keeps its leading batch dimension if sliced by the caller).
    Raises ``ValueError`` for an empty sequence.
    """
    count = len(frames)
    if count == 0:
        raise ValueError("cannot pick a frame from an empty sequence")
    index = int(requested_index)
    if index < 0:
        index = 0
    elif index > count - 1:
        index = count - 1
    return frames[index]


def keyframe_audio_time_range(first_index, last_index, duration_sec=None, frame_rate=24):
    """Return ``(start_time, end_time)`` for the keyframe 1..4 audio span.

    The span runs from the first keyframe's time to the fourth
    keyframe's time (end exclusive), so a span whose keyframes are
    exactly ``duration`` seconds apart yields ``duration`` seconds of
    audio.  Indices are clamped like single frames; if the fourth
    keyframe is before the first, the two are swapped.  Equal indices
    give an empty span (``start_time == end_time``).
    """
    fps = float(frame_rate)
    first = clamp_frame_index(first_index, duration_sec, fps)
    last = clamp_frame_index(last_index, duration_sec, fps)
    if last < first:
        first, last = last, first
    return first / fps, last / fps
