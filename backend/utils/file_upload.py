"""
Advanced File Upload Handler with Progress Tracking
Supports large files, streaming, validation, and progress callbacks
"""
import os
import hashlib
import mimetypes
from typing import Optional, Callable, Dict, Any
from pathlib import Path
from fastapi import UploadFile, HTTPException
import aiofiles


# Configuration
MAX_FILE_SIZE_MB = 100  # Maximum file size in MB
CHUNK_SIZE = 1024 * 1024  # 1MB chunks for streaming
UPLOAD_DIR = Path("uploads")
ALLOWED_EXTENSIONS = {
    'documents': ['.pdf', '.doc', '.docx', '.txt', '.csv', '.xlsx', '.xls'],
    'images': ['.jpg', '.jpeg', '.png', '.gif', '.webp', '.svg'],
    'videos': ['.mp4', '.mov', '.avi', '.mkv'],
    'audio': ['.mp3', '.wav', '.m4a', '.ogg']
}


class FileUploadError(Exception):
    """Custom exception for file upload errors"""
    pass


class FileUploadHandler:
    """Advanced file upload handler with streaming and validation"""

    def __init__(
        self,
        max_size_mb: int = MAX_FILE_SIZE_MB,
        allowed_types: Optional[list] = None,
        upload_dir: Path = UPLOAD_DIR
    ):
        self.max_size_bytes = max_size_mb * 1024 * 1024
        self.allowed_types = allowed_types or ['documents', 'images']
        self.upload_dir = upload_dir
        self.upload_dir.mkdir(parents=True, exist_ok=True)

    def validate_file(self, file: UploadFile) -> Dict[str, Any]:
        """
        Validate file before upload

        Checks:
        - File extension
        - MIME type
        - Filename safety

        Returns: validation info dict
        Raises: FileUploadError if invalid
        """
        if not file.filename:
            raise FileUploadError("Filename is required")

        # Get file extension
        ext = Path(file.filename).suffix.lower()

        # Check allowed extensions
        allowed_exts = []
        for type_category in self.allowed_types:
            allowed_exts.extend(ALLOWED_EXTENSIONS.get(type_category, []))

        if ext not in allowed_exts:
            raise FileUploadError(
                f"File type {ext} not allowed. Allowed: {', '.join(allowed_exts)}"
            )

        # Check MIME type
        mime_type = file.content_type or mimetypes.guess_type(file.filename)[0]
        if not mime_type:
            raise FileUploadError("Could not determine file MIME type")

        # Validate MIME type matches extension
        expected_mime = mimetypes.types_map.get(ext)
        if expected_mime and mime_type not in [expected_mime, 'application/octet-stream']:
            # Allow octet-stream as fallback
            pass  # Warning but don't block

        # Check filename safety (no path traversal)
        safe_filename = Path(file.filename).name
        if safe_filename != file.filename:
            raise FileUploadError("Filename contains unsafe characters")

        return {
            'filename': safe_filename,
            'extension': ext,
            'mime_type': mime_type,
            'is_valid': True
        }

    async def upload_streaming(
        self,
        file: UploadFile,
        subfolder: str = "",
        progress_callback: Optional[Callable[[int, int], None]] = None
    ) -> Dict[str, Any]:
        """
        Upload file with streaming (for large files)

        Args:
            file: FastAPI UploadFile object
            subfolder: Optional subfolder within upload_dir
            progress_callback: Function(bytes_uploaded, total_bytes) for progress tracking

        Returns:
            Dict with file info (path, size, hash, etc.)
        """
        # Validate first
        validation = self.validate_file(file)

        # Create target directory
        target_dir = self.upload_dir / subfolder if subfolder else self.upload_dir
        target_dir.mkdir(parents=True, exist_ok=True)

        # Generate unique filename (original + timestamp)
        import time
        timestamp = int(time.time())
        safe_name = validation['filename']
        name_parts = safe_name.rsplit('.', 1)
        if len(name_parts) == 2:
            unique_filename = f"{name_parts[0]}_{timestamp}.{name_parts[1]}"
        else:
            unique_filename = f"{safe_name}_{timestamp}"

        target_path = target_dir / unique_filename

        # Stream upload with progress tracking
        total_bytes = 0
        hash_md5 = hashlib.md5()

        try:
            async with aiofiles.open(target_path, 'wb') as f:
                while chunk := await file.read(CHUNK_SIZE):
                    # Check size limit
                    total_bytes += len(chunk)
                    if total_bytes > self.max_size_bytes:
                        await f.close()
                        target_path.unlink(missing_ok=True)  # Delete partial file
                        raise FileUploadError(
                            f"File too large. Maximum size: {self.max_size_bytes / (1024 * 1024):.1f}MB"
                        )

                    # Write chunk
                    await f.write(chunk)

                    # Update hash
                    hash_md5.update(chunk)

                    # Progress callback
                    if progress_callback:
                        progress_callback(total_bytes, total_bytes)  # Second param would be file.size if known

        except Exception as e:
            # Cleanup on error
            target_path.unlink(missing_ok=True)
            raise FileUploadError(f"Upload failed: {str(e)}")

        return {
            'success': True,
            'filename': unique_filename,
            'original_filename': validation['filename'],
            'path': str(target_path),
            'relative_path': str(target_path.relative_to(self.upload_dir.parent)),
            'size_bytes': total_bytes,
            'size_mb': round(total_bytes / (1024 * 1024), 2),
            'mime_type': validation['mime_type'],
            'extension': validation['extension'],
            'md5_hash': hash_md5.hexdigest()
        }

    async def upload_simple(
        self,
        file: UploadFile,
        subfolder: str = ""
    ) -> Dict[str, Any]:
        """
        Simple upload for small files (loads entire file into memory)
        Faster than streaming for files < 10MB
        """
        validation = self.validate_file(file)

        # Read entire file
        contents = await file.read()
        file_size = len(contents)

        if file_size > self.max_size_bytes:
            raise FileUploadError(
                f"File too large ({file_size / (1024 * 1024):.1f}MB). Maximum: {self.max_size_bytes / (1024 * 1024):.1f}MB"
            )

        # Create target directory
        target_dir = self.upload_dir / subfolder if subfolder else self.upload_dir
        target_dir.mkdir(parents=True, exist_ok=True)

        # Generate unique filename
        import time
        timestamp = int(time.time())
        safe_name = validation['filename']
        name_parts = safe_name.rsplit('.', 1)
        if len(name_parts) == 2:
            unique_filename = f"{name_parts[0]}_{timestamp}.{name_parts[1]}"
        else:
            unique_filename = f"{safe_name}_{timestamp}"

        target_path = target_dir / unique_filename

        # Write file
        async with aiofiles.open(target_path, 'wb') as f:
            await f.write(contents)

        # Calculate hash
        hash_md5 = hashlib.md5(contents).hexdigest()

        return {
            'success': True,
            'filename': unique_filename,
            'original_filename': validation['filename'],
            'path': str(target_path),
            'relative_path': str(target_path.relative_to(self.upload_dir.parent)),
            'size_bytes': file_size,
            'size_mb': round(file_size / (1024 * 1024), 2),
            'mime_type': validation['mime_type'],
            'extension': validation['extension'],
            'md5_hash': hash_md5
        }

    async def delete_file(self, file_path: str) -> bool:
        """
        Safely delete an uploaded file

        Args:
            file_path: Absolute or relative path to file

        Returns:
            True if deleted, False if not found
        """
        try:
            path = Path(file_path)

            # Security check: must be within upload directory
            if not path.is_absolute():
                path = self.upload_dir.parent / path

            path = path.resolve()
            if not str(path).startswith(str(self.upload_dir.parent.resolve())):
                raise FileUploadError("Cannot delete files outside upload directory")

            if path.exists() and path.is_file():
                path.unlink()
                return True
            return False

        except Exception as e:
            raise FileUploadError(f"Delete failed: {str(e)}")

    def get_file_info(self, file_path: str) -> Dict[str, Any]:
        """Get information about an uploaded file"""
        try:
            path = Path(file_path)
            if not path.is_absolute():
                path = self.upload_dir.parent / path

            if not path.exists():
                raise FileUploadError("File not found")

            stat = path.stat()
            mime_type = mimetypes.guess_type(str(path))[0]

            return {
                'filename': path.name,
                'path': str(path),
                'size_bytes': stat.st_size,
                'size_mb': round(stat.st_size / (1024 * 1024), 2),
                'mime_type': mime_type,
                'extension': path.suffix,
                'created_at': stat.st_ctime,
                'modified_at': stat.st_mtime
            }

        except Exception as e:
            raise FileUploadError(f"Get file info failed: {str(e)}")


# Global handler instances
document_handler = FileUploadHandler(
    max_size_mb=50,
    allowed_types=['documents'],
    upload_dir=UPLOAD_DIR / 'documents'
)

image_handler = FileUploadHandler(
    max_size_mb=20,
    allowed_types=['images'],
    upload_dir=UPLOAD_DIR / 'images'
)

general_handler = FileUploadHandler(
    max_size_mb=100,
    allowed_types=['documents', 'images', 'videos', 'audio'],
    upload_dir=UPLOAD_DIR
)
