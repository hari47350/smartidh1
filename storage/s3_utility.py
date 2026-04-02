#storage/s3_utility.py
"""
----------------------------------
AWS S3 Utility for Smart IDH project

Features
--------
• Upload, download, delete, update files and folders
• Handles private buckets
• Supports folder-aware operations (recursive)
• Supports selective file operations
• Preserves folder structure

Dependencies
------------
pip install boto3
"""

import os
import boto3
from botocore.exceptions import ClientError, NoCredentialsError


class S3Utility:
    """AWS S3 utility class for uploading, downloading, deleting, and updating files/folders."""

    def __init__(self, bucket_name: str = "smart-idh", region_name: str = None):
        self.bucket_name = bucket_name
        region = region_name or os.getenv("AWS_REGION", "us-east-1")
        self.s3 = boto3.client("s3", region_name=region)

    # ------------------------------------------------------------------
    # Internal helper
    # ------------------------------------------------------------------
    def _safe_call(self, func, *args, **kwargs):
        try:
            return func(*args, **kwargs)
        except NoCredentialsError:
            raise RuntimeError("❌ AWS credentials not configured.")
        except ClientError as e:
            raise RuntimeError(f"❌ S3 client error: {e}")

    # ------------------------------------------------------------------
    # Upload
    # ------------------------------------------------------------------
    def upload_file(self, local_path: str, s3_key: str):
        if not os.path.exists(local_path):
            raise FileNotFoundError(f"File not found: {local_path}")
        self._safe_call(self.s3.upload_file, local_path, self.bucket_name, s3_key)
        print(f"✅ Uploaded: {local_path} → s3://{self.bucket_name}/{s3_key}")

    def upload_folder(self, folder_path: str, s3_prefix: str = ""):
        if not os.path.isdir(folder_path):
            raise NotADirectoryError(f"Not a directory: {folder_path}")
        for root, _, files in os.walk(folder_path):
            for file in files:
                local_file = os.path.join(root, file)
                rel_path = os.path.relpath(local_file, folder_path)
                s3_key = os.path.join(s3_prefix, rel_path).replace("\\", "/")
                self.upload_file(local_file, s3_key)
        print(f"✅ Folder upload completed: {folder_path} → s3://{self.bucket_name}/{s3_prefix}")

    def update_file(self, local_path: str, s3_key: str):
        try:
            if self.file_exists(s3_key):
                print(f"🔁 Updating existing: s3://{self.bucket_name}/{s3_key}")
            else:
                print(f"⬆️ Uploading new: s3://{self.bucket_name}/{s3_key}")
        except RuntimeError:
            print(f"⚠️ Could not check existence, uploading anyway: {s3_key}")
        self.upload_file(local_path, s3_key)

    # ------------------------------------------------------------------
    # Download
    # ------------------------------------------------------------------
    def download_file(self, s3_key: str, local_path: str):
        os.makedirs(os.path.dirname(local_path), exist_ok=True)
        self._safe_call(self.s3.download_file, self.bucket_name, s3_key, local_path)
        print(f"✅ Downloaded: s3://{self.bucket_name}/{s3_key} → {local_path}")

    def download(self, s3_keys, local_folder):
        """
        Download files or entire folder from S3.

        Args:
            s3_keys (str or list):
                - str: folder prefix to download all files under it
                - list: list of specific file keys
            local_folder (str): local path to save downloaded files
        """
        if isinstance(s3_keys, str):
            # Folder download
            keys_to_download = self.list_files(s3_keys)
            if not keys_to_download:
                print(f"⚠️ No files found under s3://{self.bucket_name}/{s3_keys}")
                return
        elif isinstance(s3_keys, list):
            # Specific files
            keys_to_download = s3_keys
        else:
            raise TypeError("s3_keys must be a string (folder prefix) or a list of file keys")

        for key in keys_to_download:
            rel_path = os.path.relpath(key, s3_keys) if isinstance(s3_keys, str) else os.path.basename(key)
            local_path = os.path.join(local_folder, rel_path)
            self.download_file(key, local_path)

        print(f"✅ Downloaded {len(keys_to_download)} item(s) to {local_folder}")

    # ------------------------------------------------------------------
    # Delete
    # ------------------------------------------------------------------
    def delete_file(self, s3_key: str):
        self._safe_call(self.s3.delete_object, Bucket=self.bucket_name, Key=s3_key)
        print(f"🗑️ Deleted: s3://{self.bucket_name}/{s3_key}")

    def delete(self, s3_keys):
        """
        Delete files or folders from S3.

        Args:
            s3_keys (str or list):
                - str: prefix of folder or single file key
                - list: list of specific file keys
        """
        if isinstance(s3_keys, str):
            keys_to_delete = self.list_files(s3_keys)
            if not keys_to_delete:
                print(f"⚠️ No files found under s3://{self.bucket_name}/{s3_keys}")
                return
        elif isinstance(s3_keys, list):
            keys_to_delete = s3_keys
        else:
            raise TypeError("s3_keys must be a string (folder prefix) or a list of file keys")

        for key in keys_to_delete:
            self.delete_file(key)

        print(f"🗑️ Deleted {len(keys_to_delete)} item(s) from s3://{self.bucket_name}/")

    # ------------------------------------------------------------------
    # Utility
    # ------------------------------------------------------------------
    def file_exists(self, s3_key: str) -> bool:
        try:
            self.s3.head_object(Bucket=self.bucket_name, Key=s3_key)
            return True
        except ClientError as e:
            code = e.response.get("Error", {}).get("Code")
            if code in ("404", "NotFound"):
                return False
            elif code == "403":
                print(f"⚠️ Cannot verify existence due to private bucket: {s3_key}")
                return False
            raise RuntimeError(f"Error checking file existence: {e}")

    def list_files(self, prefix: str = ""):
        resp = self._safe_call(self.s3.list_objects_v2, Bucket=self.bucket_name, Prefix=prefix)
        return [item["Key"] for item in resp.get("Contents", [])]


# ------------------------------------------------------------------
# Example usage
# ------------------------------------------------------------------
if __name__ == "__main__":
    s3_util = S3Utility(bucket_name="smart-idh")

    # Upload entire folder
    # s3_util.upload_folder("ingestion/parsed_output", "parsed_output")

    # Download entire folder
    # s3_util.download("parsed_output", "ingestion/downloads/parsed_output")

    # Download specific files
    # s3_util.download(["parsed_output/sample1.txt", "parsed_output/sample2.txt"], "ingestion/downloads/selected")

    # Delete entire folder
    # s3_util.delete("parsed_output")

    # Delete specific files
    # s3_util.delete(["parsed_output/sample1.txt", "parsed_output/sample2.txt"])
    
    print("S3Utility ready. Uncomment example code to test.")
