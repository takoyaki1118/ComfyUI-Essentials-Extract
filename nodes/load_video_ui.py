# Load Video UI node, extracted from WhatDreamsCost/WhatDreamsCost-ComfyUI
# (https://github.com/WhatDreamsCost/WhatDreamsCost-ComfyUI), GPL-3.0.
# Changes in this extraction pack:
#   - Added single-frame mode (single_frame_mode / single_frame_index inputs,
#     appended after the original inputs to keep old workflows compatible)
#     and four always-on single-frame outputs (single_image_1..4, appended
#     after the original outputs; single_frame_index_2..4 inputs appended
#     after single_frame_index).
#   - Hardened the preview/upload routes (video-extension allowlist for
#     preview, basename sanitisation for chunked uploads).
#   - Fixed main-extraction sampling dropping one frame per range due to
#     float drift in the accumulated target time (v1.1.1).
#   - Added keyframe_audio output (v1.2.0): audio spanning the
#     single_image_1..single_image_4 keyframe range, always produced
#     regardless of single_frame_mode / trim range.
# See ../THIRD_PARTY_NOTICES.md for the full licence text.
import os
import asyncio
import torch
import numpy as np
import folder_paths
import av
from server import PromptServer
from aiohttp import web
import comfy.utils

try:
    from .single_frame import keyframe_audio_time_range, single_frame_time_range
except ImportError:  # loaded as a top-level module (tests)
    from single_frame import keyframe_audio_time_range, single_frame_time_range

_VIDEO_EXTENSIONS = ('.mp4', '.webm', '.mkv', '.avi', '.mov', '.m4v', '.flv', '.wmv')

# Custom API route to serve video files from anywhere on the user's system for the frontend preview
@PromptServer.instance.routes.get("/video_ui_custom_view")
async def custom_view(request):
    file_path = request.query.get("filename", "")
    if (
        file_path.lower().endswith(_VIDEO_EXTENSIONS)
        and os.path.exists(file_path)
        and os.path.isfile(file_path)
    ):
        return web.FileResponse(file_path)
    return web.Response(status=404, text="File not found")


def _read_and_write_file_chunk(file, file_path, mode):
    chunk_bytes = file.file.read()
    with open(file_path, mode) as f:
        f.write(chunk_bytes)


# Custom API route for Chunked Uploads to bypass the 413 Payload Too Large error
@PromptServer.instance.routes.post("/video_ui_upload_chunk")
async def upload_chunk(request):
    post = await request.post()
    file = post.get("file")
    filename = os.path.basename(post.get("filename") or "")
    chunk_index = int(post.get("chunk_index"))
    total_chunks = int(post.get("total_chunks"))

    upload_dir = folder_paths.get_input_directory()
    os.makedirs(upload_dir, exist_ok=True)
    file_path = os.path.join(upload_dir, filename)

    # Append to file if it's not the first chunk, otherwise write new
    mode = "ab" if chunk_index > 0 else "wb"
    
    # Offload the blocking read/write disk I/O to a thread executor
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, _read_and_write_file_chunk, file, file_path, mode)

    if chunk_index == total_chunks - 1:
        return web.json_response({"name": filename})
    return web.json_response({"status": "ok"})


class LoadVideoUI:
    @classmethod
    def INPUT_TYPES(cls):
        input_dir = folder_paths.get_input_directory()
        files = []
        if os.path.exists(input_dir):
            all_files = [f for f in os.listdir(input_dir) if os.path.isfile(os.path.join(input_dir, f))]
            wdc_dir = os.path.join(input_dir, "whatdreamscost")
            if os.path.exists(wdc_dir):
                wdc_files = [f"whatdreamscost/{f}" for f in os.listdir(wdc_dir) if os.path.isfile(os.path.join(wdc_dir, f))]
                all_files.extend(wdc_files)
            try:
                files = sorted(folder_paths.filter_files_content_types(all_files, ["video"]))
            except:
                video_extensions = ('.mp4', '.webm', '.mkv', '.avi', '.mov', '.m4v', '.flv', '.wmv')
                files = sorted([f for f in all_files if f.lower().endswith(video_extensions)])

        if not files or len(files) == 0:
            files = ["none"]

        return {
            "required": {
                "video": (files,),
                "start_time": ("FLOAT", {"default": 0.0, "min": 0.0, "max": 100000.0, "step": 0.01}),
                "end_time": ("FLOAT", {"default": 0.0, "min": 0.0, "max": 100000.0, "step": 0.01}),
                "duration": ("FLOAT", {"default": 0.0, "min": 0.0, "max": 100000.0, "step": 0.01}),
                "start_frame": ("INT", {"default": 0, "min": 0, "max": 10000000, "step": 1}),
                "end_frame": ("INT", {"default": 0, "min": 0, "max": 10000000, "step": 1}),
                "duration_frames": ("INT", {"default": 0, "min": 0, "max": 10000000, "step": 1}),  
                "resize_method": (["maintain aspect ratio", "stretch to fit", "pad", "crop"], {"default": "maintain aspect ratio"}),                
                "custom_width": ("INT", {"default": 0, "min": 0, "max": 100000, "step": 8, "tooltip": "Custom width. 0 means original width."}),
                "custom_height": ("INT", {"default": 0, "min": 0, "max": 100000, "step": 8, "tooltip": "Custom height. 0 means original height."}),
                "frame_rate": ("INT", {"default": 24, "min": 1, "max": 120, "step": 1, "tooltip": "Force the video to a specific frame rate for extraction."}),
                "display_mode": (["seconds", "frames"], {"default": "seconds"}),
                "crop_x": ("FLOAT", {"default": 0.0, "min": 0.0, "max": 1.0, "step": 0.001}),
                "crop_y": ("FLOAT", {"default": 0.0, "min": 0.0, "max": 1.0, "step": 0.001}),
                "crop_w": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 1.0, "step": 0.001}),
                "crop_h": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 1.0, "step": 0.001}),
                # --- Added by this extraction pack (appended at the end so
                # existing workflows keep their widget order/values) ---
                "single_frame_mode": ("BOOLEAN", {"default": False, "tooltip": "Make the main images output only one frame (selected by single_frame_index, same as single_image_1) instead of the trimmed range. Trim start/end are ignored while enabled; audio output is empty. The single_image_1..4 and keyframe_audio outputs are always produced regardless of this toggle."}),
                "single_frame_index": ("INT", {"default": 0, "min": 0, "max": 10000000, "step": 1, "tooltip": "Frame for single_image_1 (and for the main images output when single_frame_mode is on). 0-based frame number from the start of the video, counted at frame_rate fps; trim range is ignored. Out-of-range values are clamped to the last frame."}),
                "single_frame_index_2": ("INT", {"default": 0, "min": 0, "max": 10000000, "step": 1, "tooltip": "Frame for single_image_2. 0-based, counted at frame_rate fps from the start of the video; trim range is ignored. Out-of-range values are clamped to the last frame."}),
                "single_frame_index_3": ("INT", {"default": 0, "min": 0, "max": 10000000, "step": 1, "tooltip": "Frame for single_image_3. 0-based, counted at frame_rate fps from the start of the video; trim range is ignored. Out-of-range values are clamped to the last frame."}),
                "single_frame_index_4": ("INT", {"default": 0, "min": 0, "max": 10000000, "step": 1, "tooltip": "Frame for single_image_4. 0-based, counted at frame_rate fps from the start of the video; trim range is ignored. Out-of-range values are clamped to the last frame."}),
            }
        }

    # single_image_1..4 and keyframe_audio appended after the original
    # outputs so existing output links keep their positions.
    # keyframe_audio is the audio from the single_image_1 frame time to
    # the single_image_4 frame time (end exclusive), counted at
    # frame_rate fps, trim range ignored, always produced.
    RETURN_TYPES = ("IMAGE", "AUDIO", "FLOAT", "INT", "STRING",
                    "IMAGE", "IMAGE", "IMAGE", "IMAGE", "AUDIO")
    RETURN_NAMES = ("images", "audio", "duration", "frame_count", "filename",
                    "single_image_1", "single_image_2", "single_image_3",
                    "single_image_4", "keyframe_audio")
    FUNCTION = "load_video"
    CATEGORY = "WhatDreamsCost"

    @classmethod
    def VALIDATE_INPUTS(cls, video, **kwargs):
        return True

    def load_video(self, video, frame_rate, display_mode, start_time, end_time, duration, start_frame, end_frame, duration_frames, custom_width=0, custom_height=0, resize_method="maintain aspect ratio", crop_x=0.0, crop_y=0.0, crop_w=1.0, crop_h=1.0, single_frame_mode=False, single_frame_index=0, single_frame_index_2=0, single_frame_index_3=0, single_frame_index_4=0, **kwargs):
        if not video:
            # Return blank defaults if no video is loaded
            empty_image = torch.zeros((1, 512, 512, 3), dtype=torch.float32)
            empty_audio = {"waveform": torch.zeros((1, 1, 44100)), "sample_rate": 44100}
            return (empty_image, empty_audio, 0.0, 0, "",
                    empty_image, empty_image, empty_image, empty_image,
                    empty_audio)

        # 1. Resolve path using ComfyUI standard paths or Absolute Path
        video_path = video  # Try exact/absolute path first
        if not os.path.exists(video_path):
            video_path_annotated = folder_paths.get_annotated_filepath(video)
            if os.path.exists(video_path_annotated):
                video_path = video_path_annotated
            else:
                video_path_input = os.path.join(folder_paths.get_input_directory(), video)
                if os.path.exists(video_path_input):
                    video_path = video_path_input
                else:
                    raise FileNotFoundError(f"Video file not found: {video}")

        # Open container to read streams and metadata
        container = av.open(video_path)
        
        # Determine video stream and duration
        video_stream = container.streams.video[0] if len(container.streams.video) > 0 else None
        video_duration = 0
        if video_stream and video_stream.duration and video_stream.time_base:
            video_duration = float(video_stream.duration * video_stream.time_base)

        orig_w = video_stream.codec_context.width if video_stream else 512
        orig_h = video_stream.codec_context.height if video_stream else 512

        # Determine correct colorspace and color range for PyAV conversion to prevent color shift
        try:
            from av.video.reformatter import Colorspace, ColorRange
            # Improve fallback heuristic to check both dimensions (e.g. 720x1280 vertical video is HD)
            fallback_cs = Colorspace.ITU709 if max(orig_w, orig_h) >= 720 else Colorspace.ITU601
            fallback_cr = ColorRange.MPEG
            dst_range = ColorRange.JPEG # RGB should always be full range
        except ImportError:
            fallback_cs = "itu709" if max(orig_w, orig_h) >= 720 else "itu601"
            fallback_cr = "mpeg"
            dst_range = "jpeg"
            
        src_colorspace = fallback_cs
        src_color_range = fallback_cr
        
        if video_stream and video_stream.codec_context:
            cc = video_stream.codec_context
            
            c_space = getattr(cc, 'colorspace', getattr(cc, 'color_space', None))
            if c_space and hasattr(c_space, 'name') and c_space.name != "UNSPECIFIED":
                src_colorspace = c_space
            elif c_space and isinstance(c_space, str) and "unspecified" not in c_space.lower():
                src_colorspace = c_space
                
            c_range = getattr(cc, 'color_range', None)
            if c_range and hasattr(c_range, 'name') and c_range.name != "UNSPECIFIED":
                src_color_range = c_range
            elif c_range and isinstance(c_range, str) and "unspecified" not in c_range.lower():
                src_color_range = c_range

        target_w = custom_width if custom_width > 0 else orig_w
        target_h = custom_height if custom_height > 0 else orig_h
        
        target_w = target_w - (target_w % 2)
        target_h = target_h - (target_h % 2)
        
        # Calculate manual crop from interactive UI first
        manual_crop_left = int(orig_w * crop_x)
        manual_crop_top = int(orig_h * crop_y)
        manual_crop_right = orig_w - int(orig_w * (crop_x + crop_w))
        manual_crop_bottom = orig_h - int(orig_h * (crop_y + crop_h))
        
        # Ensure we don't crop more than the image
        manual_crop_left = max(0, min(manual_crop_left, orig_w - 1))
        manual_crop_top = max(0, min(manual_crop_top, orig_h - 1))
        manual_crop_right = max(0, min(manual_crop_right, orig_w - manual_crop_left - 1))
        manual_crop_bottom = max(0, min(manual_crop_bottom, orig_h - manual_crop_top - 1))
        
        # After manual crop, the new original dimensions are:
        cropped_orig_w = orig_w - manual_crop_left - manual_crop_right
        cropped_orig_h = orig_h - manual_crop_top - manual_crop_bottom
        
        # If no custom width/height is provided, use the cropped original dimensions
        if custom_width == 0:
            target_w = cropped_orig_w
            target_w = target_w - (target_w % 2)
        if custom_height == 0:
            target_h = cropped_orig_h
            target_h = target_h - (target_h % 2)

        scale_w, scale_h = target_w, target_h
        pad_left = pad_right = pad_top = pad_bottom = 0
        crop_left = crop_right = crop_top = crop_bottom = 0

        if custom_width > 0 or custom_height > 0:
            if resize_method == "maintain aspect ratio" or resize_method == "pad":
                ratio = min(target_w / cropped_orig_w, target_h / cropped_orig_h)
                scale_w = int(cropped_orig_w * ratio)
                scale_h = int(cropped_orig_h * ratio)
                scale_w = scale_w - (scale_w % 2)
                scale_h = scale_h - (scale_h % 2)
                
                if resize_method == "pad":
                    pad_x = target_w - scale_w
                    pad_y = target_h - scale_h
                    pad_left = pad_x // 2
                    pad_right = pad_x - pad_left
                    pad_top = pad_y // 2
                    pad_bottom = pad_y - pad_top
                else:
                    target_w, target_h = scale_w, scale_h

            elif resize_method == "crop":
                ratio = max(target_w / cropped_orig_w, target_h / cropped_orig_h)
                scale_w = int(cropped_orig_w * ratio)
                scale_h = int(cropped_orig_h * ratio)
                scale_w = scale_w - (scale_w % 2)
                scale_h = scale_h - (scale_h % 2)
                
                crop_x = scale_w - target_w
                crop_y = scale_h - target_h
                crop_left = crop_x // 2
                crop_right = crop_x - crop_left
                crop_top = crop_y // 2
                crop_bottom = crop_y - crop_top

            elif resize_method == "stretch to fit":
                scale_w, scale_h = target_w, target_h

        # Determine exact bounds based on frontend mode
        if display_mode == "frames":
            fr = float(frame_rate) if frame_rate > 0 else 24.0
            actual_start_time = float(start_frame) / fr
            actual_end_time = float(end_frame) / fr if (end_frame > 0 and end_frame > start_frame) else video_duration
        else:
            actual_start_time = start_time
            actual_end_time = end_time if (end_time > 0 and end_time > start_time) else video_duration

        if actual_end_time <= 0:
            actual_end_time = float('inf') # Fallback if duration is unknown

        # Single-frame mode: ignore the trim range and extract exactly the
        # one frame at single_frame_index (0-based, at frame_rate fps,
        # clamped to the last frame when the duration is known).
        if single_frame_mode:
            _clamped_index, actual_start_time, actual_end_time = single_frame_time_range(
                single_frame_index, video_duration, frame_rate
            )

        def frame_to_rgb(frame):
            """Decode one PyAV frame to a processed RGB ndarray.

            Applies the same colorspace conversion, interactive crop,
            resize, crop-to-fit and padding as the main extraction, so
            single-frame outputs match frames from the main output.
            """
            # Fix PyAV color shift by forcing proper colorspace and range conversion.
            # Omit dst_colorspace so swscale defaults naturally for RGB output
            # (passing it can cause the YUV matrix to be applied incorrectly).
            try:
                reformatted = frame.reformat(
                    format="rgb24",
                    src_colorspace=src_colorspace,
                    src_color_range=src_color_range,
                    dst_color_range=dst_range
                )
                frame_rgb = reformatted.to_ndarray(format='rgb24')
            except Exception as e:
                # Fallback: if explicit color reformat fails, use PyAV's default conversion
                print(f"[LoadVideoUI] Color reformat failed, using default: {e}")
                frame_rgb = frame.to_ndarray(format='rgb24')

            # Apply interactive crop first
            if manual_crop_left > 0 or manual_crop_top > 0 or manual_crop_right > 0 or manual_crop_bottom > 0:
                frame_rgb = frame_rgb[manual_crop_top:orig_h-manual_crop_bottom, manual_crop_left:orig_w-manual_crop_right, :]

            # Now resize to the scaled dimensions
            if scale_w != cropped_orig_w or scale_h != cropped_orig_h:
                import cv2
                frame_rgb = cv2.resize(frame_rgb, (scale_w, scale_h), interpolation=cv2.INTER_AREA)

            if crop_left > 0 or crop_top > 0 or crop_right > 0 or crop_bottom > 0:
                frame_rgb = frame_rgb[crop_top:scale_h-crop_bottom, crop_left:scale_w-crop_right, :]
            if pad_left > 0 or pad_top > 0 or pad_right > 0 or pad_bottom > 0:
                frame_rgb = np.pad(frame_rgb, ((pad_top, pad_bottom), (pad_left, pad_right), (0, 0)), mode='constant', constant_values=0)

            return frame_rgb

        def extract_single_frame(requested_index):
            """Extract one frame as a [1, H, W, C] float tensor.

            Same semantics as single-frame mode: 0-based index counted at
            frame_rate fps from the start of the video, trim range
            ignored, out-of-range clamped to the last frame.  Picks the
            first decoded frame at or after the target time, matching
            the main extraction's sampling.
            """
            _clamped, target_time, _end = single_frame_time_range(
                requested_index, video_duration, frame_rate
            )
            if not video_stream:
                return torch.zeros((1, 512, 512, 3), dtype=torch.float32)
            if video_stream.time_base:
                seek_pts = int(target_time / float(video_stream.time_base))
            else:
                seek_pts = int(target_time * av.time_base)
            container.seek(seek_pts, stream=video_stream, backward=True)

            chosen = None
            last_frame = None
            for frame in container.decode(video_stream):
                frame_time = frame.time
                if frame_time is None:
                    frame_time = float(frame.pts * float(video_stream.time_base)) if frame.pts and video_stream.time_base else 0.0
                last_frame = frame
                if frame_time >= target_time - 1e-4:
                    chosen = frame
                    break
            if chosen is None:
                # Target is past the end (unknown duration): last frame.
                chosen = last_frame
            if chosen is None:
                return torch.zeros((1, 512, 512, 3), dtype=torch.float32)
            frame_rgb = frame_to_rgb(chosen)
            return torch.from_numpy(
                (frame_rgb.astype(np.float32) / 255.0)[np.newaxis, ...]
            )

        # 2. Extract Video Frames (PyAV)
        frames = []
        image_tensor = None
        frames_loaded = 0
        
        if video_stream:
            video_stream.thread_type = "AUTO" # Enable multithreaded decoding
            
            # Efficiently seek backwards to the nearest keyframe
            if video_stream.time_base:
                seek_pts = int(actual_start_time / float(video_stream.time_base))
            else:
                seek_pts = int(actual_start_time * av.time_base)
            
            container.seek(seek_pts, stream=video_stream, backward=True)
            
            # Custom sampling to force specific framerate 
            frame_interval = 1.0 / float(frame_rate) if frame_rate > 0 else 1.0/24.0
            expected_target_time = actual_start_time
            
            # Pre-calculate expected frames
            alloc_end_time = actual_end_time if actual_end_time != float('inf') else video_duration
            expected_frames = 0
            if alloc_end_time > 0:
                duration_to_extract = alloc_end_time - actual_start_time
                if duration_to_extract > 0:
                    expected_frames = int(np.ceil(duration_to_extract / frame_interval)) + 2
                    
            pbar = comfy.utils.ProgressBar(expected_frames) if expected_frames > 0 else None

            for frame in container.decode(video_stream):
                frame_time = frame.time
                if frame_time is None:
                    frame_time = float(frame.pts * float(video_stream.time_base)) if frame.pts and video_stream.time_base else 0.0

                if frame_time < actual_start_time - 1e-4:
                    continue
                    
                # Add a slight buffer (interval) to ensure we evaluate the boundary correctly
                if frame_time > actual_end_time + frame_interval: 
                    break
                    
                frame_rgb = frame_to_rgb(frame)

                # Duplicate or skip frames perfectly based on timestamps to meet forced framerate.
                # FIX: Use strictly less than (<) for actual_end_time to prevent the loop from fetching an extra +1 frame
                # at the exact boundary of the duration slice!
                # The 1e-4 tolerance on frame_time matters: expected_target_time
                # is accumulated by repeated += frame_interval, so float drift
                # can push it a hair (~1e-16) past the matching frame's
                # timestamp.  Without the tolerance that frame is skipped,
                # the next frame is emitted twice, and the final frame of
                # the range is lost (e.g. a 48-frame 24fps clip yielded 47
                # frames, misaligning images[i] with single_image_* index i).
                while expected_target_time <= frame_time + 1e-4 and expected_target_time < actual_end_time - 1e-5:
                    if image_tensor is None and expected_frames > 0:
                        # First frame: allocate the tensor
                        height, width = frame_rgb.shape[:2]
                        alloc_frames = expected_frames + 50 # Add generous buffer to prevent reallocation
                        try:
                            image_tensor = torch.zeros((alloc_frames, height, width, 3), dtype=torch.float32)
                        except Exception as e:
                            print(f"[LoadVideoUI] Pre-allocation failed, falling back to list: {e}")
                            expected_frames = 0 # Disable pre-allocation
                            
                    if image_tensor is not None:
                        # Check bounds (just in case)
                        if frames_loaded >= image_tensor.shape[0]:
                            # Extend tensor if we underestimated
                            extension = torch.zeros((50, image_tensor.shape[1], image_tensor.shape[2], 3), dtype=torch.float32)
                            image_tensor = torch.cat((image_tensor, extension), dim=0)
                            
                        # Insert frame with minimal memory copy directly to tensor
                        image_tensor[frames_loaded] = torch.from_numpy(frame_rgb).float().div_(255.0)
                        frames_loaded += 1
                    else:
                        # Fallback list append if pre-allocation failed
                        frames.append(frame_rgb)
                        
                    if pbar:
                        pbar.update(1)
                        
                    expected_target_time += frame_interval

        # Convert frames to ComfyUI Image standard format [N, H, W, C], float32, range 0.0-1.0
        if image_tensor is not None:
            if frames_loaded > 0:
                image_tensor = image_tensor[:frames_loaded]
            else:
                image_tensor = torch.zeros((1, 512, 512, 3), dtype=torch.float32)
        elif len(frames) > 0:
            frames_np = np.array(frames, dtype=np.float32) / 255.0
            image_tensor = torch.from_numpy(frames_np)
        else:
            # Fallback for an empty slice
            image_tensor = torch.zeros((1, 512, 512, 3), dtype=torch.float32)

        # 3. Extract Audio (PyAV)
        empty_audio = {"waveform": torch.zeros((1, 1, 44100)), "sample_rate": 44100}

        def extract_audio_range(range_start, range_end):
            """Extract audio for [range_start, range_end) seconds.

            Returns the empty default when there is no audio stream,
            the range is empty, or extraction fails (never raises, so
            a bad audio track cannot break the image outputs).
            """
            if range_end <= range_start or len(container.streams.audio) == 0:
                return empty_audio
            try:
                audio_stream = container.streams.audio[0]
                try:
                    # May already be set by an earlier extraction in
                    # this load; newer PyAV rejects changing it once
                    # the codec is open.
                    audio_stream.thread_type = "AUTO"
                except Exception:
                    pass
                sample_rate = getattr(audio_stream, 'rate', 44100) or 44100

                # We must seek again on the container specifically for the audio stream
                if audio_stream.time_base:
                    seek_pts = int(range_start / float(audio_stream.time_base))
                else:
                    seek_pts = int(range_start * av.time_base)

                container.seek(seek_pts, stream=audio_stream, backward=True)

                # Resample to standard float planar format (fltp)
                resampler = av.AudioResampler(format='fltp')

                audio_data = []
                first_frame_time = None

                for frame in container.decode(audio_stream):
                    frame_time = frame.time
                    if frame_time is None:
                        frame_time = float(frame.pts * float(audio_stream.time_base)) if frame.pts and audio_stream.time_base else 0.0

                    # Give a small 1-second buffer to ensure we catch end frames
                    if frame_time > range_end + 1.0:
                        break

                    if first_frame_time is None:
                        first_frame_time = frame_time

                    resampled_frames = resampler.resample(frame)
                    for r_frame in resampled_frames:
                        audio_data.append(r_frame.to_ndarray())

                if not audio_data:
                    return empty_audio

                # Concatenate all frames horizontally along the sample axis
                waveform_np = np.concatenate(audio_data, axis=1)
                waveform = torch.from_numpy(waveform_np).float()

                if first_frame_time is None:
                    first_frame_time = 0.0

                # Calculate exact slice points to trim precisely
                offset_sec = max(0.0, range_start - first_frame_time)
                start_sample = int(offset_sec * sample_rate)

                duration_sec_audio = range_end - range_start
                end_sample = start_sample + int(duration_sec_audio * sample_rate)

                # Trim array bounds properly
                if end_sample > start_sample:
                    waveform = waveform[:, start_sample:end_sample]
                else:
                    waveform = waveform[:, start_sample:]

                if waveform.shape[-1] == 0:
                    return empty_audio

                # Expand to ComfyUI Audio standard [batch_size, channels, samples]
                waveform = waveform.unsqueeze(0)
                return {"waveform": waveform, "sample_rate": sample_rate}

            except Exception as e:
                # Catch gracefully without breaking the pipeline execution
                print(f"[LoadVideoUI] Audio track extraction skipped or failed: {e}")
                return empty_audio

        # Main audio follows the trim range (empty in single-frame mode,
        # as before).  keyframe_audio always spans the
        # single_image_1..single_image_4 keyframe range, ignoring the
        # trim range and single_frame_mode, mirroring single_image_1..4.
        audio_dict = empty_audio
        if not single_frame_mode:
            audio_dict = extract_audio_range(actual_start_time, actual_end_time)

        kf_audio_start, kf_audio_end = keyframe_audio_time_range(
            single_frame_index, single_frame_index_4, video_duration, frame_rate
        )
        if (kf_audio_start, kf_audio_end) == (actual_start_time, actual_end_time) \
                and audio_dict is not empty_audio:
            keyframe_audio_dict = audio_dict
        else:
            keyframe_audio_dict = extract_audio_range(kf_audio_start, kf_audio_end)

        # 4. Single-frame outputs (always produced, regardless of
        # single_frame_mode, so they can be used as reference frames
        # alongside the trimmed video).  Duplicate indices (after
        # clamping) share one extraction.
        single_indices = [single_frame_index, single_frame_index_2,
                          single_frame_index_3, single_frame_index_4]
        single_cache = {}
        single_images = []
        for pos, requested in enumerate(single_indices):
            clamped, _start, _end = single_frame_time_range(
                requested, video_duration, frame_rate
            )
            if clamped not in single_cache:
                if pos == 0 and single_frame_mode:
                    # Main output already is this exact frame; reuse it
                    # so images == single_image_1 by construction.
                    single_cache[clamped] = image_tensor[:1]
                else:
                    single_cache[clamped] = extract_single_frame(requested)
            single_images.append(single_cache[clamped])

        # Always close container to free up system memory lock
        container.close()
        
        # Output accurate final duration in seconds
        final_duration_sec = float(max(0.0, actual_end_time - actual_start_time))
        
        # Accurately output the true number of extracted frames 
        # (Using the shape of the array provides exact 1:1 parity with the timeline's math)
        frame_count = image_tensor.shape[0] if (frames_loaded > 0 or len(frames) > 0) else 0
        if frame_count == 0 and final_duration_sec > 0:
             # Fallback estimation only if PyAV completely failed to decode a valid chunk
             calc_fr = float(frame_rate) if frame_rate > 0 else 24.0
             frame_count = int(np.floor(final_duration_sec * calc_fr))

        return (image_tensor, audio_dict, final_duration_sec, frame_count,
                os.path.basename(video),
                single_images[0], single_images[1],
                single_images[2], single_images[3],
                keyframe_audio_dict)