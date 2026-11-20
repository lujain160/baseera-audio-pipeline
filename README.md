# وحدة المعالجة الصوتية الطرفية (`/audio_pipeline`)

## المسؤولية (العضو 1)
- تحويل العينات الصوتية محلياً إلى **16 kHz mono**.
- استخراج الخصائص الصوتية: `MFCCs`, `Jitter`, `Shimmer`, `F0`, `HNR`.
- **الخصوصية:** حذف الملف الصوتي الخام فوراً بعد استخراج الخصائص (`_secure_delete_file`).
- توفير دالة موحدة `extract_features()` تُستخدم في التدريب والاستدلال الفوري وتُصدر مخرجات `JSON` قياسية مطابقة لعقد البيانات (`schema.json`).

## طريقة الاستخدام

```python
from feature_extractor import extract_features

# في وضع الاستدلال الفوري (يحذف الملف الخام تلقائياً)
json_output = extract_features("sample.wav", delete_source=True, as_json=True)

# في وضع التدريب (للحفاظ على مجموعة البيانات الأصلية أثناء القراءة)
features_dict = extract_features("dataset/sample_01.wav", delete_source=False, as_json=False)
```
