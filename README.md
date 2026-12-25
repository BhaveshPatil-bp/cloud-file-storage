# SkillOrbit Drive: cloud-based file storage

## Run locally (local storage emulator)
    python -m venv .venv
    source .venv/bin/activate        # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    cp .env.example .env             # Windows: copy .env.example .env
    python app.py
Open http://127.0.0.1:5000 and create an account. Tests: `python test_app.py`

## Use Amazon S3
1. Create a bucket. Keep "Block all public access" ON.
2. Create an IAM user with only this policy (replace BUCKET):

```json
{"Version":"2012-10-17","Statement":[
 {"Effect":"Allow","Action":"s3:ListBucket","Resource":"arn:aws:s3:::BUCKET"},
 {"Effect":"Allow","Action":["s3:GetObject","s3:PutObject","s3:DeleteObject"],"Resource":"arn:aws:s3:::BUCKET/*"}]}
```
3. Put the access key, bucket and region in `.env`, set `STORAGE=s3`, restart.

Never commit `.env`. Check free-tier limits before using AWS.
