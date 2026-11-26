# مشروع بصيرة

مشروع لإنشاء نظام لتحليل مؤشرات الصوت وحفظ خط أساس صوتي للمستخدم، مع واجهة
خلفية وتطبيق Flutter وحزمة دمج توضيحية. المشروع لأغراض استكشافية ولا يصدر تشخيصًا
طبيًا ولا ينبغي استخدامه لاتخاذ قرار علاجي.

## توزيع عمل الأعضاء

| الوحدة | المسؤولية المقصودة | الحالة في المستودع |
|---|---|---|
| `audio_pipeline/` | تسجيل أو قراءة الصوت، التحويل إلى 16 kHz أحادي القناة، واستخراج الخصائص | منفذة |
| `ml_engine/` | التحقق من عقد الخصائص، خط الأساس، والتنبؤ عند توفير نموذج مدرّب | منفذة جزئيًا؛ لا يوجد نموذج مدرّب مضمّن |
| `backend_api/` | واجهة FastAPI للتحليل وخط الأساس وإنشاء تقرير PDF | منفذة |
| `mobile_flutter/` | واجهة Flutter للتسجيل أو رفع الصوت وعرض النتيجة والتقرير | غير متضمنة في نسخة المستودع الحالية |
| `integration_demo/` | مثال دمج مستقل يوضح تمرير الصوت والخصائص عبر المكونات | غير متضمنة كحزمة منفصلة؛ يوجد الربط في `integration.py` |

تكون وحدتا `audio_pipeline/` و`ml_engine/` مستقلتين قدر الإمكان، ويتوسطهما عقد
بيانات موحّد في `schema.json`. تعمل واجهة `backend_api/` على الخصائص المستخرجة
مسبقًا ولا تستقبل ملفًا صوتيًا خامًا في مسار التحليل الحالي.

## عقد البيانات الموحد (JSON Contract)

المصدر الرسمي للعقد هو [`schema.json`](schema.json). الحمولة القياسية تتطلب تحويل
الصوت إلى `16 kHz mono` وتحتوي 31 قيمة رقمية للتحليل:

- مصفوفتا MFCC بطول 13 لكل منهما: Mean وStd.
- `jitter_local`
- `shimmer_local`
- `f0_mean`
- `f0_std`
- `hnr_mean`

```json
{
  "sample_rate": 16000,
  "channels": 1,
  "duration_sec": 2.0,
  "features": {
    "mfccs_mean": [0.0, 0.0],
    "mfccs_std": [1.0, 1.0],
    "jitter_local": 0.01,
    "shimmer_local": 0.02,
    "f0_mean": 120.0,
    "f0_std": 5.0,
    "hnr_mean": 15.0
  },
  "privacy": {
    "raw_audio_deleted": true,
    "processed_locally": true
  }
}
```

مثال حمولة مختصر لأغراض توضيحية؛ في الاستخدام الفعلي يجب أن يحتوي كل من
`mfccs_mean` و`mfccs_std` على 13 عنصرًا بالضبط.

تحويل العقد إلى متجه التعلم الآلي يتم عبر
`ml_engine.feature_contract.payload_to_vector()`، ويكون الناتج بالشكل `(1, 31)`.
تتحقق الدالتان `validate_payload()` و`payload_to_vector()` من معدل العينة والقنوات
وأطوال المصفوفات والحقول المطلوبة.

لا تمرر الحمولة أو متجه الـ31 قيمة الصوت الخام إلى واجهة Backend. يُنقل فقط JSON
المشتق من الخصائص، ما يحافظ على فصل المعالجة الصوتية عن حفظ النماذج والنتائج.

## الخصوصية

المبدأ الافتراضي هو عدم تخزين الصوت الخام:

- لا تحفظ حزم المعالجة الصوتية الصوت المحول أو المسجل في التخزين الدائم افتراضيًا.
- عند التسليم المؤقت، استخدم `delete_source=True` لإخطار خط المعالجة بحذف الملف
  الخام بعد اكتمال الاستخراج؛ لا ينبغي اعتماد الحذف على التعليق اللفظي فقط.
- عند التدريب والاختبار، استخدم `delete_source=False` فقط مع بيانات مصرح باستخدامها
  وحفظها في بيئة آمنة ومشفرة.
- لا تسجل الطلبات أو الاستجابات الخاصة بحمولات الخصائص في السجلات الافتراضية.
- لا يستخدم `subject_key` أي اسم حقيقي أو بريد إلكتروني أو رقم هوية؛ استخدم معرّفًا
  مبهمًا ومتسقًا، ويمكن تخزينه في الواجهة كـ hash عند الإمكان.
- لا يخلق المشروع خط أساس دائمًا أو مخزنًا سحابيًا افتراضيًا دون إعداد صريح.

الخصوصية ليست ضمانًا آليًا: التطبيق الأمامي ونظام التشغيل والتخزين الدائم يحتاجون
سياسات حذف وصلاحيات واضحة متوافقة مع مبدأ تقليل البيانات.

## بنية المشروع

```text
.
├── audio_pipeline/          # استخراج الخصائص الصوتية
│   ├── feature_extractor.py
│   └── tests/test_pipeline.py
├── ml_engine/               # العقد وخط الأساس والتنبؤ والتدريب
│   ├── feature_contract.py
│   ├── baseline.py
│   ├── predict.py
│   ├── train.py
│   └── tests/test_contract.py
├── backend_api/             # واجهة FastAPI والتقارير والخدمات
├── integration.py           # جسر الصوت إلى متجه التعلم الآلي
├── schema.json              # عقد JSON الموحد
└── requirements.txt         # تبعيات خط الصوت والتعلم الآلي
```

## التثبيت

يُفضل استخدام بيئة افتراضية لكل تشغيل مستقل:

```bash
cd baseera-audio-pipeline
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

لحزمة Backend منفصلة، استخدم متطلبات Backend داخل البيئة نفسها أو بيئة خاصة بها:

```bash
python -m pip install -r backend_api/backend_api/requirements.txt
```

بيئة Python على Ubuntu قد ترفض التثبيت النظامي بسبب PEP 668؛ البيئة الافتراضية هي
الطريقة الموصى بها ولا تحتاج تعديلًا عامًا لحزم النظام.

## التشغيل المستقل

كل مكوّن له مدخله والتشغيل الأساسي الخاص به. لا يحتاج تشغيل اختبارات ML وجودة صوتية
لتشغيل FastAPI في الخلفية.

### 1) استخراج الخصائص الصوتية

```bash
python - <<'PY'
from audio_pipeline.feature_extractor import extract_features

payload = extract_features(
    "sample.wav",
    delete_source=False,
    as_json=False,
)
print(payload)
PY
```

للخصوصية المؤقتة، استخدم `delete_source=True`. عند الحذف سيطلب `extract_features`
كتابة فوق الملف أولاً ثم حذفه بعد اكتمال المعالجة، وفق تنفيذ الوحدة.

المخرجات JSON:

```bash
python - <<'PY'
from audio_pipeline.feature_extractor import extract_features

print(extract_features("sample.wav", delete_source=False, as_json=True))
PY
```

### 2) الربط بالـML Engine

```bash
python - <<'PY'
from integration import extract_for_ml, save_payload

payload, vector = extract_for_ml("sample.wav", delete_source=False)
print(payload)
print(vector.shape)  # (1, 31)

save_payload("sample.wav", "outputs/payload.json", delete_source=False)
PY
```

لعينة مؤقتة تُحذف بعد الاستخراج، استخدم `delete_source=True`.

### 3) خط الأساس

```bash
# إنشاء خط أساس من مصفوفة JSON لحمولات الخصائص
python ml_engine/baseline.py create --input payloads.json --output baseline.json

# مقارنة حمولة واحدة بخط الأساس المحفوظ
python ml_engine/baseline.py compare --input sample_payload.json --baseline baseline.json
```

يحتاج الأمران إلى JSON حقيقي وفق العقد ولا يسمحان باستخدام الصوت الخام داخل ML Engine.

### 4) التنبؤ

```bash
python ml_engine/predict.py --input sample_payload.json --model models/model.joblib
```

لا يتوفر نموذج مدرّب مسبقًا في المستودع. لا تستخدم مخرجات تنبؤية غياب النموذج كقرار
سريري، وينبغي رفض التنبؤ إذا لم يكن النموذج والإصدار وبياناته موثقة.

### 5) Backend API

من مجلد المشروع:

```bash
cd backend_api
python -m uvicorn backend_api.main:app --reload --host 0.0.0.0 --port 8000
```

التوثيق التفاعلي: <http://127.0.0.1:8000/docs>

المسارات الأساسية:

- `GET /health`
- `POST /analyze-features`
- `POST /baseline`
- `GET /baseline/{subject_key}`
- `POST /report/pdf`

افتراضيًا لا يكون نموذج التحليل أو قاعدة المعرفة مهيأين. بديل توضيحي محلي للاختبار
فقط:

```bash
ENABLE_DEMO_ANALYZER=true python -m uvicorn backend_api.main:app --port 8000
```

عند غياب نموذج التحليل، يجب أن يعيد مسار التحليل `503` ولا يُختلق تشخيص أو نتيجة.
التفاصيل الكاملة للبيئة والمسارات والتشغيل في
[`backend_api/backend_api/README.md`](backend_api/backend_api/README.md).

### 6) تطبيق Flutter وحزمة Integration Demo

غير متضمنتين في نسخة المستودع الحالية. عند إضافتهما، يلزم تشغيلهما بصورة مستقلة
وتوثيق أوامر تهيئة خاصة بكل منهما دون إدخال تبعيات أو اتصال مطلوب تلقائيًا.

التدفق المقترح للتطبيق/التجربة:

```text
صوت التطبيق
  -> audio_pipeline.extract_features
  -> payload JSON وفق schema.json
  -> ml_engine.payload_to_vector / backend_api
  -> النتيجة غير التشخيصية
  -> عرض Flutter أو تقرير PDF
```

لا يرسل تطبيق Flutter الملف الصوتي الخام إلى Backend؛ ينشئ التطبيق الخصائص محليًا أو
يرسلها إلى Backend بعد اكتمال المعالجة وفق عقد الخصائص.

## الاختبارات

من جذر المشروع:

```bash
python -m pytest ml_engine/tests -q
python -m pytest audio_pipeline/tests -q
```

اختبار صوت مستقل غير موجّه لـpytest:

```bash
python audio_pipeline/tests/test_pipeline.py
```

للتحقق السريع من تركيب جميع ملفات Python:

```bash
python -m compileall -q .
```

للتحقق من تعارضات الحزم داخل البيئة الافتراضية:

```bash
python -m pip check
```

حالة الاختبارات المعروفة عند التحقق المحلي:

- 3 اختبارات عقد/تحقق ML نجحت.
- اختبار الصوت المستقل نجح وأنتج قياسات صحيحة.
- تطبيق FastAPI استورد بنجاح وأنشأ مخطط OpenAPI بخمس مسارات.
- لا توجد تعارضات تبعيات في البيئة الافتراضية.

## حدود التدريب والتنبيه

- يلزم توفير بيانات حقيقية ومصرح بها وموسومة للفئات المطلوبة قبل تدريب نموذج.
- لا يوجد في التسليم الحالي بيانات مصنفة أو نموذج مدرب أو قاعدة معرفة سريرية.
- لا تُعد مؤشرات MFCC أو Jitter أو Shimmer أو F0 أو HNR تشخيصًا منفردًا.
- كل نتيجة تجريبية يجب أن تحمل بيانًا بأنها غير تشخيصية وأنها لا تحل محل تقييم مختص.
