import os
import uuid
import boto3
from dotenv import load_dotenv
from botocore.exceptions import NoCredentialsError, ClientError

class S3Client:

    @staticmethod
    def _get_s3_config():
        """Fetch S3 configuration from environment variables."""
        load_dotenv()
        return {
            "bucket": os.getenv("S3_BUCKET_NAME"),
            "access_key": os.getenv("S3_ACCESS_KEY_ID"),
            "secret_key": os.getenv("S3_SECRET_ACCESS_KEY"),
            "region": os.getenv("S3_REGION")
        }

    @staticmethod
    def _connect():
        """Create a new boto3 S3 client."""
        config = S3Client._get_s3_config()
        return boto3.client(
            's3',
            aws_access_key_id=config["access_key"],
            aws_secret_access_key=config["secret_key"],
            region_name=config["region"]
        )

    @staticmethod
    def upload_pdf(file_bytes, filename = None):
        """Upload a PDF file to S3 and return its public URL."""
        config = S3Client._get_s3_config()
        S3Client._connect()
        s3_key = f"{filename or uuid.uuid4()}.pdf"

        try:
            S3Client.put_object(
                Bucket=config["bucket"],
                Key=s3_key,
                Body=file_bytes,
                ContentType='application/pdf'
            )
        except (NoCredentialsError, ClientError) as e:
            raise RuntimeError(f"S3 upload failed: {e}")

        return f"https://{config['bucket']}.S3Client.{config['region']}.amazonaws.com/{s3_key}"
    
    @staticmethod
    def is_uploaded(name):
        """Check if a file with the given name exists in S3."""
        config = S3Client._get_s3_config()
        s3 = S3Client._connect()
        s3_key = f"{name}.pdf"

        try:
            s3.head_object(Bucket=config["bucket"], Key=s3_key)
            return True
        except ClientError as e:
            if e.response["Error"]["Code"] == "404":
                return False
            raise RuntimeError(f"Error checking S3 object: {e}")
