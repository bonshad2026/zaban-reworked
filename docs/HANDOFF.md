# راهنمای ادامه کار زابان

## مثال واژگان

- فیلد `oxford_items.examples` برای مثال‌های آینده حفظ شده است. صفحهٔ یادگیری فعلاً مثال نمایش نمی‌دهد؛ اتصال این فیلد به صفحه پس از آماده‌شدن داده‌های جدید انجام می‌شود.

## وضعیت واژه‌های زبان‌آموز

- جدول `user_vocabulary` وضعیت هر ردیف آکسفورد را برای هر کاربر جداگانه نگه می‌دارد؛ نبود ردیف به معنی دیده‌نشدن است. وضعیت اولیه `new` و زمان اولین مشاهده `first_seen_at` است. نقش‌های دستوری مختلف ردیف‌های مستقل هستند.
- جدول `user_vocabulary_selection` آخرین دستهٔ ثبت‌شده برای هر کاربر را در `last_topic` نگه می‌دارد. `GET /api/vocabulary/new?count=10` واژه‌های ثبت‌نشدهٔ سطح کاربر را به‌ترتیب نوبتی دسته‌ها پیشنهاد می‌کند و چیزی ثبت نمی‌کند. صفحهٔ «یادگیری کلمه» با دکمهٔ «کلمهٔ بعدی» از `POST /api/vocabulary/{id}/seen` برای ثبت وضعیت `new` و نوبت دسته استفاده می‌کند؛ «فعلاً نه، بعداً» چیزی ثبت نمی‌کند.
- جزئیات انتخاب، وضعیت‌ها و قرارداد API در [راهنمای واژه‌های جدید](new-vocabulary.md) آمده است.

## موضوع‌های ارتباطی — ۲۹ دسامبر ۲۰۲۶

- مقادیر مجاز Oxford و ۱۹ دستهٔ مشترک در `context.py` هستند؛ مدل‌های `communication_topics` و `communication_subtopics` در `backend/app/db.py` تعریف شده‌اند.
- دادهٔ پیشنهادی موضوع‌ها در `download/cefr-communication-topics.json` است و با `scripts/import_communication_topics.py` به دیتابیس SQLite وارد می‌شود؛ دیتابیس تازه خودکار پر نمی‌شود.
- برای اجرای تغییرات کد، ایمیج‌های Docker را بازسازی کنید و volume داده‌ها را حفظ کنید.
- اعتبارسنجی آرایهٔ دسته‌ها در ORM انجام می‌شود و نوشتن مستقیم SQL آن را دور می‌زند. تغییر مقادیر مجاز در دیتابیس موجود به migration محدودیت‌ها نیاز دارد. جزئیات در [مستند موضوع‌ها](communication-topics.md) است.

## وضعیت فعلی Docker و آکسفورد — ۲۸ دسامبر ۲۰۲۶

- اجرای پروژه با `start-docker.exe` و Docker Desktop و فایل اصلی `compose.yaml`، بدون فایل override، انجام می‌شود. دیتابیس فعال در volume داکر `demo-data` و مسیر `/data/zaban.sqlite3` قرار دارد. فایل قبلی `data/zaban.sqlite3` خودکار با آن ادغام نمی‌شود. `refresh-sqlite-viewer.exe` نسخه لحظه‌ای دیتابیس را می‌سازد؛ کد منبع برنامه‌ها در `scripts/` است.
- جدول `oxford_items` در دیتابیس فعلی شامل ۳۸۱۲ ردیف Oxford 3000، تعداد ۲۱۳۲ ردیف Oxford 5000 و ۷۵۰ عبارت اصلی Phrase List است. دیتابیس تازه خودکار پر نمی‌شود و تبدیل خودکار `lexical_items` وجود ندارد.
- روش استخراج و ورود مجدد و محدودیت‌های داده در [مستند قابلیت](oxford-items.md) و روش مشاهده دیتابیس در [راهنمای SQLite](sqlite-vscode.md) آمده است. منابع PDF در `download/` حفظ شده‌اند؛ پیش از توزیع یا انتشار، مجوز استفاده را بررسی کنید.
- حجم قدیمی Docker و `backend/zaban.sqlite3` به دیتابیس فعلی متصل نیستند و داده‌هایشان خودکار ادغام نشده است. فایل‌های قدیمی اجرای بدون Docker حذف شده‌اند.

## Temporary message details

The two ! buttons fetch owner-only details on demand. The learner dialog
shows stored IPA and timings; the teacher dialog shows the original response
as cards and expandable raw JSON. Remove MessageDetails, its CSS and the
message_details route when review ends.

## Internal turn feedback (2026-12-27)

The turn prompt checks clear sound and stress differences even when
speech is intelligible. It omits the general transcription-error exception
and still excludes uncertain IPA and ordinary accent variants.

The teacher returns a spoken reply and up to three private observations.
The latest learner text and ordered IPA are separate from four prior turns.
Observations are stored in ai_replies.assessment and inform the final report
without changing its scoring rules. The opener stays separate.
The original teacher completion is stored in ai_replies.raw_response for
local review. Chat returns only the transcript and spoken reply, without
IPA, timing details, raw responses or private notes.

## Gemini voice transcript and pronunciation (2026-12-23)

One Liara Gemini request per processed voice message replaces Whisper and
the separate pronunciation preview. Chat shows heard IPA below each word
when available. The stored transcript and tutor input come from joining
those same words with spaces. Corrections are not requested or displayed.
Gemini timings are approximate and displayed as such; fluency uses measured
pacing for new recordings. Old messages keep their stored transcripts.

## Whisper language selection (2026-12-23)

Liara Whisper defaults to English (`LIARA_STT_LANGUAGE=en`) instead of
automatic language detection. The request still uses the transcription
endpoint and includes both word and segment timestamps.

## Experimental pronunciation preview (2026-12-23)

Voice messages can request an on-demand pronunciation preview from Liara
Gemini using the original recording. The preview lists heard and target IPA
and marks uncertain words. It is separate from the raw transcript and does
not change evaluation scores. `LIARA_PRONUNCIATION_MODEL` overrides the default
`google/gemini-3.8-flash` and uses the existing Liara STT credentials.

## Word and segment timing (2026-12-23)

Liara Whisper requests word and segment timings together and prompts for
verbatim learner speech. New messages expose timings and gaps in chat; the
assessment uses stored word timings for fluency. Segment boundaries are not
necessarily sentence boundaries. Transcription cannot establish pronunciation
errors by itself. Existing transcripts are not regenerated.

## Conversation setup and report (2026-12-19)

Completed reports can be reassessed with the currently configured model.
The previous result stays visible until the new assessment succeeds. The
report shows the model's Persian text without a word replacement table.

The custom topic field keeps only the first three words during typing or paste.
An in-app dialog confirms replacement of the active conversation.
The tutor opener asks one short, concrete question about the selected topic.
Incomplete opening questions are retried once with a larger token budget;
if both attempts fail, chat offers its standard reply retry action.

The learner chooses 1–10 minutes of submitted voice and a preset or custom
topic of at most three words. The tutor starts with a question on that topic.
Replacing an active session requires confirmation and preserves its chat
without generating a report. The report button floats on the right with
space below the last message; report styling and prompts improve Persian
spacing. Existing report text is preserved.

## Liara transcription (2026-12-17)

Accuracy now accepts clear, quoted errors in short samples; an error-free
score still requires 25 learner words. When word timings are missing,
evaluation measures average pace and quiet intervals from the recording
locally, without another model or API key. This supports sustained speech
and pauses, but not detailed pacing or conversational repairs.

The single inline worker and SQLite queue remain. Only audio conversion runs
locally. Removed stale model startup references; the voice clock still uses
FFmpeg decoding to measure submitted audio. Local Liara smoke test returned
the expected English transcript in 2.75 seconds with no word timings.
Docker rebuild and deployment are pending. See the README for settings.

## انتخاب فعلی استقرار لیارا (قبل از تغییر رونویسی)

رونویسی با یک worker داخل بک‌اند `zaban` و همان SQLite روی دیسک `main` باقی می‌ماند. گزینهٔ PostgreSQL و worker جدا فعلاً فعال نمی‌شود.

## گزینهٔ آینده: صف مشترک PostgreSQL

وب و worker جدا از یک `DATABASE_URL` استفاده می‌کنند. روی وب، `ZABAN_INLINE_TRANSCRIPTION=0` را تنظیم کنید. worker از `backend/Dockerfile.worker` ساخته می‌شود. هر کار مهلت اختصاصی دارد؛ worker دیگر یا راه‌اندازی دوباره کار فعال را تصاحب نمی‌کند. اتصال PostgreSQL در `.postgres.env` محرمانه است. تغییر اتصال، کاربران یا داده‌های SQLite را منتقل نمی‌کند؛ پیش از جابه‌جایی محیط فعال، بکاپ و انتقال داده لازم است.

## به‌روزرسانی پیام‌های منتظر

تاریخچهٔ چت هنگام باز شدن یک‌بار خوانده می‌شود. تا وقتی پیام منتظر رونویسی یا پاسخ است، مرورگر از اتصال SSE استفاده می‌کند؛ سرور فقط وضعیت پیام‌های مورد انتظار را بررسی می‌کند و فقط تغییرات را می‌فرستد. پس از آخرین نتیجه اتصال بسته می‌شود. صف رونویسی مستقل از این تغییر است؛ برای پردازش موازی روی لیارای کم‌حافظه، رونویسی باید به سرویس یا پردازه‌های جدا منتقل شود.

## جلوگیری از گیر کردن رونویسی

مدل رونویسی با اولین ویس در پردازهٔ جدا بار می‌شود. اگر رونویسی از مهلت ۱۲۰ ثانیه بگذرد یا پردازه از کار بیفتد، همان ویس ناموفق می‌شود و صف ادامه پیدا می‌کند. در راه‌اندازی مجدد، ویس‌های قطع‌شده ناموفق می‌شوند و ویس‌های منتظر در صف می‌مانند. این تغییر محدودیت حافظهٔ لیارا را برطرف نمی‌کند.

## بستهٔ استقرار لیارا

`Dockerfile.liara` فرانت‌اند و API را روی پورت ۸۰۳۰ و یک آدرس سرو می‌کند. دیسک دائمی روی `/data` برای SQLite و مدل‌های رونویسی لازم است. کلید مدیریت لیارا در `.liara-token` فقط برای CLI است؛ کلیدهای AI و TTS باید در متغیرهای محیطی برنامه تعریف شوند. استقرار عمومی با دیتابیس تازه آغاز می‌شود و کاربران آزمایشی محلی را فعال نمی‌کند.

## سطح زبان در پروفایل

کاربر در «پروفایل» یکی از سطوح A1 تا C2 را ذخیره می‌کند. سرور برای شروع جلسهٔ تازه سطح می‌خواهد و همان سطح را روی جلسه ثبت می‌کند. تغییر بعدی پروفایل فقط روی جلسه‌های تازه اثر دارد. پاسخ عادی و پایانی و ارزیابی و تلاش دوباره از سطح خود جلسه استفاده می‌کنند. معیارهای کارنامه و امتیاز ۱ تا ۵ باقی مانده‌اند، اما شاهدها با انتظار همان سطح سنجیده می‌شوند. این نمره سطح‌سنجی رسمی نیست. برای جلسه‌های قدیمی بدون سطح، منطق قبلی حفظ شده است. ستون‌های جدید SQLite در شروع برنامه بدون حذف داده اضافه می‌شوند.

## شروع مکالمهٔ تازه

چت و پنجرهٔ کارنامه کلیدهای جداگانه دارند تا React هنگام شروع جلسهٔ تازه، حباب‌های چت قبلی را از صفحه بردارد. روش بازبینی و وضعیت کار جلسه در [جمع‌بندی جلسه](SESSION-SUMMARY.md) ثبت شده است.

## پنجرهٔ کارنامه در چت

دکمهٔ شناور «کارنامه» پس از پایان مکالمه، ارزیابی و گزینهٔ تلاش دوباره را روی چت باز می‌کند. پنجره با «بستن» یا Escape بسته می‌شود و فضایی از چیدمان چت نمی‌گیرد. بیلد فرانت‌اند موفق بود؛ باز و بسته شدن، نمایش جزئیات و تلاش دوباره در مرورگر موبایل و دسکتاپ هنوز بررسی نشده‌اند.

## منو و تمرکز کارنامه

منو در عرض زیر ۷۶۸ پیکسل کشویی است. از ۷۶۸ پیکسل نوار کناری با آیکن و از ۱۰۲۴ پیکسل نوار کامل پیش‌فرض است؛ دکمهٔ سربرگ بین دو حالت نوار جابه‌جا می‌کند. هالهٔ لمس کارت ارزیابی حذف شده و نشان تمرکز صفحه‌کلید رنگ تم را دارد.

## پاسخ خالی مدل ارزیابی

نمونهٔ ساختگی با سقف ۲۴۰۰ توکن پاسخ خالی داد و با ۶۰۰۰ توکن خروجی گرفت. سقف ارزیابی افزایش یافت و دلیل‌ها در پرامپت به یک جمله محدود شدند. سقف پاسخ عادی چت تغییر نکرد.

## انتظار برای پاسخ پایانی و تلاش دوبارهٔ ارزیابی

صف ارزیابی برای رونویسی و پاسخ پایانیِ قابل نمایش منتظر می‌ماند. پس از سه تلاش ناموفق، هر دو نمای مکالمه و ارزیابی دکمهٔ تلاش دوباره دارند. دکمهٔ شروع جلسهٔ تازه بعد از نتیجهٔ ارزیابی ظاهر می‌شود.

## تلاش دوباره برای پاسخ

کنار پاسخ ناموفق دکمهٔ تلاش دوباره قرار دارد. فقط پاسخ همان پیام دوباره وارد صف می‌شود؛ حتی پس از پایان جلسه نیازی به ارسال مجدد پیام یا ویس نیست.

## زمان جلسه بر اساس ویس

پاسخ به ویسی که بودجهٔ جلسه را تکمیل می‌کند، با خداحافظی کوتاه انگلیسی و بدون سؤال یا دعوت به پاسخ تولید می‌شود.

جلسه‌های جدید با مجموع ۶۰ ثانیه ویس پذیرفته‌شده پایان می‌یابند. سرور مدت را از فایل اندازه می‌گیرد؛ پیام متنی و زمان انتظار از بودجه کم نمی‌کنند. ویس آخر کامل ثبت می‌شود و گزارش منتظر رونویسی آن می‌ماند. جلسه‌های قبلی طبق زمان‌بندی قبلی باقی می‌مانند.

## دلیل امتیاز در کارنامه

مدل به‌جای نمره، شاهد و دلیل می‌دهد. برنامه برای دقت از ۵ به ازای هر دستهٔ خطای معتبر یک امتیاز کم می‌کند و بقیهٔ معیارهای قابل‌ارزیابی را از ۱ با شواهد مثبت بالا می‌برد. هر دسته یک‌بار حساب می‌شود. ردیف‌های کارنامه بسته‌اند و در باز شدن دلیل و نقل‌قول را نشان می‌دهند. گزارش‌های قبلی فقط نمره و شاهد اصلی را دارند.

## مکالمه و ارزیابی پنج‌دقیقه‌ای

زمان جلسه از دکمهٔ شروع و با ساعت سرور محاسبه می‌شود. پیام‌های تازه پس از پایان پذیرفته نمی‌شوند؛ صف ارزیابی منتظر رونویسی ویس‌های پذیرفته‌شده می‌ماند. گزارش شش معیار را بدون نمرهٔ کل یا تمرین نشان می‌دهد و در صفحهٔ ارزیابی به مرور فقط‌خواندنی همان جلسه وصل است. تلفظ فعلاً از روی رونویسی نمره نمی‌گیرد. پیام‌های قبل از این قابلیت در دیتابیس می‌مانند و به جلسات تازه منتسب نمی‌شوند.

## صف رونویسی و نمایش پاسخ

مدل رونویسی و مدل زمان‌بندی زبان تنظیم‌شده، هنگام شروع پردازشگر در پس‌زمینه بارگذاری می‌شوند. زمان پردازش هر فایل بدون متن یا صدای کاربر در لاگ ثبت می‌شود.

پیش‌فرض WhisperX یک پردازشگر با دو نخ CPU است؛ سرعت ضبط واقعی هنوز اندازه‌گیری نشده. هنگام ساخت متن و صدا فقط سه نقطه نمایش داده می‌شود و متن و پخش‌کننده با هم می‌آیند. اگر ساخت صدا خطا بدهد، متن همراه پیام خطا نمایش داده می‌شود. خط پخش به اندازهٔ عرض کارت است.

## صدای پاسخ چت

برای Gemini در لیارا، `TTS_RESPONSE_FORMAT=pcm` و صدای `Kore` تنظیم می‌شوند. خروجی ذخیره‌شده برای پخش در چت همچنان MP3 است. بعد از تغییر `.ai.env` کانتینر بک‌اند را دوباره ایجاد کنید.

پاسخ‌های جدید برای تبدیل به صدا به بخش‌های کوتاه تقسیم می‌شوند. FFmpeg صداها را به ترتیب با مکث کوتاه ترکیب می‌کند و سرعت را به ۸۵٪ می‌رساند. فایل‌های صوتی قبلی دوباره ساخته نمی‌شوند.

صف `reply_speech` صدا را از لیارا می‌گیرد و در پایگاه داده نگه می‌دارد. برای Qwen Next، `TTS_VOICE` باید خالی باشد. صدای پیام تازه در همان صفحه یک بار خودکار پخش می‌شود، اگر مرورگر اجازه دهد؛ پخش دستی برای پیام‌های قبلی و جدید در دسترس است. پاسخ‌های قدیمی تبدیل نمی‌شوند.

کار را در پروژه مستقل `zaban-rework` ادامه دهید. [گزارش مرحله اول](stage-01-report.md) خروجی و موارد باز را ثبت کرده است.

| مسیر | مسئولیت |
| --- | --- |
| [App.tsx](../frontend/src/App.tsx) | ورود، منو و صفحه ارزیابی |
| [Conversation.tsx](../frontend/src/Conversation.tsx) | ارسال پیام، ضبط، به‌روزرسانی وضعیت و اسکرول |
| [AudioPlayer.tsx](../frontend/src/AudioPlayer.tsx)، [style.css](../frontend/src/style.css) | پخش صدا، ظاهر چت و تم‌ها |
| [main.py](../backend/app/main.py)، [api.py](../backend/app/api.py) | شروع سرویس و پردازشگرها، نشست و API پیام‌ها |
| [db.py](../backend/app/db.py) | مدل‌ها و اتصال پایگاه داده |
| [speech.py](../backend/app/speech.py) | صف تبدیل صدا، لیارا و زمان‌بندی واژه‌ها |
| [ai.py](../backend/app/ai.py) | صف پاسخ، دستور اولیه و ساخت تاریخچه برای GapGPT |

دستورهای داکر و HTTPS موبایل در [README](../README.md) هستند. آدرس محلی پیش‌فرض `http://127.0.0.1:8031` است. تنظیمات `AI_PROVIDER`، `AI_BASE_URL`، `AI_MODEL` و `AI_API_KEY` از فایل `.ai.env` به بک‌اند می‌رسند. کلید را در مستندات یا فرانت وارد نکنید. بعد از تغییر تنظیمات، کانتینر بک‌اند را با `docker compose up -d --no-deps --force-recreate backend` دوباره ایجاد کنید.

این بخش مربوط به تنظیمات قبلی است؛ تنظیم فعلی دیتابیس در ابتدای این سند آمده است. فعلا یک فرایند بک‌اند اجرا کنید تا بازیابی صف هنگام شروع درست کار کند. تغییر `DATABASE_URL` ردیف‌های موجود را منتقل نمی‌کند.

برای هر پاسخ، دستور مشترک همراه حداکثر ۱۲ پیام اخیر همان حساب (با احتساب پیام جاری) و جواب‌های آماده آن‌ها فرستاده می‌شود. در پیام صوتی، متن تبدیل‌شده به مدل می‌رسد. شناسه جداگانه برای گفت‌وگو نداریم و ری‌استارت عادی تاریخچه را پاک نمی‌کند.

اگر چت در حالت انتظار ماند، وضعیت `Transcription` و `AIReply` و لاگ بک‌اند را بررسی کنید. اگر کار در دیتابیس تمام شده، پاسخ `GET /api/messages` و به‌روزرسانی فرانت را بررسی کنید؛ نیازی به ارسال دوباره پیام نیست.
