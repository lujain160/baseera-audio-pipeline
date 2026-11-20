"""
وحدة المعالجة الصوتية الطرفية (/audio_pipeline)
العضو 1: استخراج الخصائص الصوتية محلياً وحذف الملف الخام فوراً لضمان الخصوصية.
"""

from .feature_extractor import extract_features

__all__ = ["extract_features"]
