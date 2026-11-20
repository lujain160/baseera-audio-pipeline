import os
import json
import tempfile
from pathlib import Path
from typing import Union, Dict, Any

import numpy as np
import librosa
import soundfile as sf
import parselmouth


TARGET_SR = 16000
N_MFCC = 13


def _secure_delete_file(file_path: Union[str, Path]) -> bool:
    """حذف الملف الصوتي الخام محلياً فور انتهاء المعالجة لضمان الخصوصية."""
    try:
        path_obj = Path(file_path)
        if path_obj.exists() and path_obj.is_file():
            # الكتابة فوق الملف بأصفار قبل الحذف لتعزيز الخصوصية
            size = path_obj.stat().st_size
            with open(path_obj, "wb") as f:
                f.write(b"\x00" * size)
                f.flush()
                os.fsync(f.fileno())
            path_obj.unlink()
        return True
    except Exception:
        return False


def _compute_praat_acoustics(audio_16k: np.ndarray, sr: int = TARGET_SR) -> Dict[str, float]:
    """استخراج Jitter, Shimmer, F0, HNR بدقة عالية عبر محرك Praat."""
    snd = parselmouth.Sound(audio_16k, sampling_frequency=float(sr))

    # استخراج التردد الأساسي F0
    pitch = snd.to_pitch(time_step=0.01, pitch_floor=75.0, pitch_ceiling=500.0)
    f0_values = pitch.selected_array["frequency"]
    voiced_f0 = f0_values[f0_values > 0]
    f0_mean = float(np.mean(voiced_f0)) if len(voiced_f0) > 0 else 0.0
    f0_std = float(np.std(voiced_f0)) if len(voiced_f0) > 0 else 0.0

    # استخراج Jitter و Shimmer عبر PointProcess
    point_process = parselmouth.praat.call(snd, "To PointProcess (periodic, cc)", 75.0, 500.0)
    try:
        jitter_local = float(
            parselmouth.praat.call(point_process, "Get jitter (local)", 0.0, 0.0, 0.0001, 0.02, 1.3)
        )
    except Exception:
        jitter_local = 0.0

    try:
        shimmer_local = float(
            parselmouth.praat.call(
                [snd, point_process], "Get shimmer (local)", 0.0, 0.0, 0.0001, 0.02, 1.3, 1.6
            )
        )
    except Exception:
        shimmer_local = 0.0

    # استخراج نسبة التوافقيات إلى الضوضاء HNR
    try:
        harmonicity = snd.to_harmonicity(time_step=0.01, minimum_pitch=75.0)
        hnr_vals = harmonicity.values[harmonicity.values != -200.0]
        hnr_mean = float(np.mean(hnr_vals)) if len(hnr_vals) > 0 else 0.0
    except Exception:
        hnr_mean = 0.0

    # تنظيف أي قيم NaN أو Inf
    def _clean(val: float) -> float:
        return 0.0 if (np.isnan(val) or np.isinf(val)) else round(val, 6)

    return {
        "jitter_local": _clean(jitter_local),
        "shimmer_local": _clean(shimmer_local),
        "f0_mean": _clean(f0_mean),
        "f0_std": _clean(f0_std),
        "hnr_mean": _clean(hnr_mean),
    }


def extract_features(
    audio_source: Union[str, Path, bytes],
    delete_source: bool = True,
    as_json: bool = True,
) -> Union[str, Dict[str, Any]]:
    """
    دالة مستقلة وموحدة تُستخدم في كلٍّ من التدريب والاستدلال الفوري.
    1. تحوّل الصوت محلياً إلى 16 kHz mono.
    2. تستخرج MFCCs, Jitter, Shimmer, F0, HNR.
    3. تحذف الملف الصوتي الخام فوراً لضمان الخصوصية.
    4. تُعيد الخصائص بصيغة JSON قياسية.
    """
    temp_file_path = None
    source_to_delete = None

    try:
        if isinstance(audio_source, bytes):
            tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".wav")
            tmp.write(audio_source)
            tmp.close()
            temp_file_path = tmp.name
            load_path = temp_file_path
        else:
            load_path = str(audio_source)
            if delete_source:
                source_to_delete = load_path

        # التحميل والتحويل إلى 16 kHz mono
        y, _ = librosa.load(load_path, sr=TARGET_SR, mono=True)
        duration_sec = round(float(len(y) / TARGET_SR), 4)

        if len(y) == 0:
            raise ValueError("الملف الصوتي فارغ أو غير صالح.")

        # استخراج MFCCs
        mfccs = librosa.feature.mfcc(y=y, sr=TARGET_SR, n_mfcc=N_MFCC)
        mfccs_mean = [round(float(x), 6) for x in np.mean(mfccs, axis=1)]
        mfccs_std = [round(float(x), 6) for x in np.std(mfccs, axis=1)]

        # استخراج المؤشرات الصوتية الدقيقة (Jitter, Shimmer, F0, HNR)
        acoustics = _compute_praat_acoustics(y, sr=TARGET_SR)

    finally:
        # حذف الملف المؤقت والملف الخام فوراً بعد الاستخراج لضمان الخصوصية
        deleted_temp = _secure_delete_file(temp_file_path) if temp_file_path else True
        deleted_orig = _secure_delete_file(source_to_delete) if source_to_delete else False
        raw_deleted = deleted_temp and (deleted_orig if source_to_delete else True)

    payload: Dict[str, Any] = {
        "sample_rate": TARGET_SR,
        "channels": 1,
        "duration_sec": duration_sec,
        "features": {
            "mfccs_mean": mfccs_mean,
            "mfccs_std": mfccs_std,
            **acoustics,
        },
        "privacy": {
            "raw_audio_deleted": raw_deleted,
            "processed_locally": True,
        },
    }

    return json.dumps(payload, ensure_ascii=False, indent=2) if as_json else payload
