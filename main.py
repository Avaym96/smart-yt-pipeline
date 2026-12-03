import json
import math
import os
import smtplib
import subprocess
import urllib.request
from email.mime.text import MIMEText
from google import genai
from gtts import gTTS
from PIL import Image, ImageDraw, ImageFont


NOTO_BN_FONT_URL = "https://github.com/google/fonts/raw/main/ofl/notosansbengali/NotoSansBengali%5Bwdth%2Cwght%5D.ttf"
LOCAL_BN_FONT = "/tmp/NotoSansBengali.ttf"


def generate_content_package(
    topic_hint: str = "mind-blowing facts, psychology tricks, or smart life hacks"
) -> dict:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY pawa jayni. GitHub Secrets-e set koro.")

    client = genai.Client(api_key=api_key)

    prompt = f"""
    তুমি একজন ভাইরাল বাংলা YouTube Shorts ক্রিয়েটর।
    বিষয়: {topic_hint}

    একটি দ্রুত, আকর্ষণীয় ও ভাইরাল হওয়ার মতো ৩৫-৪০ সেকেন্ডের বাংলা শর্টস বানাও।
    প্রতিটি দৃশ্যে স্ক্রিনে খুব ছোট, পাঞ্চি লেখা থাকবে (বড় অনুচ্ছেদ নয়) এবং একটি বড় হাইলাইট শব্দ/সংখ্যা থাকবে।
    শুধুমাত্র বৈধ JSON ফরম্যাটে উত্তর দাও:
    {{
      "hook": "প্রথম ২ সেকেন্ডে দর্শককে আটকানোর মতো চমকপ্রদ প্রশ্ন বা লাইন",
      "narration": "পুরো ভিডিওর সহজ, দ্রুত ও আকর্ষণীয় বাংলা ভয়েসওভার স্ক্রিপ্ট (৩৫-৪০ সেকেন্ড)",
      "scenes": [
        {{"badge": "হুক", "big_stat": "৯০% ভুল!", "caption": "আপনিও কি প্রতিদিন এই ভুল করছেন?", "visual": "cube"}},
        {{"badge": "তথ্য ১", "big_stat": "১ম ধাপ", "caption": "প্রথম আসল কারণটা জানলে অবাক হবেন", "visual": "chart"}},
        {{"badge": "তথ্য ২", "big_stat": "২য় ধাপ", "caption": "সঠিক নিয়ম মেনে চললে ফল পাবেন দ্রুত", "visual": "cube"}},
        {{"badge": "চমক", "big_stat": "১০০% কাজ", "caption": "আজ থেকেই শুরু করুন, পার্থক্য নিজেই দেখুন!", "visual": "chart"}}
      ],
      "title": "ভাইরাল হওয়ার মতো আকর্ষণীয় বাংলা Title (৭০ অক্ষরের মধ্যে)",
      "description": "সংক্ষিপ্ত বিবরণ ও ৩-৫টি হ্যাশট্যাগ",
      "tags": ["shorts", "facts", "banglashorts", "viral", "tips"]
    }}
    """

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
    )

    raw_text = response.text.strip()
    if raw_text.startswith("```"):
        raw_text = raw_text.strip("`")
        if raw_text.startswith("json"):
            raw_text = raw_text[4:].strip()

    data = json.loads(raw_text)
    if not isinstance(data.get("scenes"), list) or len(data["scenes"]) == 0:
        data["scenes"] = [
            {"badge": "শুরু", "big_stat": "জানেন কি?", "caption": data.get("hook", "দারুণ তথ্য!"), "visual": "cube"},
            {"badge": "মূল কথা", "big_stat": "১০০%", "caption": "এটি আপনার সময় ও পরিশ্রম বাঁচাবে", "visual": "chart"},
        ]
    return data


def create_voiceover(text: str, output_mp3: str, lang: str = "bn") -> str:
    tts = gTTS(text=text, lang=lang, slow=False)
    tts.save(output_mp3)
    return output_mp3


def ensure_bengali_font() -> str | None:
    system_paths = [
        "/usr/share/fonts/truetype/noto/NotoSansBengali-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansBengali-Regular.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansBengali-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansBengali[wdth,wght].ttf",
    ]
    for p in system_paths:
        if os.path.exists(p) and os.path.getsize(p) > 10000:
            return p

    if os.path.exists(LOCAL_BN_FONT) and os.path.getsize(LOCAL_BN_FONT) > 10000:
        return LOCAL_BN_FONT

    try:
        req = urllib.request.Request(
            NOTO_BN_FONT_URL,
            headers={"User-Agent": "Mozilla/5.0"},
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = resp.read()
            if len(data) > 10000:
                with open(LOCAL_BN_FONT, "wb") as f:
                    f.write(data)
                return LOCAL_BN_FONT
    except Exception as e:
        print(f"Font download warning: {e}")

    return None


def load_font(size: int, bn_font_path: str | None):
    if bn_font_path:
        try:
            return ImageFont.truetype(bn_font_path, size=size)
        except Exception:
            pass
    for fallback in [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]:
        if os.path.exists(fallback):
            try:
                return ImageFont.truetype(fallback, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def wrap_lines(draw: ImageDraw.ImageDraw, text_str: str, font_obj, max_width: int) -> list[str]:
    words = text_str.split()
    lines = []
    current = ""
    for w in words:
        test = f"{current} {w}".strip()
        bbox = draw.textbbox((0, 0), test, font=font_obj)
        if (bbox[2] - bbox[0]) <= max_width:
            current = test
        else:
            if current:
                lines.append(current)
            current = w
    if current:
        lines.append(current)
    return lines


def draw_isometric_cube(draw: ImageDraw.ImageDraw, cx: int, cy: int, size: int, top_c, left_c, right_c):
    dx = int(size * 0.866)
    dy = int(size * 0.5)

    # Top face
    top_pts = [(cx, cy - size), (cx + dx, cy - dy), (cx, cy), (cx - dx, cy - dy)]
    draw.polygon(top_pts, fill=top_c, outline=(15, 23, 42))

    # Left face
    left_pts = [(cx - dx, cy - dy), (cx, cy), (cx, cy + size), (cx - dx, cy + dy)]
    draw.polygon(left_pts, fill=left_c, outline=(15, 23, 42))

    # Right face
    right_pts = [(cx, cy), (cx + dx, cy - dy), (cx + dx, cy + dy), (cx, cy + size)]
    draw.polygon(right_pts, fill=right_c, outline=(15, 23, 42))


def draw_animated_chart(draw: ImageDraw.ImageDraw, cx: int, cy: int, phase: float, accent_c: tuple):
    bar_w = 72
    gap = 36
    heights = [110, 175, 250, 320]
    start_x = cx - ((len(heights) * bar_w + (len(heights) - 1) * gap) // 2)
    base_y = cy + 160

    # Base line
    draw.line([(start_x - 30, base_y), (start_x + 4 * (bar_w + gap), base_y)], fill=(15, 23, 42), width=8)

    for idx, h in enumerate(heights):
        anim_h = int(h * (0.85 + 0.15 * math.sin(phase + idx * 0.9)))
        x0 = start_x + idx * (bar_w + gap)
        y0 = base_y - anim_h
        col = accent_c if idx == len(heights) - 1 else (30, 41, 59)
        draw.rounded_rectangle([x0, y0, x0 + bar_w, base_y], radius=16, fill=col, outline=(15, 23, 42), width=4)


def create_scene_frames(scenes: list[dict], frames_dir: str, frames_per_scene: int = 48) -> list[str]:
    os.makedirs(frames_dir, exist_ok=True)
    width, height = 1080, 1920
    bn_font_path = ensure_bengali_font()

    badge_font = load_font(44, bn_font_path)
    stat_font = load_font(112, bn_font_path)
    caption_font = load_font(62, bn_font_path)
    footer_font = load_font(36, bn_font_path)

    # Vibrant high-contrast palettes: (bg, card_bg, accent, dark_text, cube_top, cube_left, cube_right)
    palettes = [
        ((250, 204, 21), (255, 255, 255), (37, 99, 235), (15, 23, 42), (96, 165, 250), (37, 99, 235), (29, 78, 216)),
        ((37, 99, 235), (248, 250, 252), (250, 204, 21), (15, 23, 42), (253, 224, 71), (234, 179, 8), (202, 138, 4)),
        ((16, 185, 129), (255, 255, 255), (15, 23, 42), (15, 23, 42), (56, 189, 248), (14, 165, 233), (3, 105, 161)),
        ((244, 63, 94), (255, 255, 255), (250, 204, 21), (15, 23, 42), (251, 146, 60), (234, 88, 12), (194, 65, 12)),
    ]

    dummy_img = Image.new("RGB", (width, height))
    dummy_draw = ImageDraw.Draw(dummy_img)

    frame_paths = []
    frame_idx = 0
    total_scenes = len(scenes)

    for s_idx, scene in enumerate(scenes):
        bg_c, card_c, accent_c, text_c, c_top, c_left, c_right = palettes[s_idx % len(palettes)]
        badge_txt = str(scene.get("badge", f"ধাপ {s_idx + 1}"))
        stat_txt = str(scene.get("big_stat", "১০০%"))
        cap_txt = str(scene.get("caption", ""))
        visual_type = str(scene.get("visual", "cube"))

        cap_lines = wrap_lines(dummy_draw, cap_txt, caption_font, width - 220)[:3]

        for f_i in range(frames_per_scene):
            phase = (2 * math.pi * f_i) / frames_per_scene
            bob_y = int(22 * math.sin(phase))
            # Smooth pop-in for first 8 frames of each scene
            pop_offset = int(max(0, (8 - f_i) * 18))
            progress_ratio = ((s_idx * frames_per_scene) + f_i + 1) / max(1, total_scenes * frames_per_scene)

            img = Image.new("RGB", (width, height), color=bg_c)
            draw = ImageDraw.Draw(img)

            # Subtle background grid dots
            for gx in range(60, width, 120):
                for gy in range(120, height - 120, 120):
                    draw.ellipse([gx - 4, gy - 4, gx + 4, gy + 4], fill=(255, 255, 255))

            # Top progress bar
            draw.rectangle([0, 0, width, 24], fill=(15, 23, 42))
            draw.rectangle([0, 0, int(width * progress_ratio), 24], fill=(255, 255, 255))

            # Top Badge Pill
            pill_w = min(width - 160, max(260, len(badge_txt) * 38 + 80))
            pill_x0 = (width - pill_w) // 2
            draw.rounded_rectangle([pill_x0, 110, pill_x0 + pill_w, 195], radius=42, fill=(15, 23, 42))
            b_bbox = draw.textbbox((0, 0), badge_txt, font=badge_font)
            b_w = b_bbox[2] - b_bbox[0]
            draw.text(((width - b_w) // 2, 124), badge_txt, fill=(255, 255, 255), font=badge_font)

            # Big Stat / Highlight Box
            stat_bbox = draw.textbbox((0, 0), stat_txt, font=stat_font)
            stat_w = stat_bbox[2] - stat_bbox[0]
            draw.text(((width - stat_w) // 2, 260 + pop_offset), stat_txt, fill=text_c, font=stat_font)

            # Central Animated Visual (3D Cube or Animated Bar Chart)
            vis_cy = 760 + bob_y
            if visual_type == "chart":
                draw.rounded_rectangle(
                    [110, 500, width - 110, 1020],
                    radius=48,
                    fill=card_c,
                    outline=(15, 23, 42),
                    width=8,
                )
                draw_animated_chart(draw, width // 2, 760, phase, accent_c)
            else:
                # Shadow + Floating 3D Isometric Cube
                draw.ellipse([width // 2 - 170, 955, width // 2 + 170, 1005], fill=(15, 23, 42))
                draw_isometric_cube(draw, width // 2, vis_cy, 190, c_top, c_left, c_right)

            # Bottom Bold Caption Card (with pop-in)
            card_top = 1130 + pop_offset
            card_bottom = 1600 + pop_offset
            draw.rounded_rectangle(
                [70, card_top + 14, width - 56, card_bottom + 14],
                radius=44,
                fill=(15, 23, 42),
            )
            draw.rounded_rectangle(
                [60, card_top, width - 70, card_bottom],
                radius=44,
                fill=card_c,
                outline=(15, 23, 42),
                width=8,
            )

            cy_text = card_top + 70
            for line in cap_lines:
                l_bbox = draw.textbbox((0, 0), line, font=caption_font)
                l_w = l_bbox[2] - l_bbox[0]
                draw.text(((width - l_w) // 2, cy_text), line, fill=text_c, font=caption_font)
                cy_text += 95

            # Footer
            f_txt = "আরও দারুণ ভিডিও পেতে Subscribe করো!"
            f_bbox = draw.textbbox((0, 0), f_txt, font=footer_font)
            f_w = f_bbox[2] - f_bbox[0]
            draw.text(((width - f_w) // 2, height - 110), f_txt, fill=text_c, font=footer_font)

            out_p = os.path.join(frames_dir, f"frame_{frame_idx:04d}.png")
            img.save(out_p)
            frame_paths.append(out_p)
            frame_idx += 1

    return frame_paths


def get_audio_duration(audio_path: str) -> float:
    probe_cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        audio_path,
    ]
    try:
        res = subprocess.run(probe_cmd, capture_output=True, text=True, check=True)
        return max(float(res.stdout.strip()), 5.0)
    except Exception:
        return 30.0


def render_video_with_ffmpeg(frames_dir: str, audio_path: str, output_mp4: str) -> str:
    duration = get_audio_duration(audio_path)
    bg_music_path = "/tmp/warm_bgm.wav"

    # Warm, soft low-passed ambient chord bed
    bg_cmd = [
        "ffmpeg",
        "-y",
        "-f", "lavfi", "-i", f"sine=frequency=130.81:duration={duration + 2}",
        "-f", "lavfi", "-i", f"sine=frequency=196.00:duration={duration + 2}",
        "-f", "lavfi", "-i", f"sine=frequency=261.63:duration={duration + 2}",
        "-filter_complex",
        "[0:a]volume=0.02[a0];[1:a]volume=0.015[a1];[2:a]volume=0.01[a2];[a0][a1][a2]amix=inputs=3:duration=shortest,lowpass=f=450[bgm]",
        "-map", "[bgm]",
        bg_music_path,
    ]
    subprocess.run(bg_cmd, check=True)

    frame_pattern = os.path.join(frames_dir, "frame_%04d.png")

    cmd = [
        "ffmpeg",
        "-y",
        "-framerate", "24",
        "-stream_loop", "-1",
        "-i", frame_pattern,
        "-i", audio_path,
        "-i", bg_music_path,
        "-filter_complex",
        "[1:a]volume=1.4[voice];[voice][2:a]amix=inputs=2:duration=first:dropout_transition=2[outa]",
        "-map", "0:v",
        "-map", "[outa]",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "128k",
        "-shortest",
        output_mp4,
    ]
    subprocess.run(cmd, check=True)
    return output_mp4


def upload_to_youtube_if_configured(video_path: str, package: dict) -> str | None:
    token_json = os.environ.get("YOUTUBE_TOKEN_JSON")
    if not token_json:
        print("YOUTUBE_TOKEN_JSON set kora nei—YouTube upload skip kora holo.")
        return None

    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    creds_info = json.loads(token_json)
    creds = Credentials.from_authorized_user_info(creds_info)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())

    youtube = build("youtube", "v3", credentials=creds)

    body = {
        "snippet": {
            "title": package.get("title", "Auto Shorts")[:100],
            "description": package.get("description", ""),
            "tags": package.get("tags", []),
            "categoryId": "22",
        },
        "status": {
            "privacyStatus": "private",
        },
    }

    media = MediaFileUpload(video_path, chunksize=-1, resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        _, response = request.next_chunk()

    video_id = response.get("id")
    print("YouTube আপলোড সম্পন্ন! Video ID:", video_id)
    return video_id


def send_email_notification(package: dict, video_id: str | None):
    smtp_email = os.environ.get("SMTP_EMAIL")
    app_password = os.environ.get("SMTP_APP_PASSWORD")
    notify_email = os.environ.get("NOTIFY_EMAIL") or smtp_email

    if not smtp_email or not app_password or not notify_email:
        print("Email secret set kora nei—email notification skip kora holo.")
        return

    yt_link = (
        f"[https://studio.youtube.com/video/](https://studio.youtube.com/video/){video_id}/edit"
        if video_id
        else "YouTube upload ekhono configure kora hoyni."
    )

    body_text = (
        f"Ajker automated Shorts video ready!\n\n"
        f"Title: {package.get('title', '')}\n"
        f"Hook: {package.get('hook', '')}\n"
        f"Status: Private\n"
        f"YouTube Studio Link: {yt_link}\n"
    )

    msg = MIMEText(body_text, _charset="utf-8")
    msg["Subject"] = f"Video Ready: {package.get('title', 'New Shorts')[:60]}"
    msg["From"] = smtp_email
    msg["To"] = notify_email

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(smtp_email, app_password)
        server.send_message(msg)

    print("Email notification pathano hoyeche!")


def main():
    os.makedirs("output", exist_ok=True)

    package = generate_content_package()
    with open("output/video_meta.json", "w", encoding="utf-8") as f:
        json.dump(package, f, ensure_ascii=False, indent=2)

    audio_path = create_voiceover(
        text=package.get("narration", package.get("hook", "")),
        output_mp3="output/voice.mp3",
        lang="bn",
    )

    frames_dir = "/tmp/anim_frames"
    create_scene_frames(
        scenes=package.get("scenes", []),
        frames_dir=frames_dir,
        frames_per_scene=48,
    )

    video_path = render_video_with_ffmpeg(
        frames_dir=frames_dir,
        audio_path=audio_path,
        output_mp4="output/short_video.mp4",
    )

    video_id = upload_to_youtube_if_configured(video_path, package)
    send_email_notification(package, video_id)
    print("পুরো স্মার্ট পাইপলাইন সফলভাবে চলেছে!")


if __name__ == "__main__":
    main()
