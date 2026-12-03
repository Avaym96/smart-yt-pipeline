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


def create_vertical_card(title: str, body_text: str, output_png: str) -> str:
    width, height = 1080, 1920
    img = Image.new("RGB", (width, height), color=(15, 23, 42))
    draw = ImageDraw.Draw(img)

    draw.rectangle([0, 0, width, 180], fill=(37, 99, 235))
    font = ImageFont.load_default()

    def wrap_lines(text_str: str, max_chars: int = 34) -> list[str]:
        words = text_str.split()
        lines = []
        current = ""
        for w in words:
            test = f"{current} {w}".strip()
            if len(test) <= max_chars:
                current = test
            else:
                if current:
                    lines.append(current)
                current = w
        if current:
            lines.append(current)
        return lines

    header_lines = wrap_lines(title, 28)
    body_lines = wrap_lines(body_text, 32)

    y = 320
    for line in header_lines:
        draw.text((80, y), line, fill=(250, 204, 21), font=font)
        y += 45

    y += 80
    for line in body_lines:
        draw.text((80, y), line, fill=(248, 250, 252), font=font)
        y += 42

    img.save(output_png)
    return output_png


def render_video_with_ffmpeg(image_path: str, audio_path: str, output_mp4: str) -> str:
    cmd = [
        "ffmpeg",
        "-y",
        "-loop",
        "1",
        "-i",
        image_path,
        "-i",
        audio_path,
        "-c:v",
        "libx264",
        "-tune",
        "stillimage",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-pix_fmt",
        "yuv420p",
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
    creds = Credentials.from_authorized_user_info(
        creds_info,
        scopes=["[https://www.googleapis.com/auth/youtube.upload](https://www.googleapis.com/auth/youtube.upload)"],
    )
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
