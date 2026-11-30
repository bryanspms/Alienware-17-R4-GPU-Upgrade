import numpy as np
from PIL import Image


def create_qr_drop_gif(
    input_path: str = "qrCode.png",
    output_path: str = "qr_animated.gif",
    size: int = 640,
    drop_frames: int = 36,
    hold_seconds: float = 5.0,
    fps: int = 24,
):
    # 1. Load source QR and resize cleanly while keeping exact final frame available
    src_orig = Image.open(input_path).convert("RGB")
    src = src_orig.resize((size, size), Image.Resampling.LANCZOS)
    arr = np.array(src, dtype=np.uint8)

    h, w, _ = arr.shape
    yy, xx = np.mgrid[0:h, 0:w]

    # 2. Define regions:
    #    - Outer gold frame border (~3.2% margin on each edge)
    #    - Center emblem box (~38% to 62% of width/height)
    border = int(round(size * 0.032))
    in_border = (xx < border) | (xx >= w - border) | (yy < border) | (yy >= h - border)

    #c_min = int(round(size * 0.375))
    #c_max = int(round(size * 0.625))
    c_min = int(round(size * 0.385))
    c_max = int(round(size * 0.615))
    in_center = (xx >= c_min) & (xx <= c_max) & (yy >= c_min) & (yy <= c_max)

    # 3. Build the static base canvas:
    #    White interior + exact gold border + exact center emblem
    base = np.full_like(arr, 255)
    base[in_border] = arr[in_border]
    base[in_center] = arr[in_center]

    # 4. Identify QR module pixels (purple/blue dots & finder squares) outside border/center
    #    Anything noticeably darker/more saturated than white background
    non_white = (arr[:, :, 0] < 235) | (arr[:, :, 1] < 235) | (arr[:, :, 2] < 245)
    qr_mask = non_white & (~in_border) & (~in_center)

    # Find horizontal columns that actually contain QR pixels so we animate strip-by-strip
    frames = []

    # First frame: completely blank inside the border except for the center emblem
    frames.append(Image.fromarray(base))

    # Staggered vertical drop: columns across X and rows across Y drop into exact final coordinates
    # Normalized X position (0..1) and Y position (0..1) control when each pixel starts/finishes falling
    x_norm = xx / float(w)
    y_norm = yy / float(h)

    # Stagger start times slightly left-to-right and bottom-to-top so modules cascade naturally
    stagger = 0.35 * x_norm + 0.25 * (1.0 - y_norm)  # range [0.0, 0.60]
    fall_span = 0.40  # each module takes 40% of the drop timeline to land

    for f in range(1, drop_frames + 1):
        global_t = f / float(drop_frames)
        # Local progress per pixel in [0, 1]
        local_t = np.clip((global_t - stagger) / fall_span, 0.0, 1.0)
        # Ease-out cubic so dots decelerate cleanly into place
        eased = 1.0 - (1.0 - local_t) ** 3

        # Vertical offset in pixels (starts above top edge and settles to 0)
        dy = np.round((1.0 - eased) * (yy + border)).astype(np.int32)
        src_y = yy + dy

        frame = base.copy()

        # Only draw pixels whose falling source pixel is within the QR mask and inside the frame
        valid = (src_y >= border) & (src_y < h - border) & (~in_center)
        valid_indices = np.where(valid)
        vy = valid_indices[0]
        vx = valid_indices[1]
        sy = src_y[vy, vx]

        moving_qr = qr_mask[sy, vx]
        fy = vy[moving_qr]
        fx = vx[moving_qr]
        fsy = sy[moving_qr]

        frame[fy, fx] = arr[fsy, fx]
        frames.append(Image.fromarray(frame))

    # 5. Append the exact untouched source image (resized cleanly) and hold for `hold_seconds`
    exact_final = Image.fromarray(arr)
    hold_frames = max(1, int(round(hold_seconds * fps)))
    for _ in range(hold_frames):
        frames.append(exact_final)

    # Frame durations in milliseconds
    frame_duration_ms = int(round(1000 / fps))
    durations = [frame_duration_ms] * len(frames)
    # Extra pause on the initial blank-center frame (0.5s) and full hold at the end
    durations[0] = 500

    # Quantize with a shared palette derived from the exact final QR so colors stay crisp
    palette_src = exact_final.quantize(colors=128, method=Image.Quantize.MEDIANCUT)
    quantized_frames = [
        im.quantize(palette=palette_src, dither=Image.Dither.NONE) for im in frames
    ]

    quantized_frames[0].save(
        output_path,
        save_all=True,
        append_images=quantized_frames[1:],
        duration=durations,
        loop=0,
        optimize=False,
    )
    print(f"Saved {output_path} ({len(quantized_frames)} frames, {size}x{size})")


if __name__ == "__main__":
    create_qr_drop_gif(
        input_path="qrCode.png",
        output_path="qr_animated.gif",
        size=640,
        drop_frames=36,
        hold_seconds=5.0,
        fps=24,
    )