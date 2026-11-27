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
| `mobile_flutter/` | واجهة Flutter ثنائية اللغة للتسجيل المحلي، اختيار السياق، عرض النتيجة ومشاركة PDF | واجهة العرض موجودة مع تبديل الوضعين ولوحة ألوان؛ استخراج الخصائص على الجهاز غير موصول، ووضع العرض يستخدم خصائص اصطناعية معلنة |
| `integration_demo/` | مثال دمج واختبارات من البداية للنهاية ببيانات اصطناعية غير سريرية | منفذة؛ لا تنشئ صوتًا ولا تستخدم نموذجًا حقيقيًا |

تكون وحدتا `audio_pipeline/` و`ml_engine/` مستقلتين قدر الإمكان، ويتوسطهما عقد
بيانات موحّد في `schema.json`. يحوّل `integration.py` حمولة الاستخراج إلى مخطط
`backend_api/` مع تحويل وحدتي Jitter وShimmer من النسبة إلى المئة. تعمل واجهة
`backend_api/` على الخصائص المستخرجة مسبقًا ولا تستقبل ملفًا صوتيًا خامًا.

تطبيق Flutter يسجل في مجلد مؤقت محلي فقط. لا توجد حاليًا خوارزمية DSP مكتملة في
Dart؛ لذلك يبقى التحليل الإنتاجي معطلًا في التطبيق. وضع العرض يتخلص من التسجيل ثم
يرسل خصائص اصطناعية ثابتة إلى المحلل التوضيحي، وتظهر المحاكاة بوضوح في الواجهة.
المعرّف الوحيد في وضع العرض هو `demo_user_01` غير الشخصي؛ لا يُقبل اسم أو بريد أو
رقم هوية، ولا يُمرر المعرّف إلى النموذج الخارجي.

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
المشتق من الخصائص. يقبل Backend أيضًا `context_tag` اختياريًا بالقيم `normal` أو
`after_exercise` أو `temporary_cold`. يقبل `user_id` فقط كمعرّف مبهم اختياري.
الحقل `audio_deleted_locally` إقرار من العميل وليس تحققًا من الخادم؛ كلا الحقلين
لا يُمرران إلى خدمة النموذج الخارجية.

واجهة Backend لها مخطط طلب مستقل (مثل `f0_mean_hz` و`jitter_local_pct`) موثق في
OpenAPI؛ يحول `integration.py` عقد `schema.json` إليه. لا يُرسل الصوت الخام ولا
يُحفظ في Backend أو قاعدة البيانات.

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
├── backend_api/
│   ├── README.md
│   ├── requirements.txt
│   ├── .env.example
│   └── backend_api/         # واجهة FastAPI والتقارير والخدمات
├── mobile_flutter/
│   ├── lib/
│   │   ├── models/
│   │   ├── screens/
│   │   └── services/
│   ├── android/
│   ├── ios/
│   └── test/
├── integration_demo/
│   ├── samples/
│   ├── tests/
│   └── run_demo.py
├── integration.py           # محولات عقد الصوت وML وBackend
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
python -m pip install -r backend_api/requirements.txt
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
    delete_source=True,
    as_json=False,
)
print(payload)
PY
```

الحذف مفعّل افتراضيًا في جسر التكامل. تحاول الوحدة الكتابة فوق الملف ثم حذفه،
لكن أنظمة الملفات الحديثة ووسائط SSD لا تضمن المسح الآمن الفيزيائي. احتفظ بنسخ
التدريب فقط عند الضرورة وببيانات مصرح بها وفي بيئة آمنة.

المخرجات JSON:

```bash
python - <<'PY'
from audio_pipeline.feature_extractor import extract_features

print(extract_features("sample.wav", delete_source=True, as_json=True))
PY
```

### 2) الربط بالـML Engine

```bash
python - <<'PY'
from integration import extract_for_ml, save_payload

payload, vector = extract_for_ml("sample.wav")
print(payload)
print(vector.shape)  # (1, 31)

save_payload("sample.wav", "outputs/payload.json")
PY
```

لبيانات التدريب المصرح بها التي يجب الاحتفاظ بها، مرّر `delete_source=False`
صراحةً؛ لن يكمل الجسر التحويل إذا فشل حذف ملف صوت مطلوب حذفه.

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
[`backend_api/README.md`](backend_api/README.md).

### 6) تطبيق Flutter

ابدأ Backend بوضع العرض في نافذة طرفية أولى:

```bash
cd backend_api
ENABLE_DEMO_ANALYZER=true python -m uvicorn backend_api.main:app --host 0.0.0.0 --port 8000
```

ثم شغّل التطبيق على Android Emulator في نافذة ثانية:

```bash
cd mobile_flutter
flutter pub get
flutter test
flutter run --dart-define=DEMO_MODE=true
```

العنوان الافتراضي `http://10.0.2.2:8000` خاص بمحاكي Android. لمُحاكي iOS استخدم
`--dart-define=API_BASE_URL=http://127.0.0.1:8000`، وللهاتف الفعلي استخدم عنوان
IP المحلي للحاسوب. في وضع العرض يسجل التطبيق عينة محلية لعشر ثوانٍ، يحذف ملفها
قبل الاتصال، ثم يرسل خصائص اصطناعية لا تمثل التسجيل.

في التشغيل العادي لا يفعّل التطبيق التسجيل/التحليل بعد، إذ يلزم تنفيذ واختبار
مستخرج خصائص صوتية محلي لدارت أولًا؛ لن يرفع التطبيق ملف الصوت إلى Backend.
الواجهة ثنائية اللغة، وتتيح اختيار سياق العينة وعرض النتيجة ومشاركة PDF، مع بيان
واضح عندما تكون النتيجة محاكاة.

تتضمن الواجهة زرًا للتبديل بين الوضعين النهاري والليلي، ولوحة لاختيار لون الواجهة
من عشرة ألوان جاهزة. يطبّق اللون المختار على الثيمين طوال جلسة التطبيق، ويعود
اللون الافتراضي عند إعادة تشغيله. يظهر ظل على زر التسجيل الطويل عند تمرير الفأرة
فوقه على الأجهزة التي تدعم التحويم. بعد التسجيل تظهر بطاقة حالة توضح أن الصوت
مؤقت ويُحذف تلقائيًا بعد استخراج الخصائص؛ البطاقة شرح مؤقت فقط، وتبقى حتى يحذفها
المستخدم أو يغلق التطبيق، ولا تحفظ ملف الصوت.

### 7) تجربة التكامل والاختبارات من البداية للنهاية

من جذر المشروع ومع تثبيت متطلبات Backend:

```bash
PYTHONPATH=backend_api python -m integration_demo.run_demo
PYTHONPATH=backend_api python -m pytest integration_demo/tests -q
```

يستعمل العرض بيانات خصائص اصطناعية معلنة، ويفعّل المحلل التوضيحي داخل العملية،
ثم يختبر التحليل وإنشاء PDF. لا يتطلب تسجيل صوت أو نموذجًا مدربًا، ولا يحفظ
التقرير الناتج.

التدفق الفعلي للتطبيق/التجربة:

```text
صوت التطبيق
  -> audio_pipeline.extract_features
  -> payload JSON وفق schema.json
  -> integration.payload_to_backend_features
  -> backend_api
  -> النتيجة غير التشخيصية
  -> عرض Flutter أو تقرير PDF
```

لا يرسل تطبيق Flutter الملف الصوتي الخام إلى Backend. يلزم توصيل مستخرج محلي قبل
تفعيل التحليل الحقيقي؛ أما وضع العرض فيستخدم بيانات اصطناعية فقط.

## الاختبارات

من جذر المشروع:

```bash
python -m pytest ml_engine/tests -q
python -m pytest audio_pipeline/tests -q
PYTHONPATH=backend_api python -m pytest integration_demo/tests -q
```

من مجلد `mobile_flutter/` شغّل `flutter test` و`flutter analyze`.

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
- اختبارات Flutter تغطي عقد الطلب، أخطاء API، تبديل الثيم ولوحة الألوان وبطاقة حالة التسجيل.
- اختبارات `integration_demo/` تغطي تحويل الوحدات، سياق التسجيل، التحليل وPDF.
- اختبار الصوت المستقل نجح وأنتج قياسات صحيحة.
- تطبيق FastAPI استورد بنجاح وأنشأ مخطط OpenAPI بخمس مسارات.
- لا توجد تعارضات تبعيات في البيئة الافتراضية.

## حدود التدريب والتنبيه

- يلزم توفير بيانات حقيقية ومصرح بها وموسومة للفئات المطلوبة قبل تدريب نموذج.
- لا يوجد في التسليم الحالي بيانات مصنفة أو نموذج مدرب أو قاعدة معرفة سريرية.
- لا تصنّف هذه النسخة الأمراض إلى فئات تنفسية/عصبية/قلبية؛ يلزم نموذج وبيانات
  موثقة ومراجعة مختصين، ولا يجوز استبدال ذلك بعينة اصطناعية.
- لا تُعد مؤشرات MFCC أو Jitter أو Shimmer أو F0 أو HNR تشخيصًا منفردًا.
- كل نتيجة تجريبية يجب أن تحمل بيانًا بأنها غير تشخيصية وأنها لا تحل محل تقييم مختص.
