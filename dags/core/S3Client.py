import os
import uuid
import boto3
from dotenv import load_dotenv
from botocore.exceptions import NoCredentialsError, ClientError


class _BaseUploader:
    """Base uploader with common logic for all S3 prefixed clients like Order, Invoice, Quote."""
    prefix = ""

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

    @classmethod
    def _connect(cls):
        """Create an S3 client using boto3."""
        config = cls._get_s3_config()
        return boto3.client(
            's3',
            aws_access_key_id=config["access_key"],
            aws_secret_access_key=config["secret_key"],
            region_name=config["region"]
        )

    @classmethod
    def upload(cls, file_bytes, filename=None):
        """
        Upload a PDF to S3 with prefix-based key (e.g., Order/filename.pdf).
        Returns the public URL of the uploaded file.
        """
        config = cls._get_s3_config()
        s3 = cls._connect()
        s3_key = f"{cls.prefix}/{filename or uuid.uuid4()}.pdf"

        try:
            s3.put_object(
                Bucket=config["bucket"],
                Key=s3_key,
                Body=file_bytes,
                ContentType='application/pdf'
            )
        except (NoCredentialsError, ClientError) as e:
            raise RuntimeError(f"S3 upload failed: {e}")

        return f"https://{config['bucket']}.s3.{config['region']}.amazonaws.com/{s3_key}"

    @classmethod
    def is_uploaded(cls, name):
        """
        Check if a file with the given name exists in S3 under the appropriate prefix.
        Returns True if exists, False otherwise.
        """
        config = cls._get_s3_config()
        s3 = cls._connect()
        s3_key = f"{cls.prefix}/{name}.pdf"

        try:
            s3.head_object(Bucket=config["bucket"], Key=s3_key)
            return True
        except ClientError as e:
            if e.response["Error"]["Code"] == "404":
                return False
            raise RuntimeError(f"Error checking S3 object: {e}")


class Order(_BaseUploader):
    prefix = "Order"

class Invoice(_BaseUploader):
    prefix = "Invoice"

class Quote(_BaseUploader):
    prefix = "Quote"


class S3Client:
    Order = Order
    Invoice = Invoice
    Quote = Quote
