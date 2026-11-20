import tempfile
import json
import sys
import numpy as np
import soundfile as sf
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from audio_pipeline.feature_extractor import extract_features


def run_test():
    # توليد عينة صوتية تجريبية (نغمة 180Hz لمدة ثانيتين)
    sr = 44100  # معدل مختلف لاختبار التحويل التلقائي إلى 16kHz
    t = np.linspace(0, 2.0, int(sr * 2.0), endpoint=False)
    stereo_audio = np.vstack([0.5 * np.sin(2 * np.pi * 180 * t), 0.5 * np.sin(2 * np.pi * 180 * t)]).T

    with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp:
        test_wav = Path(tmp.name)
    sf.write(test_wav, stereo_audio, sr)

    assert test_wav.exists(), "فشل إنشاء ملف الاختبار"

    # تشغيل الدالة الموحدة مع تفعيل الحذف الفوري
    result_json = extract_features(test_wav, delete_source=True, as_json=True)
    result = json.loads(result_json)

    assert not test_wav.exists(), "تحذير خصوصية: لم يتم حذف الملف الصوتي الخام!"
    assert result["sample_rate"] == 16000
    assert result["channels"] == 1
    assert len(result["features"]["mfccs_mean"]) == 13
    assert result["privacy"]["raw_audio_deleted"] is True

    print("تم اجتياز جميع اختبارات /audio_pipeline بنجاح:")
    print(result_json)


if __name__ == "__main__":
    run_test()
