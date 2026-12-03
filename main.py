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


def generate_content_package(topic_hint: str = "interesting facts and smart tips") -> dict:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY পাওয়া যায়নি। GitHub Secrets-এ সেট করো।")

    client = genai.Client(api_key=api_key)

    prompt = f"""
    তুমি একজন YouTube Shorts কন্টেন্ট নির্মাতা।
    বিষয়: {topic_hint}

    একটি আকর্ষণীয় শর্টস ভিডিওর জন্য নিচের JSON ফরম্যাটে উত্তর দাও (শুধুমাত্র বৈধ JSON দেবে):
    {{
      "hook": "প্রথম ২ সেকেন্ডের জোরালো হুক লাইন",
      "narration": "৩০-৪০ সেকেন্ডের সহজ ও স্পষ্ট ভয়েসওভার স্ক্রিপ্ট",
      "slide_text": "ভিডিওর স্ক্রিনে দেখানোর মতো সংক্ষিপ্ত মূল পয়েন্ট (সর্বোচ্চ ১৮০ অক্ষর)",
      "scenes": [
        {{"label": "ধাপ ১", "text": "প্রথম মূল পয়েন্ট বা হুক"}},
        {{"label": "ধাপ ২", "text": "দ্বিতীয় মূল পয়েন্ট"}},
        {{"label": "ধাপ ৩", "text": "তৃতীয় মূল পয়েন্ট"}},
        {{"label": "উপসংহার", "text": "শেষের চমক বা করণীয়"}}
      ],
      "title": "আকর্ষণীয় YouTube Title (৭০ অক্ষরের মধ্যে)",
      "description": "সংক্ষিপ্ত ডেসক্রিপশন ও ৩-৫টি হ্যাশট্যাগ",
      "tags": ["shorts", "facts", "automation", "tips"]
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
        fallback_body = data.get("slide_text") or data.get("narration") or ""
        parts = [p.strip() for p in fallback_body.split("।") if p.strip()]
        if not parts:
            parts = [fallback_body]
        data["scenes"] = [
            {"label": f"ধাপ {idx + 1}", "text": part}
            for idx, part in enumerate(parts[:4])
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
        line_w = bbox[2] - bbox[0]
        if line_w <= max_width:
            current = test
        else:
            if current:
                lines.append(current)
            current = w
    if current:
        lines.append(current)
    return lines


def draw_character(draw: ImageDraw.ImageDraw, cx: int, cy: int, bob_y: int, blink: bool, accent_color: tuple):
    y0 = cy + bob_y

    # Ground shadow
    draw.ellipse([cx - 110, cy + 150, cx + 110, cy + 185], fill=(5, 10, 22))

    # Ears
    draw.ellipse([cx - 125, y0 - 135, cx - 55, y0 - 65], fill=accent_color, outline=(255, 255, 255), width=4)
    draw.ellipse([cx + 55, y0 - 135, cx + 125, y0 - 65], fill=accent_color, outline=(255, 255, 255), width=4)

    # Torso
    draw.rounded_rectangle(
        [cx - 95, y0 + 45, cx + 95, y0 + 165],
        radius=42,
        fill=accent_color,
        outline=(226, 232, 240),
        width=4,
    )

    # Head
    draw.rounded_rectangle(
        [cx - 115, y0 - 115, cx + 115, y0 + 68],
        radius=56,
        fill=(248, 250, 252),
        outline=accent_color,
        width=6,
    )

    # Cheeks
    draw.ellipse([cx - 86, y0 - 4, cx - 50, y0 + 24], fill=(251, 113, 133))
    draw.ellipse([cx + 50, y0 - 4, cx + 86, y0 + 24], fill=(251, 113, 133))

    # Eyes
    if blink:
        draw.line([(cx - 72, y0 - 25), (cx - 28, y0 - 25)], fill=(15, 23, 42), width=7)
        draw.line([(cx + 28, y0 - 25), (cx + 72, y0 - 25)], fill=(15, 23, 42), width=7)
    else:
        draw.ellipse([cx - 70, y0 - 48, cx - 28, y0 - 2], fill=(15, 23, 42))
        draw.ellipse([cx + 28, y0 - 48, cx + 70, y0 - 2], fill=(15, 23, 42))
        draw.ellipse([cx - 60, y0 - 42, cx - 45, y0 - 27], fill=(255, 255, 255))
        draw.ellipse([cx + 38, y0 - 42, cx + 53, y0 - 27], fill=(255, 255, 255))

    # Smile
    draw.arc([cx - 34, y0 + 8, cx + 34, y0 + 44], start=12, end=168, fill=(15, 23, 42), width=6)


def create_scene_frames(hook: str, scenes: list[dict], frames_dir: str, frames_per_scene: int = 24) -> list[str]:
    os.makedirs(frames_dir, exist_ok=True)
    width, height = 1080, 1920
    bn_font_path = ensure_bengali_font()

    top_font = load_font(40, bn_font_path)
    hook_font = load_font(54, bn_font_path)
    label_font = load_font(44, bn_font_path)
    scene_font = load_font(64, bn_font_path)
    footer_font = load_font(38, bn_font_path)

    palette = [
        ((15, 23, 42), (30, 41, 59), (37, 99, 235), (250, 204, 21)),
        ((20, 24, 48), (35, 42, 78), (124, 58, 237), (56, 189, 248)),
        ((12, 33, 38), (22, 54, 62), (13, 148, 136), (250, 204, 21)),
        ((38, 20, 36), (62, 32, 58), (219, 39, 119), (253, 224, 71)),
    ]

    dummy_img = Image.new("RGB", (width, height))
    dummy_draw = ImageDraw.Draw(dummy_img)
    hook_lines = wrap_lines(dummy_draw, hook, hook_font, width - 140)[:2]

    frame_paths = []
    frame_idx = 0
    total_scenes = len(scenes)

    for s_idx, scene in enumerate(scenes):
        bg_col, card_col, accent_col, highlight_col = palette[s_idx % len(palette)]
        label_txt = str(scene.get("label", f"ধাপ {s_idx + 1}"))
        body_txt = str(scene.get("text", ""))
        body_lines = wrap_lines(dummy_draw, body_txt, scene_font, width - 180)[:6]

        for f_i in range(frames_per_scene):
            phase = (2 * math.pi * f_i) / frames_per_scene
            bob_y = int(18 * math.sin(phase))
            blink = (f_i % 12) in (10, 11)
            progress_ratio = ((s_idx * frames_per_scene) + f_i + 1) / max(1, total_scenes * frames_per_scene)

            img = Image.new("RGB", (width, height), color=bg_col)
            draw = ImageDraw.Draw(img)

            # Top header bar + overall video progress bar
            draw.rectangle([0, 0, width, 190], fill=accent_col)
            draw.text((65, 70), f"স্মার্ট শর্টস • দৃশ্য {s_idx + 1}/{total_scenes}", fill=(255, 255, 255), font=top_font)

            draw.rectangle([0, 190, width, 208], fill=(15, 23, 42))
            draw.rectangle([0, 190, int(width * progress_ratio), 208], fill=highlight_col)

            # Hook banner
            hy = 245
            for h_line in hook_lines:
                draw.text((70, hy), h_line, fill=(226, 232, 240), font=hook_font)
                hy += 72

            # Main active scene card
            card_top = max(410, hy + 25)
            card_bottom = 1390
            draw.rounded_rectangle(
                [50, card_top, width - 50, card_bottom],
                radius=40,
                fill=card_col,
                outline=highlight_col,
                width=5,
            )

            # Scene pill badge
            pill_w = min(width - 140, max(240, len(label_txt) * 34 + 60))
            draw.rounded_rectangle(
                [90, card_top + 35, 90 + pill_w, card_top + 105],
                radius=35,
                fill=highlight_col,
            )
            draw.text((120, card_top + 44), label_txt, fill=(15, 23, 42), font=label_font)

            # Scene main text
            sy = card_top + 145
            for line in body_lines:
                draw.text((90, sy), line, fill=(255, 255, 255), font=scene_font)
                sy += 92

            # Animated character in lower section
            draw_character(
                draw,
                cx=width // 2,
                cy=1575,
                bob_y=bob_y,
                blink=blink,
                accent_color=accent_col,
            )

            # Footer
            draw.text(
                (70, height - 95),
                "আরও নতুন শর্টস দেখতে চ্যানেল সাবস্ক্রাইব করো!",
                fill=(203, 213, 225),
                font=footer_font,
            )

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
        val = float(res.stdout.strip())
        return max(val, 5.0)
    except Exception:
        return 30.0


def render_video_with_ffmpeg(frames_dir: str, audio_path: str, output_mp4: str) -> str:
    duration = get_audio_duration(audio_path)
    bg_music_path = "/tmp/ambient_bg.wav"

    # Soft harmonic ambient bed
    bg_cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-i",
        f"sine=frequency=196:duration={duration + 2}",
        "-f",
        "lavfi",
        "-i",
        f"sine=frequency=293.66:duration={duration + 2}",
        "-filter_complex",
        "[0:a]volume=0.025[a0];[1:a]volume=0.015[a1];[a0][a1]amix=inputs=2:duration=shortest[bgm]",
        "-map",
        "[bgm]",
        bg_music_path,
    ]
    subprocess.run(bg_cmd, check=True)

    frame_pattern = os.path.join(frames_dir, "frame_%04d.png")

    cmd = [
        "ffmpeg",
        "-y",
        "-framerate",
        "12",
        "-stream_loop",
        "-1",
        "-i",
        frame_pattern,
        "-i",
        audio_path,
        "-i",
        bg_music_path,
        "-filter_complex",
        "[1:a]volume=1.35[voice];[voice][2:a]amix=inputs=2:duration=first:dropout_transition=2[outa]",
        "-map",
        "0:v",
        "-map",
        "[outa]",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-shortest",
        output_mp4,
    ]
    subprocess.run(cmd, check=True)
    return output_mp4


def upload_to_youtube_if_configured(video_path: str, package: dict) -> str | None:
    token_json = os.environ.get("YOUTUBE_TOKEN_JSON")
    if not token_json:
        print("YOUTUBE_TOKEN_JSON সেট করা নেই—YouTube আপলোড স্কিপ করা হলো।")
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
        print("ইমেইল সিক্রেট সেট করা নেই—ইমেইল নোটিফিকেশন স্কিপ করা হলো।")
        return

    yt_link = (
        f"[https://studio.youtube.com/video/](https://studio.youtube.com/video/){video_id}/edit"
        if video_id
        else "YouTube আপলোড এখনো কনফিগার করা হয়নি।"
    )

    body_text = (
        f"আজকের অটোমেটেড ভিডিও তৈরি হয়ে গেছে!\n\n"
        f"Title: {package.get('title', '')}\n"
        f"Hook: {package.get('hook', '')}\n"
        f"Status: Private (YouTube Studio থেকে দেখে পাবলিক করতে পারো)\n"
        f"YouTube Studio Link: {yt_link}\n"
    )

    msg = MIMEText(body_text, _charset="utf-8")
    msg["Subject"] = f"Video Ready: {package.get('title', 'New Shorts')[:60]}"
    msg["From"] = smtp_email
    msg["To"] = notify_email

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(smtp_email, app_password)
        server.send_message(msg)

    print("ইমেইল নোটিফিকেশন পাঠানো হয়েছে!")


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
        hook=package.get("hook", "স্মার্ট শর্টস"),
        scenes=package.get("scenes", []),
        frames_dir=frames_dir,
        frames_per_scene=24,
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
