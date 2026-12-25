"""Two backends with the same methods: local folder (emulator) and Amazon S3."""
import os, shutil
from datetime import datetime, timezone
from pathlib import Path


class LocalStorage:
    def __init__(self, root):
        self.root = Path(root)

    def path(self, key):
        return self.root / key

    def exists(self, key):
        return self.path(key).is_file()

    def save(self, key, stream, content_type):
        self.path(key).parent.mkdir(parents=True, exist_ok=True)
        with open(self.path(key), "wb") as out:
            shutil.copyfileobj(stream, out)

    def list(self, prefix):
        folder = self.path(prefix)
        return [{"name": p.name, "size": p.stat().st_size,
                 "date": datetime.fromtimestamp(p.stat().st_mtime, timezone.utc)}
                for p in folder.glob("*")] if folder.exists() else []

    def delete(self, key):
        self.path(key).unlink()

    def link(self, key, name):
        return None


class S3Storage:
    def __init__(self, bucket):
        import boto3
        from botocore.config import Config
        self.bucket = bucket
        self.s3 = boto3.client("s3", region_name=os.getenv("AWS_REGION"),
                               config=Config(signature_version="s3v4"))

    def exists(self, key):
        found = self.s3.list_objects_v2(Bucket=self.bucket, Prefix=key).get("Contents", [])
        return any(o["Key"] == key for o in found)

    def save(self, key, stream, content_type):
        self.s3.upload_fileobj(stream, self.bucket, key,
                               ExtraArgs={"ContentType": content_type or "application/octet-stream"})

    def list(self, prefix):
        pages = self.s3.get_paginator("list_objects_v2").paginate(Bucket=self.bucket, Prefix=prefix)
        return [{"name": o["Key"][len(prefix):], "size": o["Size"], "date": o["LastModified"]}
                for page in pages for o in page.get("Contents", [])]

    def delete(self, key):
        self.s3.delete_object(Bucket=self.bucket, Key=key)

    def link(self, key, name):
        return self.s3.generate_presigned_url("get_object", ExpiresIn=60, Params={
            "Bucket": self.bucket, "Key": key,
            "ResponseContentDisposition": f'attachment; filename="{name}"'})


def make_storage(local_root):
    if os.getenv("STORAGE", "local") == "s3":
        return S3Storage(os.environ["S3_BUCKET"])
    return LocalStorage(local_root)
