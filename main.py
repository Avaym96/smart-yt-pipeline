import json
import os
import smtplib
import subprocess
from email.mime.text import MIMEText
from google import genai
from gtts import gTTS
from PIL import Image, ImageDraw, ImageFont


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


def load_font(size: int):
    font_candidates = [
        "/usr/share/fonts/truetype/noto/NotoSansBengali-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansBengali-Regular.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansBengali-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in font_candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def create_vertical_card(title: str, body_text: str, output_png: str) -> str:
    width, height = 1080, 1920
    img = Image.new("RGB", (width, height), color=(15, 23, 42))
    draw = ImageDraw.Draw(img)

    # Top header banner & accent bar
    draw.rectangle([0, 0, width, 220], fill=(37, 99, 235))
    draw.rectangle([0, 220, width, 232], fill=(250, 204, 21))

    # Content card box
    draw.rounded_rectangle(
        [60, 300, width - 60, height - 220],
        radius=36,
        fill=(30, 41, 59),
        outline=(71, 85, 105),
        width=3,
    )

    badge_font = load_font(38)
    title_font = load_font(62)
    body_font = load_font(46)
    footer_font = load_font(34)

    draw.text((80, 85), "SMART SHORTS • TIPS & FACTS", fill=(255, 255, 255), font=badge_font)

    def wrap_lines(text_str: str, font_obj, max_width: int) -> list[str]:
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

    max_text_width = width - 200
    header_lines = wrap_lines(title, title_font, max_text_width)
    body_lines = wrap_lines(body_text, body_font, max_text_width)

    y = 370
    for line in header_lines:
        draw.text((100, y), line, fill=(250, 204, 21), font=title_font)
        y += 82

    # Divider line
    y += 20
    draw.line([(100, y), (width - 100, y)], fill=(100, 116, 139), width=3)
    y += 50

    for line in body_lines:
        draw.text((100, y), line, fill=(248, 250, 252), font=body_font)
        y += 66

    draw.text((100, height - 130), "Follow for more daily smart tips!", fill=(148, 163, 184), font=footer_font)

    img.save(output_png)
    return output_png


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


def render_video_with_ffmpeg(image_path: str, audio_path: str, output_mp4: str) -> str:
    duration = get_audio_duration(audio_path)
    fps = 30
    total_frames = int(duration * fps) + fps

    # Subtle slow zoom-in motion so it feels like a dynamic video rather than a frozen image
    vf_filter = (
        f"scale=1200:2134,"
        f"zoompan=z='min(zoom+0.0008,1.12)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={total_frames}:s=1080x1920:fps={fps},"
        f"format=yuv420p"
    )

    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        image_path,
        "-i",
        audio_path,
        "-vf",
        vf_filter,
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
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

    image_path = create_vertical_card(
        title=package.get("hook", "Smart Shorts"),
        body_text=package.get("slide_text", package.get("narration", "")),
        output_png="output/slide.png",
    )

    video_path = render_video_with_ffmpeg(
        image_path=image_path,
        audio_path=audio_path,
        output_mp4="output/short_video.mp4",
    )

    video_id = upload_to_youtube_if_configured(video_path, package)
    send_email_notification(package, video_id)
    print("পুরো স্মার্ট পাইপলাইন সফলভাবে চলেছে!")


if __name__ == "__main__":
    main()
