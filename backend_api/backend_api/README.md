# backend_api — واجهة خلفية تحليل الخصائص الصوتية وتفسيرها

خدمة FastAPI تستقبل **خصائص صوتية مستخرجة مسبقًا** (وليس ملفًا صوتيًا خامًا)،
تستدعي نموذج التحليل، ثم تمرّر نتيجته إلى محرك تفسير قائم على الاسترجاع المعزز
بالتوليد (RAG) لصياغة تنبيه صحي عربي مبسّط ومطمئن. الخدمة **لا تصدر تشخيصًا
طبيًا** ولا تُعد بديلًا عن تقييم مختص، وكل استجابة تحمل ذلك صراحةً.

---

## 1) البنية

```
backend_api/
├── main.py                     # إنشاء التطبيق، وصف OpenAPI، تجميع الراوترات
├── config.py                   # الإعدادات من متغيرات البيئة (Settings.from_env)
├── errors.py                   # استثناءات النطاق + معالجات أخطاء موحّدة
├── logging_utils.py            # معرّف الطلب، تسجيل بلا محتوى، إخفاء المعرّفات
├── api/
│   ├── deps.py                 # حاوية التبعيات (AppContainer) وحقنها
│   ├── routes_analyze.py       # POST /analyze-features
│   ├── routes_baseline.py      # POST /baseline  (+ GET /baseline/{subject_key})
│   ├── routes_report.py        # POST /report/pdf
│   └── routes_health.py        # GET /health  (حالة التكاملات)
├── schemas/                    # نماذج Pydantic للطلبات والاستجابات
│   ├── features.py             # VocalFeatures + RecordingQuality + تحقق الاتساق
│   ├── analysis.py             # نتيجة التحليل والتفسير والتنبيهات
│   ├── baseline.py             # خط الأساس
│   ├── report.py               # طلب التقرير
│   └── common.py               # الأخطاء، التنبيهات، إخلاء المسؤولية
├── services/                   # منطق النطاق (قابل للاستبدال)
│   ├── analyzer.py             # تكامل نموذج التحليل (واجهة + تنفيذات)
│   ├── retriever.py            # طبقة الاسترجاع (R)
│   ├── interpretation.py       # محرك التفسير (RAG + صياغة عربية)
│   ├── baseline_store.py       # مخزن خط الأساس (واجهة + تنفيذان)
│   ├── analysis_repository.py  # حفظ نتائج التحليل لتمكين التقرير بالمعرّف
│   ├── pdf_report.py           # توليد PDF
│   └── arabic_text.py          # تشكيل النص العربي وترتيبه للطباعة
├── assets/fonts/               # DejaVuSans (+Bold) ورخصته — لتوليد PDF عربي
├── requirements.txt
└── .env.example
```

فصل المسؤوليات: التوجيه في `api/`، التحقق في `schemas/`، التكاملات والتوليد في
`services/`، والأخطاء والسياسات مشتركة في `errors.py` و`logging_utils.py`.

---

## 2) التشغيل

```bash
# من مجلد المشروع (الجذر الذي يحتوي backend_api/)
python3 -m venv .venv && source .venv/bin/activate
pip install -r backend_api/requirements.txt

# التشغيل (الإعدادات الافتراضية تعلن أن نموذج التحليل غير مهيأ)
uvicorn backend_api.main:app --reload --host 0.0.0.0 --port 8000
```

* التوثيق التفاعلي: <http://127.0.0.1:8000/docs>
* مخطط OpenAPI: <http://127.0.0.1:8000/openapi.json>
* المسارات الثلاثة ظاهرة في `/docs`: `POST /analyze-features`، `POST /baseline`، `POST /report/pdf`.

لتشغيل مسار تحليلي كامل محليًا (بيانات محاكاة، ليست تحليلًا حقيقيًا):

```bash
ENABLE_DEMO_ANALYZER=true uvicorn backend_api.main:app --port 8000
```

---

## 3) متغيرات البيئة

| المتغير | الافتراضي | الوظيفة |
|---|---|---|
| `APP_NAME` / `APP_VERSION` / `APP_ENV` | Voice Insight API / 0.1.0 / development | بيانات التطبيق |
| `LOG_LEVEL` | INFO | مستوى السجلات |
| `API_PREFIX` | فارغ | بادئة اختيارية لكل المسارات |
| `CORS_ALLOW_ORIGINS` | فارغ (معطّل) | أصول مسموحة مفصولة بفواصل |
| `ANALYSIS_MODEL_URL` | **فارغ (غير مهيأ)** | عنوان خدمة نموذج التحليل |
| `ANALYSIS_MODEL_API_KEY` | فارغ | يُرسل كـ Bearer، ولا يُسجَّل |
| `ANALYSIS_MODEL_TIMEOUT_SEC` | 10 | مهلة استدعاء النموذج |
| `ANALYSIS_MODEL_NAME` | external-analysis-model | اسم النموذج في الاستجابة |
| `ENABLE_DEMO_ANALYZER` | false | بديل توضيحي حتمي (simulated) للتطوير |
| `RETRIEVAL_KB_PATH` | **فارغ (غير مهيأ)** | ملف JSONL لقاعدة معرفة يوفّرها المشغّل |
| `RETRIEVAL_TOP_K` | 3 | عدد المقاطع المسترجعة |
| `INTERPRETATION_LLM_URL` | فارغ | خدمة صياغة لغوية اختيارية |
| `ANALYSIS_TTL_SEC` / `ANALYSIS_MAX_RECORDS` | 86400 / 500 | صلاحية وحجم مخزن التحاليل |
| `BASELINE_STORE_PATH` | فارغ (ذاكرة) | تخزين خط الأساس في ملف JSONL |
| `REPORT_FONT_PATH` | الخط المضمَّن | خط TTF يدعم العربية |
| `REPORT_ORGANIZATION` / `REPORT_FOOTER_NOTE` | — | ترويسة وتذييل التقرير |

لا تُدرج أسرارًا في `.env.example` ولا في السجلات. المفتاح `ANALYSIS_MODEL_API_KEY`
يُستخدم في الترويسة فقط ولا يظهر في أي سجل أو رسالة خطأ.

---

## 4) نقاط الاتصال

### `POST /analyze-features`

يستقبل `VocalFeatures` (JSON)، يتحقق منه، يستدعي النموذج، ثم يمرر النتيجة إلى محرك
التفسير ويعيد `AnalyzeFeaturesResponse`.

```bash
curl -s -X POST http://127.0.0.1:8000/analyze-features \
  -H 'Content-Type: application/json' \
  -d '{
    "duration_sec": 6.4,
    "f0_mean_hz": 142.3, "f0_std_hz": 18.7,
    "f0_min_hz": 96.0, "f0_max_hz": 205.4,
    "jitter_local_pct": 1.12, "shimmer_local_pct": 3.45,
    "hnr_db": 21.8, "voiced_fraction": 0.68,
    "pause_ratio": 0.22, "speech_rate_syllables_per_sec": 4.3,
    "recording_quality": {"snr_db": 24.0, "clipping_ratio": 0.002,
                          "noise_floor_dbfs": -56.0, "sample_rate_hz": 48000,
                          "is_environment_quiet": true}
  }'
```

قواعد التحقق: `extra="forbid"` (أي حقل غير معرّف يُرفض)، نطاقات لكل مؤشر، اشتراط
**ثلاث خصائص جوهرية على الأقل**، اتساق `f0_min ≤ f0_mean ≤ f0_max`، ومدة ≥ ثانيتين
عند إرسال مؤشرات الاهتزاز.

| الحالة | الرمز | متى |
|---|---|---|
| نجاح | `200` | تحليل مكتمل (غير تشخيصي) |
| مدخلات غير صالحة | `422` | نطاق خارج الحدود، خصائص غير كافية، حقل غير معروف، اتساق مكسور |
| فشل النموذج | `502` | مهلة، خطأ اتصال، استجابة غير صالحة، `score` خارج [0,1] |
| نموذج غير مهيأ | `503` | لا يوجد تكامل مضبوط — **لا تُعاد أي نتيجة مختلقة** |

ملاحظة: عند غياب محرك المعرفة تعود الاستجابة بـ `200` مع تفسير قائم على قواعد
عامة وتنبيه `rag_not_configured` و`interpretation.evidence_available=false`.

### `POST /baseline`

يحفظ بيانات خط الأساس ويعيد السجل المحفوظ (`201`). المخزن معرّف بواجهة
`BaselineStore`:

* `InMemoryBaselineStore` (افتراضي، داخل العملية، محدود الحجم).
* `JsonFileBaselineStore` عند ضبط `BASELINE_STORE_PATH` (ملف JSONL).
* أي مخزن دائم لاحقًا (Redis/PostgreSQL) يُربط بتنفيذ يطابق الواجهة نفسها في
  `services/baseline_store.py` دون تغيير التوجيه.

`subject_key` معرّف **مبهم** فقط: النمط `^[A-Za-z0-9][A-Za-z0-9._-]{7,63}$` يرفض
الأسماء والبريد الإلكتروني وأرقام الهوية (`422`). و`GET /baseline/{subject_key}`
يعيد أحدث سجل أو `404`.

### `POST /report/pdf`

ينشئ ملف PDF من نتيجة تحليل متاحة ويعيده كتنزيل
(`Content-Disposition: attachment`). مصدر البيانات أحد خيارين فقط:

```json
{"analysis_id": "8f3c1b2e9a7d4c6fb1a2c3d4e5f60718"}
```
أو الكائن الكامل: `{"analysis": { ...AnalyzeFeaturesResponse... }}`.

| الحالة | الرمز |
|---|---|
| ملف جاهز | `200` + `application/pdf` |
| معرّف غير موجود | `404` `analysis_not_found` |
| مصدران معًا / بلا مصدر / بيانات ناقصة | `422` |
| تعذّر التوليد (خط مفقود، فشل محرك PDF) | `500` `report_generation_failed` |

التقرير عربي، اتجاهه من اليمين إلى اليسار، ويعرض إخلاء المسؤولية في صندوق بارز
مبكر، ويذكّر في تذييل كل صفحة بأنه ملخص آلي غير تشخيصي.

### `GET /health`

حالة الخدمة وحالة كل تكامل: `analysis_model`، `retrieval_engine`،
`interpretation_llm`، `baseline_store`، `report_pdf`. الحالة `degraded` تعني أن
مسار التحليل سيعيد `503`. لا تُعاد أي قيم سرية.

---

## 5) صيغة الأخطاء الموحّدة

```json
{
  "error": {
    "code": "validation_error",
    "message_ar": "بيانات الطلب غير صالحة. راجع الحقول المذكورة في التفاصيل.",
    "message_en": "Request payload failed validation.",
    "details": [{"field": "duration_sec", "type": "greater_than",
                 "message_ar": "القيمة يجب أن تكون أكبر من 0."}],
    "request_id": "b1c2d3e4f5a6",
    "is_medical_diagnosis": false
  }
}
```

كل استجابة خطأ تحمل `request_id` المطابق للترويسة `X-Request-ID`، و`hint_ar`
عندما تكون هناك خطوة معالجة واضحة.

---

## 6) السلامة والخصوصية

* **لا تشخيص**: `is_medical_diagnosis=false` و`disclaimer_ar` في كل استجابة تحليل،
  و`is_diagnosis=false` داخل التفسير، وتحذير في كل صفحة من التقرير.
* **لا اختلاق**: عند غياب النموذج تُرفض العملية بـ `503`؛ وعند غياب قاعدة المعرفة
  يُعلن ذلك في النص والتنبيهات.
* **الخصوصية**: لا تُسجَّل حمولات الطلبات ولا القيم الصوتية؛ السجلات تحتوي المسار
  والحالة والزمن وعدّادات فقط. معرّف المستخدم يُسجَّل — إن لزم — بصيغة بصمة
  `sha256:` عبر `pseudonymize`. `subject_key` يُقيَّد بنمط يمنع البيانات الشخصية.
* **التقرير**: `Content-Disposition: attachment` و`Cache-Control: no-store` و
  `X-Content-Type-Options: nosniff`.
* **البديل التوضيحي** (`ENABLE_DEMO_ANALYZER`) معطّل افتراضيًا، ويُوسم خرجُه
  `simulated=true` مع تنبيه بارز، ولا يُقصد به أي دلالة سريرية.

---

## 7) تكاملات تحتاج استكمالًا (غير متاحة في هذا المستودع)

1. **نموذج التحليل** — لا يوجد نموذج مدرَّب. المطلوب ربط `ANALYSIS_MODEL_URL` بخدمة
   تستجيب للعقد التالي:
   `POST {"features": {...}, "schema_version": "1"}` ←
   `200 {"score": 0.34, "band": "moderate|low|high", "model_version": "1.4.0", "quality_flags": ["low_snr"]}`.
   للربط داخل العملية: نفّذ `AnalysisModel.analyze` واستبدل التبعية في `api/deps.py`.
2. **قاعدة المعرفة (RAG)** — لا يشحن المستودع أي محتوى سريري أو مراجع. المطلوب ملف
   JSONL يوفّره المشغّل عبر `RETRIEVAL_KB_PATH`، كل سطر:
   `{"id": "...", "title": "...", "text": "...", "source": "...", "url": null, "tags": []}`.
   لجودة استرجاع أفضل استبدل `JsonlKnowledgeBaseRetriever` بمسترجع متجهات (embeddings)
   يطابق واجهة `Retriever`.
3. **مولّد الصياغة** — اختياري عبر `INTERPRETATION_LLM_URL`، ويتوقع:
   `POST {"system", "user", "max_tokens", "language"}` ← `{"text": "{\"summary_ar\":…, \"details_ar\":[…], \"next_steps_ar\":[…]}"}`
   (يُقبل شكل OpenAI أيضًا). أي فشل أو خرج يخالف قيود السلامة يعود إلى القالب المحلي
   مع تنبيه `llm_composer_fallback`.
4. **تخزين دائم** — التحاليل وخطوط الأساس مؤقتة/ملفية. للإنتاج: مخزن دائم بتنفيذ
   `BaselineStore`، ومستودع تحاليل بديل عن `AnalysisRepository`.
5. **المصادقة والحد من المعدل** — غير مضمّنة (خارج نطاق هذه الوحدة). يُنصح بإضافتها
   على مستوى البوابة قبل أي نشر.

---

## 8) افتراضات العمل

* المستودع كان **فارغًا** عند التنفيذ، فلم توجد اتفاقيات مشروع سابقة (لغة، مُشكّل
  أكواد، مدير حزم) يُتبع؛ اعتُمد أسلوب FastAPI/Pydantic الشائع، و`requirements.txt`
  بتبعيات مثبّتة الإصدار.
* الخصائص الصوتية تُحسب خارج هذه الخدمة (تطبيق العميل أو خدمة استخراج منفصلة)؛
  الخدمة تتحقق منها فقط.
* العربية (`ar`) هي لغة التقرير والتفسير المدعومة (`report_locale` يقبل `ar*`).
* `analysis_id` عابر: التقرير بالمعرّف يعمل ضمن صلاحية `ANALYSIS_TTL_SEC`، وإلا
  يمكن إرسال كائن التحليل مضمّنًا.

## 9) ملاحظات على التبعيات المضافة

لم تكن أي من هذه الحزم مثبّتة مسبقًا في البيئة (لا يوجد مشروع سابق):

* `fastapi` + `uvicorn` + `pydantic`: مطلوبة بحكم المتطلبات.
* `httpx`: لاستدعاء نموذج التحليل وخدمة الصياغة الاختيارية.
* `reportlab`: توليد PDF (لا توجد مكتبة PDF أخرى في البيئة).
* `arabic-reshaper` + `python-bidi`: لضبط تشكيل الحروف العربية واتجاهها في PDF؛
  بدونهما يعمل التقرير بجودة عرض منخفضة (يُعلن ذلك في `/health`).
* الخط `assets/fonts/DejaVuSans.ttf` مرفق (رخصة حرة، انظر
  `assets/fonts/LICENSE-DejaVu.txt`) لأنه يدعم الحروف العربية وأشكالها المتصلة.

---

## 10) حالة التحقق

تم التحقق **يدويًا** (لم تُضف اختبارات ولم تُشغَّل أي مجموعة اختبارات، وفق المطلوب):

* بناء التطبيق واستخراج `openapi.json`: المسارات `/analyze-features`، `/baseline`،
  `/baseline/{subject_key}`، `/report/pdf`، `/health` ظاهرة.
* الاستجابة الافتراضية لمسار التحليل: `503 analysis_model_not_configured` دون نتيجة مختلقة.
* رفض المدخلات: `duration_sec = -1` ← `422`، خصائص أقل من ثلاث ← `422`، حقل غير
  معروف ← `422 extra_forbidden`، `f0_max < f0_min` ← `422`، طلب تقرير بلا مصدر ← `422`.
* فشل النموذج المهيأ (عنوان غير متاح) ← `502 analysis_model_failed`.
* المسار الكامل بالبديل التوضيحي ← `200` مع `simulated=true` وتنبيهات
  `rag_not_configured` / `quality_flag_*` حسب الحالة.
* `POST /report/pdf` بالمعرّف وبالكائن المضمّن ← `200 application/pdf` مع
  `Content-Disposition`؛ معرّف غير موجود ← `404`؛ خط مفقود ← `500 report_generation_failed`.
* `POST /baseline` ← `201`، القراءة ← `200`، معرّف غير موجود ← `404`، معرّف يشبه
  البريد الإلكتروني ← `422`.
* فحص بصري للـ PDF: صفحتان، نص عربي متصل بصحيح، اتجاه من اليمين إلى اليسار، نقاط
  البنود على الحد الأيمن، إخلاء المسؤولية في صندوق بارز، وتذييل في كل صفحة.
