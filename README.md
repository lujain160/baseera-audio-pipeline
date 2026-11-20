# مشروع بصيرة – دمج العضو 1 والعضو 2

يجمع هذا المشروع وحدة المعالجة الصوتية الطرفية `audio_pipeline/` (العضو 1) مع وحدة نماذج التحليل وخط الأساس `ml_engine/` (العضو 2) وطبقة الربط `integration.py`[cite: 6, 10, 16].

## مسؤوليات الوحدة الصوتية (العضو 1)
- تحويل العينات الصوتية محلياً إلى **16 kHz mono**[cite: 6, 7].
- استخراج الخصائص الصوتية: `MFCCs` (13 mean و13 std)، بالإضافة إلى `Jitter` (`jitter_local`)، `Shimmer` (`shimmer_local`)، `F0` (`f0_mean`, `f0_std`)، و`HNR` (`hnr_mean`)[cite: 6, 8].
- **الخصوصية:** حذف الملف الصوتي الخام محلياً عند الطلب (`delete_source=True`) عبر الكتابة فوقه ثم حذفه (`_secure_delete_file`)[cite: 7, 8].
- إنتاج مخرجات قياسية مطابقة لعقد البيانات (`schema.json`)[cite: 7, 13].

## مسؤوليات وحدة التحليل وخط الأساس (العضو 2)
- التحقق من صحة الحمولة الصوتية وتحويلها إلى متجه من **31 قيمة** عبر `ml_engine/feature_contract.py` (`payload_to_vector`)[cite: 6, 15].
- إنشاء خط أساس إحصائي للمستخدم ومقارنة عينات جديدة به عبر `ml_engine/baseline.py` (`create_baseline` و`compare_to_baseline`)[cite: 14].
- تنفيذ التنبؤ وحساب الثقة ونسبة المخاطرة (عند توفر فئة `normal`) عبر `ml_engine/predict.py` (`predict_payload`)[cite: 17].

## مسار الربط والتكامل
1. `extract_features()` تحوّل الصوت محلياً إلى `16 kHz mono` وتستخرج 26 قيمة MFCC (13 mean + 13 std) و5 مؤشرات صوتية (`jitter_local`, `shimmer_local`, `f0_mean`, `f0_std`, `hnr_mean`)[cite: 6, 8].
2. `integration.extract_for_ml()` تستدعي `extract_features(..., as_json=False)` ثم تمرر الناتج إلى `ml_engine.feature_contract.payload_to_vector()` لإنتاج مصفوفة بشكل `(1, 31)`[cite: 6, 10, 15].
3. تُستخدم المخرجات مع `baseline.py` للمقارنة الإحصائية أو مع `predict.py` للتنبؤ عند توفر نموذج مدرب[cite: 6, 14, 17].

## طريقة الاستخدام

### 1) استخراج الخصائص مباشرة
```python
from audio_pipeline.feature_extractor import extract_features

# في الاستدلال المؤقت (يحذف الملف الخام إذا تم تمرير delete_source=True)
json_output = extract_features("sample.wav", delete_source=True, as_json=True)

# في التدريب أو القراءة الآمنة (يحافظ على الملف الأصلي)
features_dict = extract_features("dataset/sample_01.wav", delete_source=False, as_json=False)
```[cite: 7, 8]

### 2) الربط مع وحدة التعلم الآلي (متجه 31 قيمة)
```python
from integration import extract_for_ml, save_payload

payload, vector = extract_for_ml("sample.wav", delete_source=False)
print(vector.shape)  # (1, 31)

# اختياري: حفظ الحمولة في ملف JSON
save_payload("sample.wav", "outputs/payload.json", delete_source=False)
```[cite: 6, 10, 15]

### 3) خط الأساس والتنبؤ من سطر الأوامر
```bash
# إنشاء خط أساس من مصفوفة JSON لحمولات الخصائص
python ml_engine/baseline.py create --input payloads.json --output baseline.json

# مقارنة عينة بخط الأساس
python ml_engine/baseline.py compare --input sample_payload.json --baseline baseline.json

# التنبؤ باستخدام نموذج محفوظ
python ml_engine/predict.py --input sample_payload.json --model models/model.joblib
```[cite: 14, 17]

## التثبيت
```bash
pip install -r requirements.txt
```[cite: 6, 12]

## الاختبارات
من جذر المشروع:
```bash
python -m pytest ml_engine/tests -q
python -m pytest audio_pipeline/tests -q
```[cite: 6]

## متطلبات ما قبل التدريب والتنبيهات
- يلزم توفير بيانات حقيقية ومصرح باستخدامها تتوافق مع الخصائص الـ31 والفئات المطلوبة للتدريب؛ لا يتضمن هذا التسليم بيانات مصنفة أو نموذجاً مدرباً مسبقاً[cite: 6].
- **تنبيه:** المخرجات والنماذج الأولية لأغراض استكشافية/تجريبية وليست تشخيصاً طبياً ولا تُستخدم لاتخاذ قرار علاجي[cite: 6, 14, 17].