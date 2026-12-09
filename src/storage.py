"""Access the Onyxia S3-compatible object store through the course AWS profile."""
import os

import boto3
from botocore.config import Config
from botocore.session import Session as BotocoreSession

from source import sha256, validate_source


class ProjectStorage:
    def __init__(self, bucket, prefix):
        self.bucket = bucket
        self.prefix = prefix
        profile = os.environ.get("AWS_PROFILE", "default")
        config_session = BotocoreSession()
        session_options = {}
        if profile in config_session.available_profiles:
            config_session.set_config_variable("profile", profile)
            session_options["profile_name"] = profile
        session = boto3.Session(botocore_session=config_session, **session_options)
        endpoint = os.environ.get("S3_ENDPOINT_URL") or os.environ.get("AWS_ENDPOINT_URL_S3")
        endpoint = endpoint or config_session.get_scoped_config().get("endpoint_url")
        endpoint = endpoint or os.environ.get("AWS_S3_ENDPOINT")
        if not endpoint:
            raise ValueError("Configure endpoint_url in the AWS profile or set S3_ENDPOINT_URL.")
        if "://" not in endpoint:
            endpoint = "https://" + endpoint
        self.client = session.client(
            "s3",
            endpoint_url=endpoint,
            region_name=session.region_name or os.environ.get("AWS_REGION") or "us-east-1",
            config=Config(
                s3={"addressing_style": "path"},
                request_checksum_calculation="when_required",
                response_checksum_validation="when_required",
            ),
        )

    def put(self, path, key):
        digest = sha256(path)
        with path.open("rb") as stream:
            self.client.put_object(
                Bucket=self.bucket, Key=key, Body=stream, Metadata={"sha256": digest}
            )
        saved = self.client.head_object(Bucket=self.bucket, Key=key)
        if saved["ContentLength"] != path.stat().st_size or saved["Metadata"].get("sha256") != digest:
            raise ValueError(f"S3 object metadata mismatch: {key}")

    def stage_bronze(self, source, copy):
        key = f"{self.prefix}/raw/hour.csv"
        self.put(source, key)
        self.client.download_file(self.bucket, key, str(copy))
        validate_source(copy)
        return key

    def inventory(self, prefix):
        for page in self.client.get_paginator("list_objects_v2").paginate(Bucket=self.bucket, Prefix=prefix):
            for entry in page.get("Contents", []):
                yield entry["Key"], entry["Size"]
