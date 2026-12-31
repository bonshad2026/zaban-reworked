# فهرست واژه‌ها و عبارت‌های آکسفورد

هدف این قابلیت، آماده‌سازی جدول `oxford_items` برای Oxford 3000، واژه‌های تکمیلی Oxford 5000 و Oxford Phrase List است. فایل‌های PDF دانلودشده در `download/` قرار دارند. فایل‌های OPAL نیز در این پوشه هستند، اما در محدوده این قابلیت نیستند.

## وضعیت فعلی

واژه‌های Oxford 3000 و واژه‌های تکمیلی 5000 در دیتابیس فعلی Docker وارد شده‌اند: به‌ترتیب ۳۸۱۲ و ۲۱۳۲ ردیف. هر نقش دستوری یک ردیف جداست؛ تعداد ردیف‌ها برابر با تعداد واژه‌های یکتا نیست. همچنین ۷۵۰ مدخل اصلی Phrase List وارد شده‌اند. هیچ جست‌وجو یا قابلیت ارزیابی بر اساس این داده‌ها پیاده‌سازی نشده است. فایل‌های PDF فهرست‌اند و معنی و تلفظ همه مدخل‌ها را ارائه نمی‌کنند. جدول در دیتابیس تازه خودکار پر نمی‌شود.

انتخاب واژه‌های جدید برای هر زبان‌آموز از این جدول انجام می‌شود؛ جزئیات در [راهنمای واژه‌های جدید](new-vocabulary.md) است.

## ساختار جدول

اطلاعات تکمیلی اختیاری در همان جدول نگهداری می‌شوند: `pronunciation_uk` و `pronunciation_us`، آرایه‌های JSON در `senses`، `examples`، `collocations`، `word_family`، `synonyms` و `antonyms`، و متن‌های `learning_tip`، `topic` و `note`. مقدار `topic` به ۱۹ موضوع فایل محدود است. ستون‌های جدید برای ردیف‌های بدون اطلاعات تکمیلی خالی می‌مانند.

برای ورود فایل `download/word-atlas-fa.json` به دیتابیس SQLite موجود، پس از تهیه پشتیبان با SQLite backup API و اجرای بک‌اند، از ریشه پروژه اجرا کنید:

```powershell
docker compose cp scripts/import_word_atlas.py backend:/tmp/import_word_atlas.py
docker compose cp download/word-atlas-fa.json backend:/tmp/word-atlas-fa.json
docker compose exec -T backend python /tmp/import_word_atlas.py /data/zaban.sqlite3 /tmp/word-atlas-fa.json
```

اسکریپت تطبیق بدون حساسیت به بزرگی حروف و با نقش دستوری را انجام می‌دهد و فقط معنی‌های همان نقش را ثبت می‌کند؛ سطح و منبع آکسفورد را تغییر نمی‌دهد. مثال‌ها و سایر اطلاعات مربوط به کل واژه هستند و ممکن است در چند ردیف نقش دستوری تکرار شوند. موارد بدون تطبیق یا نقش پشتیبانی‌شده وارد نمی‌شوند. اجرای مجدد اطلاعات تکمیلی ردیف‌های تطبیق‌یافته را با محتوای فایل جایگزین می‌کند. دیتابیس تازه خودکار با این فایل پر نمی‌شود. منشأ، مجوز و دقت این داده‌ها قبل از انتشار یا استفاده گسترده باید بررسی شود.

| فیلد | توضیح | مقادیر |
| --- | --- | --- |
| `id` | شناسه یکتا | عدد صحیح |
| `value` | واژه یا عبارت | متن |
| `item_type` | نوع مدخل | `word`, `phrase` |
| `grammatical_role` | نقش دستوری | `noun`, `verb`, `adjective`, `adverb`, `pronoun`, `preposition`, `conjunction`, `determiner`, `exclamation`, `number`, `article`, `indefinite_article`, `definite_article`, `modal_verb`, `auxiliary_verb`, `linking_verb`؛ یا خالی |
| `level` | سطح CEFR مشخص‌شده در منبع | `A1`, `A2`, `B1`, `B2`, `C1`, `C2`؛ یا خالی |
| `source` | فهرست منبع | `oxford_3000`, `oxford_5000`, `oxford_phrase_list` |

نقش دستوری و سطح را فقط زمانی ثبت کنید که منبع آن‌ها را مشخص کرده باشد. واژه دارای چند نقش برای هر نقش یک ردیف دارد. برای Phrase List فقط ۷۵۰ مدخل اصلی با `item_type=phrase` و بدون نقش دستوری وارد شده‌اند؛ نمونه‌ها و شکل‌های تورفته زیر مدخل‌ها جداگانه وارد نشده‌اند. اسکریپت استخراج با استفاده از فونت و جایگاه مدخل‌های اصلی در همین نسخه PDF آن‌ها را تشخیص می‌دهد و اگر تعداد ۷۵۰ نباشد متوقف می‌شود.

در استخراج فعلی، توضیح‌های داخل پرانتز و شماره‌های تمایز مدخل از `value` حذف شده‌اند؛ ساختار فعلی راهی برای نگهداری آن‌ها ندارد و مدخل‌های همسان ممکن است یکی شوند. برای نقش `infinitive marker` در واژه `to` مقدار `grammatical_role` خالی ثبت شده، چون این نقش در مقادیر مجاز فعلی نیست. برای حفظ تمایز معنی‌ها یا این نقش، قبل از ورود دوباره باید ساختار و روش استخراج بازبینی شود.

## تکرار ورود در Docker

این روش تنها داده‌های دو فایل واژه را وارد می‌کند، ردیف‌های موجود را حذف نمی‌کند و ردیف همسان را دوباره ثبت نمی‌کند. ابتدا Python و کتابخانه `pymupdf` در محیط محلی لازم است. از ریشه پروژه در PowerShell:

```powershell
python scripts/extract_oxford_words.py "$env:TEMP\zaban-oxford-words.json"
docker compose cp "$env:TEMP\zaban-oxford-words.json" backend:/tmp/zaban-oxford-words.json
docker compose cp scripts/import_oxford_words.py backend:/tmp/import_oxford_words.py
docker compose exec -T backend python /tmp/import_oxford_words.py /data/zaban.sqlite3 /tmp/zaban-oxford-words.json
```

دیتابیس باید از قبل با راه‌اندازی بک‌اند ساخته شده باشد. این اسکریپت مخصوص SQLite است و برای PostgreSQL در نظر گرفته نشده است.

برای ورود یا به‌روزرسانی Phrase List در همان دیتابیس Docker، پس از اطمینان از در دسترس بودن `pymupdf` در Python محلی:

```powershell
python scripts/extract_oxford_phrases.py "$env:TEMP\zaban-oxford-phrases.json"
docker compose cp "$env:TEMP\zaban-oxford-phrases.json" backend:/tmp/zaban-oxford-phrases.json
docker compose cp scripts/import_oxford_words.py backend:/tmp/import_oxford_words.py
docker compose exec -T backend python /tmp/import_oxford_words.py /data/zaban.sqlite3 /tmp/zaban-oxford-phrases.json
```

مدل در `backend/app/db.py` تعریف شده و جدول `oxford_items` هنگام راه‌اندازی بک‌اند، در صورت نبودن، ساخته می‌شود. تبدیل خودکار جدول قدیمی `lexical_items` وجود ندارد.

پیش از واردکردن انبوه داده‌ها یا انتشار آن‌ها، مجوز و شرایط استفاده Oxford University Press را بررسی کنید. راهنمای مشاهده دیتابیس در [sqlite-vscode.md](sqlite-vscode.md) است.
