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

    return json.loads(raw_text)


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


def draw_animated_character(draw: ImageDraw.ImageDraw, cx: int, cy: int, bob_y: int, blink: bool):
    y0 = cy + bob_y

    # Soft shadow under character
    draw.ellipse([cx - 85, cy + 125, cx + 85, cy + 155], fill=(8, 15, 30))

    # Ears
    draw.ellipse([cx - 105, y0 - 115, cx - 45, y0 - 55], fill=(59, 130, 246), outline=(147, 197, 253), width=4)
    draw.ellipse([cx + 45, y0 - 115, cx + 105, y0 - 55], fill=(59, 130, 246), outline=(147, 197, 253), width=4)

    # Body / hoodie
    draw.rounded_rectangle(
        [cx - 80, y0 + 35, cx + 80, y0 + 135],
        radius=35,
        fill=(37, 99, 235),
        outline=(191, 219, 254),
        width=4,
    )

    # Head
    draw.rounded_rectangle(
        [cx - 95, y0 - 95, cx + 95, y0 + 55],
        radius=48,
        fill=(248, 250, 252),
        outline=(59, 130, 246),
        width=5,
    )

    # Rosy cheeks
    draw.ellipse([cx - 72, y0 - 5, cx - 42, y0 + 18], fill=(251, 146, 160))
    draw.ellipse([cx + 42, y0 - 5, cx + 72, y0 + 18], fill=(251, 146, 160))

    # Eyes (blinking or open)
    if blink:
        draw.line([(cx - 58, y0 - 22), (cx - 24, y0 - 22)], fill=(15, 23, 42), width=6)
        draw.line([(cx + 24, y0 - 22), (cx + 58, y0 - 22)], fill=(15, 23, 42), width=6)
    else:
        draw.ellipse([cx - 56, y0 - 40, cx - 22, y0 - 4], fill=(15, 23, 42))
        draw.ellipse([cx + 22, y0 - 40, cx + 56, y0 - 4], fill=(15, 23, 42))
        # Eye shine
        draw.ellipse([cx - 48, y0 - 36, cx - 36, y0 - 24], fill=(255, 255, 255))
        draw.ellipse([cx + 30, y0 - 36, cx + 42, y0 - 24], fill=(255, 255, 255))

    # Friendly smile
    draw.arc([cx - 28, y0 + 4, cx + 28, y0 + 34], start=10, end=170, fill=(15, 23, 42), width=5)


def create_animation_frames(title: str, body_text: str, frames_dir: str, num_frames: int = 48) -> list[str]:
    os.makedirs(frames_dir, exist_ok=True)
    width, height = 1080, 1920
    bn_font_path = ensure_bengali_font()

    badge_font = load_font(38, bn_font_path)
    title_font = load_font(58, bn_font_path)
    body_font = load_font(44, bn_font_path)
    footer_font = load_font(36, bn_font_path)

    # Pre-wrap text once
    dummy_img = Image.new("RGB", (width, height))
    dummy_draw = ImageDraw.Draw(dummy_img)
    max_text_width = width - 220
    header_lines = wrap_lines(dummy_draw, title, title_font, max_text_width)
    body_lines = wrap_lines(dummy_draw, body_text, body_font, max_text_width)

    frame_paths = []
    for i in range(num_frames):
        phase = (2 * math.pi * i) / num_frames
        bob_y = int(14 * math.sin(phase))
        pulse_w = int(260 + 80 * math.sin(phase))
        blink = (i % 16) in (14, 15)

        img = Image.new("RGB", (width, height), color=(15, 23, 42))
        draw = ImageDraw.Draw(img)

        # Top header bar + animated accent bar
        draw.rectangle([0, 0, width, 210], fill=(37, 99, 235))
        draw.rectangle([0, 210, width, 224], fill=(250, 204, 21))
        draw.text((70, 82), "SMART SHORTS • LIVE TIPS", fill=(255, 255, 255), font=badge_font)

        # Main content card
        draw.rounded_rectangle(
            [55, 275, width - 55, 1435],
            radius=36,
            fill=(30, 41, 59),
            outline=(71, 85, 105),
            width=4,
        )

        # Animated progress/accent strip inside card top
        draw.rounded_rectangle([95, 310, 95 + pulse_w, 324], radius=7, fill=(56, 189, 248))

        y = 355
        for line in header_lines[:4]:
            draw.text((95, y), line, fill=(250, 204, 21), font=title_font)
            y += 78

        y += 18
        draw.line([(95, y), (width - 95, y)], fill=(100, 116, 139), width=4)
        y += 45

        for line in body_lines[:8]:
            draw.text((95, y), line, fill=(248, 250, 252), font=body_font)
            y += 66

        # Animated character at bottom-center above footer
        draw_animated_character(draw, cx=width // 2, cy=1610, bob_y=bob_y, blink=blink)

        # Footer text
        draw.text(
            (75, height - 105),
            "প্রতিদিন নতুন টিপস ও তথ্য পেতে সাবস্ক্রাইব করো!",
            fill=(148, 163, 184),
            font=footer_font,
        )

        f_path = os.path.join(frames_dir, f"frame_{i:03d}.png")
        img.save(f_path)
        frame_paths.append(f_path)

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

    # Generate a soft, gentle harmonic background bed (low volume so voiceover stays crystal clear)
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

    frame_pattern = os.path.join(frames_dir, "frame_%03d.png")

    # Loop animated frames smoothly for the full voiceover duration + mix voice + soft bg sound
    cmd = [
        "ffmpeg",
        "-y",
        "-framerate",
        "16",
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
    create_animation_frames(
        title=package.get("hook", "Smart Shorts"),
        body_text=package.get("slide_text", package.get("narration", "")),
        frames_dir=frames_dir,
        num_frames=48,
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
