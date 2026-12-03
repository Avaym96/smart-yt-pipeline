def upload_to_youtube(video_path: str, package: dict):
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
    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=media,
    )

    response = None
    while response is None:
        _, response = request.next_chunk()

    video_id = response.get("id")
    print(f"YouTube-এ আপলোড সফল হয়েছে! Video ID: {video_id}")
    return video_id
